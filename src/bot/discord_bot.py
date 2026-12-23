import asyncio
import datetime
import os
import re
from itertools import batched
from pathlib import Path

import discord
import matplotlib.pyplot as plt
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv

from bot import marketplace, meta_report, parser
from bot import matchups as mu

# set up discord bot
intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)

TOURNAMENT_MODE = False

NO_CARDS = "No cards found. _Did you include a set number?_"
NO_LEADERS = "No leaders found, or too many leaders found."
NO_DATASET = "No data found for that dataset."
NO_MATCHUPS = "No matchups found"
TOURNAMENT_GIF = "https://media2.giphy.com/media/v1.Y2lkPTc5MGI3NjExdmNiOTUzZzhxZWg1NmxuMHdmbzUwNXFseGp6ZzVyY2s1c3lnd2psNCZlcD12MV9pbnRlcm5hbF9naWZfYnlfaWQmY3Q9Zw/V6e0kch9OgUbph9jBB/giphy.gif"
TOURNAMENT_MESSAGE = "_No cheating in tournament mode!_ :clown:"

## discord rejects autocomplete responses with more than this
MAX_CHOICES = 25

## charts can be over 6 MB each, and discord rejects requests over 25 MB
CHARTS_PER_MESSAGE = 3

## pyplot isn't thread safe, so only one search can draw at a time
chart_lock = asyncio.Lock()


@bot.event
async def setup_hook() -> None:
    """Registers slash commands with discord, which runs once at login"""
    try:
        await bot.tree.sync()
    except (discord.HTTPException, app_commands.AppCommandError) as e:
        ## the ! commands work without this, so don't stop the bot
        print(f"Failed to register slash commands: {e}")


def normalize_dataset(name: str) -> str:
    """Matches a dataset name to its filename, which is uppercase for sets (OP15) and lowercase otherwise (1b)

    Args:
        name (str): the dataset as the user typed it

    Returns:
        str: the dataset prefix
    """
    name = name.strip()
    return parser.as_set(name) or name.lower()


def get_prefix(content: str) -> tuple[str, str]:
    """For a given input string, remove the dataset prefix in parentheses and return the sanitized string and prefix separately

    Args:
        content (str): The input string

    Returns:
        tuple[str, str]: The sanitized input plus the prefix
    """
    prefix = "all"
    match = re.search(r"\((.*?)\)", content)
    if match:
        prefix = normalize_dataset(match.group(1))
        content = re.sub(r"\(.*?\)", "", content).strip()
    return content, prefix


def has_dataset(prefix: str) -> bool:
    """Checks whether the scraper has data for a dataset, since not every set is published

    Args:
        prefix (str): the dataset prefix

    Returns:
        bool: whether the dataset can be used
    """
    return os.path.exists(f"data/out_{prefix}.csv")


def search_matchups(
    leader: str, opponent: str | None, prefix: str
) -> tuple[list[discord.Embed], str | None]:
    """Runs a matchup search and builds the reply

    Args:
        leader (str): the leader search
        opponent (str | None): the opponent search, or None for the leader's top matchups
        prefix (str): the dataset prefix

    Returns:
        tuple[list[discord.Embed], str | None]: the matchups to show, and any text to send with them
    """
    leaders = parser.parse_leader(leader)
    opponents = [] if opponent is None else parser.parse_leader(opponent)
    matches = mu.fetch_matchups(leaders, opponents, prefix=prefix)
    embeds = mu.format_matchup_response(matches)
    if not embeds:
        return [], NO_MATCHUPS
    if len(embeds) > 10:
        return (
            [],
            f"Found {len(embeds)} matchups. Please refine your search to get fewer results.",
        )
    ## searches with an opponent show every match, so nothing is left out
    if opponent is None:
        omitted = mu.find_omitted_leaders(leaders, matches, prefix)
        if omitted:
            return embeds, mu.format_omitted_leaders(omitted)
    return embeds, None


async def command_func(ctx):
    """parses the matchup command

    Args:
        ctx (): The context object from discord
    """
    print(
        f"{datetime.datetime.now().isoformat()}: {ctx.author.name} searched {ctx.message.content}"
    )
    if not TOURNAMENT_MODE:
        content = ctx.message.content.replace(f"!{ctx.invoked_with}", "").strip()
        content, prefix = get_prefix(content)
        if not has_dataset(prefix):
            await ctx.send(NO_DATASET)
            return
        leader, *opponents = [part.strip() for part in content.split(",")]
        embeds, text = search_matchups(
            leader, opponents[0] if opponents else None, prefix
        )
        for embed in embeds:
            await ctx.send(embed=embed)
        if text:
            await ctx.send(text)
    else:
        # tournament mode enabled
        print(f"{ctx.author.name} searched in tournament mode")
        await ctx.send(TOURNAMENT_GIF)
        await ctx.send(TOURNAMENT_MESSAGE)


@bot.command()
async def matchups(ctx):
    await command_func(ctx)


@bot.command()
async def matchup(ctx):
    await command_func(ctx)


