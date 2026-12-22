from types import SimpleNamespace

import pytest

import utils


@pytest.mark.parametrize(
    "set_str, expected",
    [("01", "OP01"), ("OP01", "OP01"), ("OP-01", "OP01"), ("prb-02", "PRB02")],
)
def test_parse_set(set_str, expected):
    assert utils.parse_set(set_str) == expected


@pytest.mark.parametrize(
    "card_id, filename",
    [
        ("OP01-001", "OP01/OP01-001_EN.webp"),
        ("OP01-001~0", "OP01/OP01-001_EN.webp"),
        ("OP01-001~2", "OP01/OP01-001_p2_EN.webp"),
    ],
)
def test_get_image_url(card_id, filename):
    assert utils.get_image_url(card_id).endswith(f"/one-piece/{filename}")


def test_get_card_numbers_filters_by_set(monkeypatch):
    cards = [
        {"card_id": "OP09-118", "variant": 0},
        {"card_id": "OP09-118", "variant": 1},
        {"card_id": "OP13-003", "variant": 0},
    ]
    urls = []

    def fake_get(url):
        urls.append(url)
        return SimpleNamespace(json=lambda: cards)

    monkeypatch.setattr(utils.requests, "get", fake_get)
    assert utils.get_card_numbers("09 Roger") == ["OP09-118~0", "OP09-118~1"]
    assert "q=Roger" in urls[0]
