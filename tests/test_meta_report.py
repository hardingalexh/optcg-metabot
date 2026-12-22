import discord
import pandas as pd
import pytest
from PIL import Image

from bot import meta_report


def make_meta_rows(count: int) -> list[dict]:
    return [
        {
            "leader": f"Leader {i}",
            "leader_id": f"L{i}",
            "total_games": 100 + i,
            "total_w_pct": 45 + i % 10,
        }
        for i in range(count)
    ]


def test_meta_health_index_matches_hand_calculation():
    # two even leaders, two games: half the time the opponents differ
    assert meta_report.meta_health_index(pd.Series([10, 10]), n=2) == pytest.approx(0.5)
    # birthday problem: 5 draws from 10 even leaders
    expected = 10 * 9 * 8 * 7 * 6 / 10**5
    assert meta_report.meta_health_index(pd.Series([7] * 10)) == pytest.approx(expected)


def test_meta_health_index_is_zero_with_too_few_leaders():
    assert meta_report.meta_health_index(pd.Series([10] * 4), n=5) == 0


@pytest.mark.parametrize(
    "leader_count, label",
    [(5, "Unhealthy"), (10, "Concentrated"), (20, "Healthy"), (100, "Very Diverse")],
)
def test_compute_meta_health_bands(write_csv, leader_count, label):
    write_csv("meta_all.csv", [{"total_games": 10}] * leader_count)
    health = meta_report.compute_meta_health()
    assert health["label"] == label
    assert health["effective_leaders"] == pytest.approx(leader_count)


def test_fetch_data_keeps_top_twenty_and_centers_win_rate(write_csv):
    write_csv("meta_all.csv", make_meta_rows(25))
    result = meta_report.fetch_data(None)
    assert len(result) == 20
    assert result.iloc[0]["total_games"] == 124
    assert result.iloc[0]["total_w_pct"] == -1
    assert result["total_games_std"].mean() == pytest.approx(0)


def test_fetch_data_drops_leaders_without_games(write_csv):
    rows = make_meta_rows(3)
    rows[0]["total_w_pct"] = "N/A"
    write_csv("meta_all.csv", rows)
    assert set(meta_report.fetch_data(None)["leader_id"]) == {"L1", "L2"}


def test_fetch_data_for_leader_uses_opponent_ids(write_csv):
    row = {"total_games": 10, "total_w_pct": 60}
    write_csv(
        "out_all.csv",
        [
            {"leader_id": "A", "opponent_id": "B", **row},
            {"leader_id": "C", "opponent_id": "D", **row},
        ],
    )
    assert list(meta_report.fetch_data("A")["leader_id"]) == ["B"]


def test_get_images_smoke(write_csv, monkeypatch):
    write_csv("meta_all.csv", make_meta_rows(6))
    monkeypatch.setattr(
        meta_report,
        "retrieve_leader_image",
        lambda leader_id: Image.new("RGB", (600, 838)),
    )
    ((file, embed),) = meta_report.get_images("")
    file.close()
    assert isinstance(file, discord.File)
    assert embed.image.url == "attachment://meta.png"


def test_get_images_rejects_too_many_leaders(monkeypatch):
    monkeypatch.setattr(meta_report.parser, "parse_leader", lambda param: [{}] * 11)
    with pytest.raises(Exception, match="too many leaders"):
        meta_report.get_images("B")
