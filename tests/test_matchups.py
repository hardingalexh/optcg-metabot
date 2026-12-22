import pytest

from bot import matchups


def make_row(leader_id: str, opponent_id: str, total_games: int = 10) -> dict:
    return {
        "leader": leader_id,
        "leader_id": leader_id,
        "opponent": opponent_id,
        "opponent_id": opponent_id,
        "total_games": total_games,
        "total_w_pct": 50,
        "first_w_pct": 66.6666,
        "first_total_games": 6,
        "second_w_pct": "",
        "second_total_games": 4,
    }


def test_fetch_matchups_sorts_numerically_by_games(write_csv):
    write_csv(
        "out_all.csv",
        [make_row("A", "B", 9), make_row("A", "C", 100), make_row("D", "B", 500)],
    )
    result = matchups.fetch_matchups([{"card_id": "A"}])
    assert [m["opponent_id"] for m in result] == ["C", "B"]


def test_fetch_matchups_with_opponent(write_csv):
    write_csv("out_all.csv", [make_row("A", "B"), make_row("A", "C")])
    result = matchups.fetch_matchups([{"card_id": "A"}], [{"card_id": "C"}])
    assert [(m["leader_id"], m["opponent_id"]) for m in result] == [("A", "C")]


def test_fetch_matchups_reads_requested_dataset(write_csv):
    write_csv("out_all.csv", [make_row("A", "B")])
    write_csv("out_1b.csv", [make_row("A", "C")])
    result = matchups.fetch_matchups([{"card_id": "A"}], prefix="1b")
    assert [m["opponent_id"] for m in result] == ["C"]


@pytest.mark.xfail(reason="known bug: returns 9 matchups, the README documents 10")
def test_fetch_matchups_returns_top_ten(write_csv):
    write_csv("out_all.csv", [make_row("A", f"opp{i}") for i in range(12)])
    assert len(matchups.fetch_matchups([{"card_id": "A"}])) == 10


@pytest.mark.xfail(reason="known bug: mirror check compares against a missing key")
def test_fetch_matchups_skips_mirrors(write_csv):
    write_csv("out_all.csv", [make_row("A", "A")])
    assert matchups.fetch_matchups([{"card_id": "A"}], [{"card_id": "A"}]) == []


@pytest.mark.parametrize(
    "value, expected", [("52.3456", 52.35), ("", 0.0), (None, 0.0), ("N/A", 0.0)]
)
def test_round_float(value, expected):
    assert matchups.round_float(value) == expected


def test_format_matchup_response():
    (embed,) = matchups.format_matchup_response([make_row("A", "B")])
    fields = {field.name: field.value for field in embed.fields}
    assert fields["Leader"] == "A"
    assert fields["Opponent"] == "B"
    assert fields["Going First Win %"] == "66.67% (6 Games)"
    assert fields["Going Second Win %"] == "0.0% (4 Games)"
