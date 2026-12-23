import asyncio
import json
import threading
from io import BytesIO
from types import SimpleNamespace

import pytest
import requests
from discord.ext import commands
from PIL import Image

from bot import discord_bot, harness

PNG_HEADER = b"\x89PNG"


def run(content: str) -> list[harness.Reply]:
    return asyncio.run(harness.run_command(content))


def run_slash(content: str) -> list[harness.Reply]:
    return asyncio.run(harness.run_slash_command(content))


def field_values(reply: harness.Reply, name: str) -> list[str]:
    return [f.value for embed in reply.embeds for f in embed.fields if f.name == name]


def make_matchup(leader_id: str, opponent_id: str, total_games: int = 10) -> dict:
    return {
        "leader": leader_id,
        "leader_id": leader_id,
        "opponent": opponent_id,
        "opponent_id": opponent_id,
        "total_games": total_games,
        "total_w_pct": 50,
        "first_w_pct": 60,
        "first_total_games": 5,
        "second_w_pct": 40,
        "second_total_games": 5,
    }


@pytest.fixture
def leader_images(data_dir, leaders):
    for leader in leaders:
        image = Image.new("RGB", (600, 838))
        image.save(data_dir / "leader_images" / f"{leader['card_id']}.png")


@pytest.fixture
def card_api(data_dir, monkeypatch):
    """Fakes the limitless card search, price and image endpoints"""
    cards = [
        {"card_id": "P-107", "variant": 0, "id": 1},
        {"card_id": "OP09-118", "variant": 0, "id": 2},
    ]
    image = BytesIO()
    Image.new("RGB", (60, 84)).save(image, "png")

    def fake_get(url):
        if "/dm/search" in url:
            payload = cards
        elif "/dm/cards" in url:
            payload = [card for card in cards if card["card_id"] in url]
        elif url.endswith("/prices"):
            payload = {"tcgplayer": [[1_700_000_000_000, 500]]}
        else:
            payload = None
        return SimpleNamespace(ok=True, content=image.getvalue(), json=lambda: payload)

    monkeypatch.setattr(requests, "get", fake_get)
    return cards


@pytest.mark.parametrize("command", ["!matchup", "!matchups"])
def test_matchup(write_csv, command):
    write_csv(
        "out_all.csv",
        [make_matchup("OP09-042", "OP01-001"), make_matchup("OP01-001", "OP09-042")],
    )
    (reply,) = run(f"{command} Buggy")
    assert field_values(reply, "Opponent") == ["OP01-001"]


def test_matchup_with_opponent_and_dataset(write_csv):
    write_csv("out_all.csv", [make_matchup("OP09-042", "OP01-001", 1)])
    write_csv("out_OP15.csv", [make_matchup("OP09-042", "OP01-001", 99)])
    (reply,) = run("!matchup Buggy, OP01-001 (op15)")
    assert field_values(reply, "Games Played") == ["99"]


def test_matchup_names_omitted_leaders(write_csv):
    popular = [make_matchup("OP11-040", f"opp{i}", 100) for i in range(10)]
    write_csv("out_all.csv", [*popular, make_matchup("OP13-001", "OP01-001", 1)])
    replies = run("!matchup Luffy")
    assert len(replies) == 11
    assert "OP13 Monkey.D.Luffy (`OP13-001`)" in replies[-1].content
    ## a specific search has nothing to leave out
    assert all(reply.embeds for reply in run("!matchup OP11 Luffy"))


def test_matchup_not_found(write_csv):
    write_csv("out_all.csv", [make_matchup("OP01-001", "OP09-042")])
    (reply,) = run("!matchup nonsense")
    assert reply.content == "No matchups found"


def test_matchup_asks_to_refine_broad_searches(write_csv, leaders):
    ids = [leader["card_id"] for leader in leaders]
    write_csv("out_all.csv", [make_matchup(a, b) for a in ids for b in ids])
    (reply,) = run("!matchup D, D")  # four leaders have a d in their name
    assert reply.content.startswith("Found 16 matchups")


def test_matchup_in_tournament_mode(monkeypatch):
    monkeypatch.setattr(discord_bot, "TOURNAMENT_MODE", True)
    replies = run("!matchup Buggy")
    assert "No cheating" in replies[-1].content


def test_slash_matchup(write_csv):
    write_csv(
        "out_all.csv",
        [make_matchup("OP09-042", "OP01-001"), make_matchup("OP09-042", "OP08-001")],
    )
    (reply,) = run_slash("/matchup leader:Buggy")
    assert field_values(reply, "Opponent") == ["OP01-001", "OP08-001"]
    assert reply.content is None


