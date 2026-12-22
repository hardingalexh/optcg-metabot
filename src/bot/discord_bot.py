import datetime
import os
import re

import discord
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
        prefix = match.group(1).strip()
        ## dataset files are uppercase for sets (OP15) and lowercase otherwise (1b)
        prefix = parser.as_set(prefix) or prefix.lower()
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
        leaders = content.split(",")
        parsed_leaders = parser.parse_leader(leaders[0].strip())
        if len(leaders) > 1:
            parsed_opponents = parser.parse_leader(leaders[1].strip())
        if len(leaders) == 1:
            matches = mu.fetch_matchups(parsed_leaders, prefix=prefix)
        if len(leaders) > 1:
            matches = mu.fetch_matchups(parsed_leaders, parsed_opponents, prefix=prefix)
        response_embeds = mu.format_matchup_response(matches)

        if not response_embeds:
            await ctx.send("No matchups found")
        elif len(response_embeds) <= 10:
            for embed in response_embeds:
                await ctx.send(embed=embed)
            ## searches with an opponent show every match, so nothing is left out
            if len(leaders) == 1:
                omitted = mu.find_omitted_leaders(parsed_leaders, matches, prefix)
                if omitted:
                    await ctx.send(mu.format_omitted_leaders(omitted))
        else:
            await ctx.send(
                f"Found {len(response_embeds)} matchups. Please refine your search to get fewer results."
            )
    else:
        # tournament mode enabled
        print(f"{ctx.author.name} searched in tournament mode")
        await ctx.send(
            "https://media2.giphy.com/media/v1.Y2lkPTc5MGI3NjExdmNiOTUzZzhxZWg1NmxuMHdmbzUwNXFseGp6ZzVyY2s1c3lnd2psNCZlcD12MV9pbnRlcm5hbF9naWZfYnlfaWQmY3Q9Zw/V6e0kch9OgUbph9jBB/giphy.gif"
        )
        await ctx.send("_No cheating in tournament mode!_ :clown:")


@bot.command()
async def matchups(ctx):
    await command_func(ctx)


@bot.command()
async def matchup(ctx):
    await command_func(ctx)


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


@bot.command()
async def meta(ctx):
    content = ctx.message.content.replace(f"!{ctx.invoked_with}", "").strip()
    content, prefix = get_prefix(content)
    if not has_dataset(prefix):
        await ctx.send(NO_DATASET)
        return
    try:
        images = meta_report.get_images(content, prefix)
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

    bot.run(token)


if __name__ == "__main__":
    main()