async def suggest_leaders(
    interaction: discord.Interaction, current: str
) -> list[app_commands.Choice[str]]:
    ## the value is a card id, so picking a suggestion always finds one leader
    return [
        app_commands.Choice(
            name=f"{l.get('set').lstrip('*')} {l.get('name')} ({l.get('card_id')})",
            value=l.get("card_id"),
        )
        for l in parser.suggest_leaders(current)[:MAX_CHOICES]
    ]


async def suggest_datasets(
    interaction: discord.Interaction, current: str
) -> list[app_commands.Choice[str]]:
    names = [p.stem.removeprefix("out_") for p in Path("data").glob("out_*.csv")]
    ## reversed to put the newest sets before older ones
    return [
        app_commands.Choice(name=name, value=name)
        for name in sorted(names, reverse=True)
        if current.strip().lower() in name.lower()
    ][:MAX_CHOICES]


@bot.tree.command(name="matchup")
@app_commands.describe(
    leader="Pick a leader, or type a search like UP Luffy",
    opponent="Leave out to see the leader's most played matchups",
    dataset="Leave out to use current stats",
)
@app_commands.autocomplete(
    leader=suggest_leaders, opponent=suggest_leaders, dataset=suggest_datasets
)
async def slash_matchup(
    interaction: discord.Interaction,
    leader: str,
    opponent: str | None = None,
    dataset: str = "all",
) -> None:
    """Show a leader's matchups, with win rates going first and second"""
    print(
        f"{datetime.datetime.now().isoformat()}: {interaction.user.name} searched /matchup leader:{leader} opponent:{opponent} dataset:{dataset}"
    )
    if TOURNAMENT_MODE:
        await interaction.response.send_message(TOURNAMENT_GIF)
        await interaction.followup.send(TOURNAMENT_MESSAGE)
        return
    prefix = normalize_dataset(dataset)
    if not has_dataset(prefix):
        await interaction.response.send_message(NO_DATASET)
        return
    ## without this, an unknown opponent would show the leader's top matchups
    if opponent is not None and not parser.parse_leader(opponent):
        await interaction.response.send_message(NO_MATCHUPS)
        return
    embeds, text = search_matchups(leader, opponent, prefix)
    await interaction.response.send_message(text, embeds=embeds)


@bot.command()
async def market(ctx):
    content = ctx.message.content.replace(f"!{ctx.invoked_with}", "").strip()
    try:
        images = marketplace.get_images(content)
        if not images:
            await ctx.send(NO_CARDS)
        for file, embed in images:
            await ctx.send(file=file, embed=embed)
    except Exception as e:
        print(e)
        await ctx.send(NO_CARDS)


async def build_charts(
    search: str, prefix: str
) -> list[tuple[discord.File, discord.Embed]]:
    """Builds meta charts in a thread, since slash commands fail if the bot is too busy to answer within 3 seconds

    Args:
        search (str): the leader search, or an empty string for the whole meta
        prefix (str): the dataset prefix

    Raises:
        Exception: too many leaders

    Returns:
        list[tuple[discord.File, discord.Embed]]: a file and embed for each chart
    """
    async with chart_lock:
        return await asyncio.to_thread(meta_report.get_images, search, prefix)


@bot.tree.command(name="meta")
@app_commands.describe(
    leader="Leave out to see the whole meta, or pick a leader to chart their matchups",
    dataset="Leave out to use current stats",
)
@app_commands.autocomplete(leader=suggest_leaders, dataset=suggest_datasets)
async def slash_meta(
    interaction: discord.Interaction,
    leader: str | None = None,
    dataset: str = "all",
) -> None:
    """Chart the most played leaders, or one leader's most played matchups"""
    prefix = normalize_dataset(dataset)
    if not has_dataset(prefix):
        await interaction.response.send_message(NO_DATASET)
        return
    ## shows that the bot is thinking, since several charts can take longer than 3 seconds
    await interaction.response.defer(thinking=True)
    try:
        images = await build_charts(leader or "", prefix)
    except Exception as e:
        print(e)
        images = []
    if not images:
        await interaction.followup.send(NO_LEADERS)
    for batch in batched(images, CHARTS_PER_MESSAGE):
        files, embeds = zip(*batch)
        await interaction.followup.send(files=files, embeds=embeds)


@bot.command()
async def meta(ctx):
    content = ctx.message.content.replace(f"!{ctx.invoked_with}", "").strip()
    content, prefix = get_prefix(content)
    if not has_dataset(prefix):
        await ctx.send(NO_DATASET)
        return
    try:
        images = await build_charts(content, prefix)
        if not images:
            await ctx.send(NO_LEADERS)
        for file, embed in images:
            await ctx.send(file=file, embed=embed)
    except Exception as e:
        print(e)
        await ctx.send(NO_LEADERS)


def main():
    # Load environment variables from .env file
    load_dotenv()

    # Load Discord token from environment
    token = os.getenv("DISCORD_TOKEN")

    if not token:
        raise ValueError("DISCORD_TOKEN not found in .env file")

    ## charts are drawn outside the main thread, where windowed backends don't work
    plt.switch_backend("Agg")
    bot.run(token)


if __name__ == "__main__":
    main()