def test_slash_matchup_with_opponent(write_csv):
    write_csv(
        "out_all.csv",
        [make_matchup("OP09-042", "OP01-001"), make_matchup("OP09-042", "OP08-001")],
    )
    (reply,) = run_slash("/matchup leader:OP09-042 opponent:OP08 Chopper")
    assert field_values(reply, "Opponent") == ["OP08-001"]


def test_slash_matchup_names_omitted_leaders(write_csv):
    rows = [make_matchup("OP11-040", "OP01-001", 100 + i) for i in range(10)]
    write_csv("out_all.csv", [*rows, make_matchup("OP13-001", "OP01-001", 1)])
    (reply,) = run_slash("/matchup leader:Luffy")
    assert len(reply.embeds) == 10
    assert "OP13-001" in reply.content


def test_slash_matchup_dataset(write_csv):
    write_csv("out_OP15.csv", [make_matchup("OP09-042", "OP01-001")])
    (reply,) = run_slash("/matchup leader:Buggy dataset:op-15")
    assert field_values(reply, "Leader") == ["OP09-042"]


@pytest.mark.parametrize(
    "options, expected",
    [
        ("leader:nonsense", "No matchups found"),
        ("leader:Buggy opponent:nonsense", "No matchups found"),
        ("leader:Buggy dataset:op99", "No data found for that dataset."),
    ],
)
def test_slash_matchup_not_found(write_csv, options, expected):
    write_csv("out_all.csv", [make_matchup("OP09-042", "OP01-001")])
    (reply,) = run_slash(f"/matchup {options}")
    assert reply.content == expected
    assert not reply.embeds


def test_slash_matchup_too_many_results(write_csv, leaders):
    ids = [leader["card_id"] for leader in leaders]
    write_csv("out_all.csv", [make_matchup(a, b) for a in ids for b in ids])
    (reply,) = run_slash("/matchup leader:D opponent:D")
    assert reply.content.startswith("Found 16 matchups")


def test_slash_matchup_in_tournament_mode(monkeypatch):
    monkeypatch.setattr(discord_bot, "TOURNAMENT_MODE", True)
    replies = run_slash("/matchup leader:Buggy")
    assert "No cheating" in replies[-1].content


def test_leader_suggestions(data_dir):
    (choice,) = asyncio.run(discord_bot.suggest_leaders(None, "buggy"))
    assert choice.name == "OP09 Buggy (OP09-042)"
    assert choice.value == "OP09-042"


def test_leader_suggestions_stay_under_discord_limit(data_dir, leaders):
    (data_dir / "leaders.json").write_text(json.dumps(leaders * 5))
    choices = asyncio.run(discord_bot.suggest_leaders(None, ""))
    assert len(choices) == 25


def test_dataset_suggestions(write_csv):
    for name in ("all", "OP14", "OP15"):
        write_csv(f"out_{name}.csv", [make_matchup("OP09-042", "OP01-001")])
    choices = asyncio.run(discord_bot.suggest_datasets(None, "op"))
    assert [c.value for c in choices] == ["OP15", "OP14"]


def test_market_only_shows_requested_set(card_api):
    (reply,) = run("!market P roger")
    assert list(reply.files) == ["P-107~0.png"]
    assert reply.files["P-107~0.png"].startswith(PNG_HEADER)
    assert reply.embeds[0].image.url == "attachment://P-107~0.png"


def test_market_not_found(card_api):
    (reply,) = run("!market EB01 roger")
    assert reply.content.startswith("No cards found")


def test_meta(write_csv, leader_images, leaders):
    rows = [
        {"leader_id": leader["card_id"], "total_games": 10 + i, "total_w_pct": 50 + i}
        for i, leader in enumerate(leaders)
    ]
    write_csv("meta_all.csv", rows)
    # the scraper always writes both files for a dataset
    write_csv("out_all.csv", [make_matchup("OP09-042", "OP01-001")])
    (reply,) = run("!meta")
    assert reply.files["meta.png"].startswith(PNG_HEADER)


def test_meta_for_leader(write_csv, leader_images):
    write_csv(
        "out_all.csv",
        [
            make_matchup("OP09-042", "OP01-001", 10),
            make_matchup("OP09-042", "OP08-001", 20),
        ],
    )
    (reply,) = run("!meta Buggy")
    assert list(reply.files) == ["OP09-042.png"]


