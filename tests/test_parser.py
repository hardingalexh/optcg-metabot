import pytest

from bot import parser


def card_ids(leaders: list[dict]) -> list[str]:
    return [leader["card_id"] for leader in leaders]


@pytest.mark.parametrize(
    "token, expected",
    [
        ("U", ["blue"]),
        ("b", ["black"]),
        ("PY", ["purple", "yellow"]),
        ("Black", ["black"]),
        ("red/green", ["red", "green"]),
        ("", False),
        ("Luffy", False),
        ("x", False),
    ],
)
def test_as_color(token, expected):
    assert parser.as_color(token) == expected


@pytest.mark.parametrize(
    "token, expected",
    [
        ("OP08", "OP08"),
        ("op-08", "OP08"),
        ("EB01", "EB01"),
        ("PRB-02", "PRB02"),
        ("ST30", "ST30"),
        ("P", "P"),
        ("Pudding", False),
        ("08", False),
    ],
)
def test_as_set(token, expected):
    assert parser.as_set(token) == expected


@pytest.mark.parametrize(
    "query, expected",
    [
        ("Buggy", ["OP09-042"]),
        ("luffy", ["OP11-040", "OP13-001"]),
        ("UP Luffy", ["OP11-040"]),
        ("PU Luffy", ["OP11-040"]),
        ("OP08", ["OP08-001", "OP08-058"]),
        ("OP-08 Pudding", ["OP08-058"]),
        ("Blue", ["OP09-042", "OP11-040"]),
        ("OP09 Luffy", []),
        ("nonsense", []),
    ],
)
def test_parse_leader(data_dir, query, expected):
    assert card_ids(parser.parse_leader(query)) == expected


@pytest.mark.xfail(reason="known bug: a full card id is read as the set OP08001")
def test_parse_leader_by_card_id(data_dir):
    assert card_ids(parser.parse_leader("OP08-001")) == ["OP08-001"]


@pytest.mark.xfail(reason="known bug: 08 matches anywhere in the card id")
def test_parse_leader_by_set_shorthand(data_dir):
    assert card_ids(parser.parse_leader("08")) == ["OP08-001", "OP08-058"]
