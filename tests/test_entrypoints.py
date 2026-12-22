import os

import pytest

from bot import discord_bot
from scrapers import scraper


@pytest.mark.parametrize(
    "content, expected",
    [
        ("Luffy", ("Luffy", "all")),
        ("Luffy (1b)", ("Luffy", "1b")),
        ("(OP15) Luffy, Buggy", ("Luffy, Buggy", "OP15")),
        ("Luffy (op-15)", ("Luffy", "OP15")),
        ("Luffy (15)", ("Luffy", "OP15")),
        ("(Eastern)", ("", "eastern")),
        ("", ("", "all")),
    ],
)
def test_get_prefix(content, expected):
    assert discord_bot.get_prefix(content) == expected


def test_get_prefix_matches_dataset_filename(write_csv, data_dir):
    write_csv("out_OP15.csv", [{"leader_id": "A"}])
    _, prefix = discord_bot.get_prefix("Luffy (op15)")
    # compare names directly, since opening the file works on macOS either way
    assert f"out_{prefix}.csv" in os.listdir(data_dir)


def test_bot_registers_commands():
    assert {"matchup", "matchups", "market", "meta"} <= set(
        discord_bot.bot.all_commands
    )


def test_bot_requires_token(monkeypatch):
    monkeypatch.setattr(discord_bot, "load_dotenv", lambda: None)
    monkeypatch.delenv("DISCORD_TOKEN", raising=False)
    with pytest.raises(ValueError, match="DISCORD_TOKEN"):
        discord_bot.main()


def test_scraper_job_runs_leaders_before_stats(monkeypatch):
    calls = []
    monkeypatch.setattr(scraper, "remove_tmp_png_files", lambda: calls.append("tmp"))
    monkeypatch.setattr(scraper.leaders, "scrape", lambda: calls.append("leaders"))
    monkeypatch.setattr(scraper.stats, "scrape", lambda: calls.append("stats"))
    scraper.job()
    # stats.py reads the leaders.json that leaders.py writes
    assert calls == ["tmp", "leaders", "stats"]
