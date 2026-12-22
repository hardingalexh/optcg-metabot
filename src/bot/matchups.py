import csv
from collections import Counter

import discord


def load_matchup_data(prefix: str = "all") -> list[dict]:
    with open(f"data/out_{prefix}.csv", "r") as csvfile:
        reader = csv.DictReader(csvfile)
        return list(reader)


def fetch_matchups(
    leaders: list[dict], opponents: list[dict] = [], prefix: str = "all"
) -> list[dict]:
    matchup_data = load_matchup_data(prefix)
    matchups = []
    if len(opponents) == 0:
        matchups = [
            m
            for m in matchup_data
            if any(m.get("leader_id") == leader.get("card_id") for leader in leaders)
        ]
        matchups.sort(key=lambda x: int(x.get("total_games")), reverse=True)
        matchups = matchups[0:10]
    else:
        for leader in leaders:
            for opponent in opponents:
                matchup = next(
                    (
                        m
                        for m in matchup_data
                        if m.get("leader_id") == leader.get("card_id")
                        and m.get("opponent_id") == opponent.get("card_id")
                    ),
                    None,
                )
                if matchup:
                    matchups.append(matchup)
    return matchups


def find_omitted_leaders(
    leaders: list[dict], shown: list[dict], prefix: str = "all"
) -> list[dict]:
    """Finds leaders that matched a search and have data, but aren't in the results

    Args:
        leaders (list[dict]): the leaders that matched the search
        shown (list[dict]): the matchups being shown
        prefix (str, optional): the dataset prefix. Defaults to "all".

    Returns:
        list[dict]: the omitted leaders, most played first
    """
    shown_ids = {m.get("leader_id") for m in shown}
    games = Counter()
    for m in load_matchup_data(prefix):
        games[m.get("leader_id")] += int(m.get("total_games"))
    omitted = [
        l
        for l in leaders
        if l.get("card_id") not in shown_ids and games[l.get("card_id")] > 0
    ]
    return sorted(omitted, key=lambda l: games[l.get("card_id")], reverse=True)


def format_omitted_leaders(leaders: list[dict], limit: int = 10) -> str:
    """Formats the message naming leaders that were left out of the results

    Args:
        leaders (list[dict]): output of find_omitted_leaders
        limit (int, optional): how many leaders to name. Defaults to 10.

    Returns:
        str: the message to send
    """
    ## promo sets start with an asterisk, which discord reads as italics
    names = [
        f"{l.get('set').lstrip('*')} {l.get('name')} (`{l.get('card_id')}`)"
        for l in leaders[:limit]
    ]
    if len(leaders) > limit:
        names.append(f"{len(leaders) - limit} more")
    return f"Also matched: {', '.join(names)}. Search by card ID to see one leader's matchups."


def round_float(value: str) -> float:
    try:
        return round(float(value), 2)
    except ValueError, TypeError:
        return 0.0


def format_matchup_response(matchups: list[dict]) -> str:
    response_lines = []
    for matchup in matchups:
        e = discord.Embed()
        fields = [
            {"name": "Leader", "value": matchup.get("leader"), "inline": True},
            {"name": "Opponent", "value": matchup.get("opponent"), "inline": True},
            {
                "name": "Games Played",
                "value": matchup.get("total_games"),
                "inline": True,
            },
            {
                "name": "Going First Win %",
                "value": f"{round_float(matchup.get('first_w_pct'))}% ({matchup.get('first_total_games')} Games)",
                "inline": True,
            },
            {
                "name": "Going Second Win %",
                "value": f"{round_float(matchup.get('second_w_pct'))}% ({matchup.get('second_total_games')} Games)",
                "inline": True,
            },
        ]
        for field in fields:
            e.add_field(**field)
        response_lines.append(e)
    return response_lines