def test_meta_not_found(write_csv):
    write_csv("out_all.csv", [make_matchup("OP09-042", "OP01-001")])
    (reply,) = run("!meta nonsense")
    assert reply.content.startswith("No leaders found")


def test_slash_meta(write_csv, leader_images, leaders):
    rows = [
        {"leader_id": leader["card_id"], "total_games": 10 + i, "total_w_pct": 50 + i}
        for i, leader in enumerate(leaders)
    ]
    write_csv("meta_OP15.csv", rows)
    write_csv("out_OP15.csv", [make_matchup("OP09-042", "OP01-001")])
    (reply,) = run_slash("/meta dataset:op15")
    assert reply.files["meta.png"].startswith(PNG_HEADER)
    assert reply.embeds[0].image.url == "attachment://meta.png"


def test_slash_meta_splits_charts_between_messages(write_csv, leader_images):
    ids = ["OP08-001", "OP08-058", "OP11-040", "OP13-001"]
    write_csv(
        "out_all.csv",
        [
            make_matchup(leader_id, opponent_id, games)
            for leader_id in ids
            for opponent_id, games in [("OP01-001", 10), ("OP09-042", 20)]
        ],
    )
    ## O and N are both in all four names
    replies = run_slash("/meta leader:o n")
    assert [len(reply.files) for reply in replies] == [3, 1]
    assert [len(reply.embeds) for reply in replies] == [3, 1]


@pytest.mark.parametrize(
    "options, expected",
    [
        ("leader:nonsense", "No leaders found"),
        ("dataset:op99", "No data found for that dataset."),
    ],
)
def test_slash_meta_not_found(write_csv, options, expected):
    write_csv("out_all.csv", [make_matchup("OP09-042", "OP01-001")])
    (reply,) = run_slash(f"/meta {options}")
    assert reply.content.startswith(expected)


def test_slash_meta_too_many_leaders(write_csv, data_dir, leaders):
    (data_dir / "leaders.json").write_text(json.dumps(leaders * 2))
    write_csv("out_all.csv", [make_matchup("OP09-042", "OP01-001")])
    (reply,) = run_slash("/meta leader:o")
    assert "too many leaders" in reply.content


@pytest.mark.parametrize("run_meta", [lambda: run("!meta"), lambda: run_slash("/meta")])
def test_meta_keeps_bot_responsive(write_csv, monkeypatch, run_meta):
    def on_main_thread():
        return threading.current_thread() is threading.main_thread()

    calls = []
    monkeypatch.setattr(
        discord_bot.meta_report,
        "get_images",
        lambda *args: calls.append(on_main_thread()) or [],
    )
    write_csv("out_all.csv", [make_matchup("OP09-042", "OP01-001")])
    run_meta()
    assert calls == [False]


@pytest.mark.parametrize(
    "content", ["!matchup Buggy (op99)", "!meta (op99)", "!meta Buggy (op99)"]
)
def test_missing_dataset(data_dir, content):
    (reply,) = run(content)
    assert reply.content == "No data found for that dataset."


@pytest.mark.parametrize("content", ["!nonsense", "matchup Buggy", ""])
def test_harness_rejects_unknown_commands(content):
    with pytest.raises(commands.CommandNotFound):
        run(content)


def test_harness_rejects_unknown_slash_commands():
    with pytest.raises(commands.CommandNotFound):
        run_slash("/nonsense")


@pytest.mark.parametrize("options", ["", "Buggy", "leader:Buggy nonsense:1"])
def test_harness_rejects_invalid_slash_options(options):
    with pytest.raises(ValueError, match="name:value"):
        run_slash(f"/matchup {options}")


def test_harness_surfaces_command_errors(write_csv, monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("broken")

    write_csv("out_all.csv", [make_matchup("OP09-042", "OP01-001")])
    monkeypatch.setattr(discord_bot.mu, "fetch_matchups", broken)
    with pytest.raises(commands.CommandInvokeError) as error:
        run("!matchup Buggy")
    assert isinstance(error.value.original, RuntimeError)


def test_print_replies(tmp_path, capsys):
    harness.print_replies([], tmp_path)
    harness.print_replies([harness.Reply("hello", files={"a.png": b"x"})], tmp_path)
    output = capsys.readouterr().out
    assert "(no reply)" in output
    assert "hello" in output
    assert (tmp_path / "a.png").read_bytes() == b"x"
