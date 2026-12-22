from scrapers import leaders as leader_scraper


def test_dedupe_leaders_drops_variants():
    leaders = [
        {"card_id": "OP01-001", "variant": 0},
        {"card_id": "OP01-001", "variant": 1},
        {"card_id": "OP01-002"},
    ]
    assert leader_scraper.dedupe_leaders(leaders) == [leaders[0], leaders[2]]
