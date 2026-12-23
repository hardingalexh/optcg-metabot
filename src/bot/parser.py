import json


def retrieve_leaders():
    with open("data/leaders.json", "r") as jsonfile:
        leaders = json.load(jsonfile)
    return leaders


def as_color(token: str) -> list[str] | bool:
    color_map = {
        "u": "blue",
        "y": "yellow",
        "b": "black",
        "g": "green",
        "p": "purple",
        "r": "red",
    }
    token = token.lower()
    if len(token) == 0:
        return False
    if len(token) == 1 and token in color_map:
        ## case 1: single color abbreviation
        return [color_map[token]]
    elif len(token) == 2 and all(char in color_map for char in token):
        ## case 2: multi color abbreviation
        return [color_map[char] for char in token]
    elif all(char in color_map.values() for char in token.split("/")):
        ## case 3: full color names separated by /
        return token.split("/")
    else:
        return False


def as_leader(token: str) -> list[dict]:
    return [
        leader
        for leader in retrieve_leaders()
        if token.lower() in leader.get("name").lower()
    ]


def as_card_id(token: str) -> list[dict]:
    token = token.lower().replace("-", "")
    return [
        leader
        for leader in retrieve_leaders()
        if token == leader.get("card_id").lower().replace("-", "")
    ]


def as_set(token: str) -> str | bool:
    set_types = ["op", "eb", "prb", "st", "p"]
    token = token.lower().replace("-", "")
    ## for shorthand, ie changing 02 to OP02
    if len(token) == 2 and token.isdigit():
        token = f"op{token}"
    match = False
    for set_type in set_types:
        if token.startswith(set_type):
            number_part = token[len(set_type) :]
            if number_part == "":
                match = set_type.upper()
            elif number_part.isdigit():
                match = f"{set_type.upper()}{number_part}"
        if match:
            break
    return match


def parse_leader(leader):
    leaders = retrieve_leaders()
    leader_tokens = leader.split(" ")
    for token in leader_tokens:
        if as_color(token):
            leaders = [
                l
                for l in leaders
                if set(as_color(token)).issubset(set(l.get("color").lower().split("/")))
            ]
        elif as_card_id(token):
            ## checked before sets, since OP08-001 also looks like a set
            card_ids = [l.get("card_id") for l in as_card_id(token)]
            leaders = [l for l in leaders if l.get("card_id") in card_ids]
        elif as_set(token):
            leaders = [
                l for l in leaders if as_set(token).lower() == l.get("set").lower()
            ]
        elif as_leader(token):
            leaders = [l for l in leaders if token.lower() in l.get("name").lower()]
        else:
            leaders = [l for l in leaders if token.lower() in l.get("card_id").lower()]
    return leaders


def suggest_leaders(text: str) -> list[dict]:
    """Finds leaders for a search that may still be being typed

    Args:
        text (str): what the user has typed so far

    Returns:
        list[dict]: leaders containing every word, then any others the search would match
    """
    words = text.lower().split()
    ## parse_leader alone would read the start of a name as something else, like "bu" as black/blue
    partial = [
        l
        for l in retrieve_leaders()
        if all(
            word in f"{l.get('set')} {l.get('name')} {l.get('card_id')}".lower()
            for word in words
        )
    ]
    return partial + [l for l in parse_leader(text) if l not in partial]


def test():
    patterns = [
        "PB Luffy",
        "UP Luffy",
        "OP08 Pudding",
        "OP-09 Buggy",
        "OP12 Zoro",
        "Zoro",
        "OP-13 Sabo",
        "Boa",
        "Blue Jinbe",
    ]

    for pattern in patterns:
        result = parse_leader(pattern)
        print(f"Pattern: {pattern}")
        for leader in result:
            print(f"  - {leader['name']} ({leader['card_id']})")
        print()


if __name__ == "__main__":
    test()
