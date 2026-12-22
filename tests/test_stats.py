import base64
import gzip
import json
from types import SimpleNamespace

import pytest

from scrapers import stats


def make_presence(leader: str, subjects: list[str], **overrides) -> dict:
    return {
        "leader": leader,
        "number_of_matches": 20,
        "wins": 15,
        "losses": 5,
        "subject": subjects,
        "subject_first_wins": [3] * len(subjects),
        "subject_first_losses": [1] * len(subjects),
        "subject_second_wins": [2] * len(subjects),
        "subject_second_losses": [4] * len(subjects),
        **overrides,
    }


def test_get_file_decodes_payload(monkeypatch):
    payload = {"leaders_presence": []}
    text = base64.b64encode(gzip.compress(json.dumps(payload).encode())).decode()
    monkeypatch.setattr(stats.requests, "get", lambda url: SimpleNamespace(text=text))
    assert stats.get_file("https://example.com") == payload


@pytest.mark.parametrize(
    "leader",
    ["OP09-042", "1xOP09-042", {"leader": "OP09-042"}, {"leader": "1xOP09-042"}],
)
def test_find_leader(leaders, leader):
    assert stats.find_leader(leader, leaders)["name"] == "Buggy"


def test_find_leader_unknown(leaders):
    assert stats.find_leader("Mobile", leaders) == {}


def test_parse_matchups(data_dir):
    data = {"leaders_presence": [make_presence("1xOP09-042", ["1xOP01-001"])]}
    output, meta = stats.parse_matchups(data)
    assert output == [
        {
            "leader": "OP09 Buggy",
            "leader_id": "OP09-042",
            "opponent": "OP01 Roronoa Zoro",
            "opponent_id": "OP01-001",
            "total_games": 10,
            "total_w_pct": 50,
            "first_w_pct": 75,
            "first_total_games": 4,
            "second_w_pct": pytest.approx(100 / 3),
            "second_total_games": 6,
        }
    ]
    assert meta == [
        {
            "leader": "OP09 Buggy",
            "leader_id": "OP09-042",
            "total_games": 20,
            "wins": 15,
            "losses": 5,
            "total_w_pct": 75,
        }
    ]


def test_parse_matchups_reads_counts_by_position(data_dir):
    presence = make_presence(
        "OP09-042", ["OP01-001", "OP08-001"], subject_first_wins=[3, 9]
    )
    output, _ = stats.parse_matchups({"leaders_presence": [presence]})
    assert [m["first_w_pct"] for m in output] == [75, 90]


def test_parse_matchups_skips_unknown_leaders(data_dir):
    data = {
        "leaders_presence": [
            make_presence("Mobile", ["OP01-001"]),
            make_presence("OP09-042", ["Mobile"]),
        ]
    }
    output, meta = stats.parse_matchups(data)
    assert output == []
    assert [m["leader_id"] for m in meta] == ["OP09-042"]


def test_parse_matchups_handles_zero_games(data_dir):
    zeroes = {
        key: [0]
        for key in (
            "subject_first_wins",
            "subject_first_losses",
            "subject_second_wins",
            "subject_second_losses",
        )
    }
    presence = make_presence("OP09-042", ["OP01-001"], number_of_matches=0, **zeroes)
    output, meta = stats.parse_matchups({"leaders_presence": [presence]})
    assert output[0]["total_w_pct"] == 0
    assert meta[0]["total_w_pct"] == "N/A"
