"""Runs bot commands without connecting to discord, and captures the replies

Usage:
    uv run src/bot/harness.py "!market P roger"
    uv run src/bot/harness.py "/matchup leader:Buggy opponent:Enel"
"""

import argparse
import asyncio
import re
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import discord
import matplotlib.pyplot as plt
from discord.ext import commands

from bot.discord_bot import bot


@dataclass
class Reply:
    """A message the bot would have sent"""

    content: str | None = None
    embeds: list[discord.Embed] = field(default_factory=list)
    files: dict[str, bytes] = field(default_factory=dict)


def make_reply(content=None, *, embed=None, embeds=(), file=None, files=()) -> Reply:
    ## anything else passed when sending raises, so new options get added here on purpose
    reply = Reply(content, [embed] if embed else list(embeds))
    for f in [file] if file else files:
        reply.files[f.filename] = f.fp.read()
        f.close()
    return reply


class RecordingContext(commands.Context):
    """A command context that records replies instead of sending them"""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.replies = []

    async def send(self, content=None, **kwargs):
        self.replies.append(make_reply(content, **kwargs))


class RecordingInteraction:
    """A slash command interaction that records replies instead of sending them"""

    def __init__(self, author: str):
        self.user = SimpleNamespace(id=2, name=author, bot=False)
        self.replies = []
        self.responded = False
        self.response = SimpleNamespace(send_message=self.respond, defer=self.defer)
        self.followup = SimpleNamespace(send=self.follow_up)

    async def defer(self, *, thinking=False):
        ## discord only accepts one response, and it has to come before any followups
        if self.responded:
            raise RuntimeError("already responded, use followup.send")
        self.responded = True

    async def respond(self, content=None, **kwargs):
        await self.defer()
        self.replies.append(make_reply(content, **kwargs))

    async def follow_up(self, content=None, **kwargs):
        if not self.responded:
            raise RuntimeError("no response yet, use response.send_message")
        self.replies.append(make_reply(content, **kwargs))


async def run_slash_command(content: str, author: str = "tester") -> list[Reply]:
    """Runs a slash command, without discord's own checks on its options

    Args:
        content (str): the command and its options, like "/matchup leader:Buggy opponent:Enel"
        author (str, optional): name of the user running it. Defaults to "tester".

    Raises:
        commands.CommandNotFound: the command doesn't exist
        ValueError: an option is unknown or a required one is missing

    Returns:
        list[Reply]: everything the bot would have sent, in order
    """
    name, _, text = content.removeprefix("/").partition(" ")
    command = bot.tree.get_command(name)
    if command is None:
        raise commands.CommandNotFound(f"No slash command found in {content!r}")
    ## splits into the text before the first option, then alternating names and values
    before, *parts = re.split(r"(?:^|\s)(\w+):", text)
    options = {k: v.strip() for k, v in zip(parts[::2], parts[1::2])}
    names = {p.name for p in command.parameters}
    missing = {p.name for p in command.parameters if p.required} - set(options)
    if before.strip() or set(options) - names or missing:
        raise ValueError(f"Write options as name:value, using {sorted(names)}")
    interaction = RecordingInteraction(author)
    await command.callback(interaction, **options)
    return interaction.replies


async def run_command(content: str, author: str = "tester") -> list[Reply]:
    """Runs a message through the bot's command handling

    Args:
        content (str): the full message, like "!matchup Buggy"
        author (str, optional): name of the user sending it. Defaults to "tester".

    Raises:
        commands.CommandError: the command doesn't exist or raised an error

    Returns:
        list[Reply]: everything the bot would have sent, in order
    """
    message = SimpleNamespace(
        content=content,
        author=SimpleNamespace(id=2, name=author, bot=False),
        guild=None,
        channel=None,
        attachments=[],
        _state=None,
    )
    ## the bot has no user until it logs in
    with mock.patch.object(commands.Bot, "user", SimpleNamespace(id=1)):
        ctx = await bot.get_context(message, cls=RecordingContext)
    if ctx.command is None:
        raise commands.CommandNotFound(f"No command found in {content!r}")
    ## called directly because bot.invoke hides errors behind an event
    await ctx.command.invoke(ctx)
    return ctx.replies


def print_replies(replies: list[Reply], output_dir: Path) -> None:
    """Prints replies as text and saves their attachments

    Args:
        replies (list[Reply]): output of run_command
        output_dir (Path): directory to save attachments in
    """
    if not replies:
        print("(no reply)")
    for x, reply in enumerate(replies, start=1):
        print(f"--- reply {x} ---")
        if reply.content:
            print(reply.content)
        for embed in reply.embeds:
            for f in embed.fields:
                print(f"{f.name}: {f.value}")
            if embed.image.url:
                print(f"image: {embed.image.url}")
        for filename, data in reply.files.items():
            output_dir.mkdir(parents=True, exist_ok=True)
            path = output_dir / filename
            path.write_bytes(data)
            print(f"saved: {path}")


def main():
    arg_parser = argparse.ArgumentParser(description="Run a bot command locally")
    arg_parser.add_argument(
        "message", help='like "!matchup Buggy" or "/matchup leader:Buggy"'
    )
    arg_parser.add_argument("--output-dir", type=Path, default=Path("tmp"))
    args = arg_parser.parse_args()

    plt.switch_backend("Agg")
    run = run_slash_command if args.message.startswith("/") else run_command
    replies = asyncio.run(run(args.message))
    print_replies(replies, args.output_dir)


if __name__ == "__main__":
    main()
