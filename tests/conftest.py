import csv
import json

import matplotlib
import pytest
import requests

matplotlib.use("Agg")

LEADERS = [
    ("OP01-001", "OP01", "Roronoa Zoro", "red"),
    ("OP08-001", "OP08", "Tony Tony.Chopper", "red/green"),
    ("OP08-058", "OP08", "Charlotte Pudding", "purple/yellow"),
    ("OP09-042", "OP09", "Buggy", "blue"),
    ("OP11-040", "OP11", "Monkey.D.Luffy", "blue/purple"),
    ("OP13-001", "OP13", "Monkey.D.Luffy", "red/green"),
    ("OP16-080", "OP16", "Marshall.D.Teach", "black/yellow"),
]


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Fails any test that makes a real request instead of mocking it"""

    def blocked(self, method, url, *args, **kwargs):
        raise AssertionError(f"unmocked request: {method} {url}")

    monkeypatch.setattr(requests.Session, "request", blocked)


@pytest.fixture
def leaders() -> list[dict]:
    keys = ("card_id", "set", "name", "color")
    return [dict(zip(keys, leader)) for leader in LEADERS]


@pytest.fixture
def data_dir(tmp_path, monkeypatch, leaders):
    """Runs the test from a temp directory with a populated data/leaders.json"""
    data = tmp_path / "data"
    (data / "leader_images").mkdir(parents=True)
    (tmp_path / "tmp").mkdir()
    (data / "leaders.json").write_text(json.dumps(leaders))
    monkeypatch.chdir(tmp_path)
    return data


@pytest.fixture
def write_csv(data_dir):
    """Writes a list of dicts to a csv in the data directory"""

    def write(filename: str, rows: list[dict]):
        with open(data_dir / filename, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)

    return write
