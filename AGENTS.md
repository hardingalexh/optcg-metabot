# OPTCG-Metabot

A Discord bot that answers One Piece TCG matchup, meta and card price questions. See `README.md` for what each command does.

## Commands
Run everything from the repo root, since the code uses relative paths like `data/leaders.json`.

```bash
uv sync                                          # install
uv run pytest                                    # test, no network or token needed
uv run ruff check . && uv run ruff format .      # lint and format
uv run src/bot/harness.py "!matchup Buggy"       # run a bot command without Discord
uv run src/scrapers/leaders.py                   # scrape leaders and card images, run this first
uv run src/scrapers/stats.py                     # scrape matchup and meta stats
```

## Checking your work
1. Run the tests, `ruff check` and `ruff format --check`. CI runs all three on every PR.
2. For anything a user would see, run the command through the harness and read the reply. Open the image it saves if you changed a chart.

Don't start `discord_bot.py` to test something. It connects with the token in `.env`, which may be the live bot. The harness can't check login, slash command registration, permissions or Discord's message and upload limits, so say when a change depends on those.

`!matchup` and `!meta` need scraped data. `!market` calls the live card API.

## Layout
- `src/scrapers/leaders.py` writes `data/leaders.json` and `data/leader_images/`.
- `src/scrapers/stats.py` reads `leaders.json`, then writes `data/out_<dataset>.csv` (matchups) and `data/meta_<dataset>.csv` (one row per leader).
- `src/scrapers/scraper.py` runs both at startup and every night.
- `src/bot/discord_bot.py` defines the commands and sends every reply. The work happens in `matchups.py`, `meta_report.py` and `marketplace.py`.
- `src/bot/parser.py` turns user text like `UP Luffy` into leaders.
- `src/utils.py` holds code shared by the bot and scrapers.
- `docs/` is the public guide, a plain HTML page with no build step. Merging to `main` publishes it to GitHub Pages through `.github/workflows/pages.yml`.

The scraper and bot are separate processes that only share files in `data/`.

## Code style
Ruff handles formatting and import order. Beyond that:

- **Structure:** write small module-level functions that pass around dicts, lists and DataFrames. Don't add classes or abstractions unless the problem needs them.
- **Transforms:** prefer comprehensions for filtering and reshaping.
- **Type hints:** add them to all arguments and returns in new functions. Add them to older functions when you're changing them anyway.
- **Docstrings:** use Google style (`Args`, `Returns`, `Raises`) on functions used outside their module or with non-obvious behavior. Small self-explanatory helpers can skip them.
- **Comments:** use `##` for explanations and `#` only for commented-out code. Explain why, not what. Some existing code differs; leave it unless you're changing those lines.
- **Imports:** import names explicitly, never `import *`.
- **Entrypoints:** put startup work in `main()` behind `if __name__ == "__main__":`, so every module can be imported by tests.

## Scope
Keep changes to what was asked. If you notice another bug or something worth cleaning up, mention it instead of fixing it.

## Tests
- Test behavior through public functions. Test bot commands with `harness.run_command`, or `harness.run_slash_command` for slash commands, as in `tests/test_commands.py`.
- `tests/conftest.py` has the shared fixtures. `data_dir` runs a test in a temp folder with a `leaders.json`, and `write_csv` adds datasets to it. Real requests are blocked, so mock them.
- Build fixture data in code. `.gitignore` excludes `*.csv`, `*.json` and `*.png`, so fixture files would never be committed.
- A bug fix needs a test that fails without it. To record a bug without fixing it, use `@pytest.mark.xfail(reason="known bug: ...")`. These are strict, so remove the marker when the bug is fixed.

## Gotchas
- **New sets are added by hand:** extend the OP and EB ranges in `stats.scrape`. A set the stats site hasn't published prints `Failed to retrieve` and is skipped, which is expected.
- **Dataset names are case sensitive on Linux:** sets are uppercase (`OP15`), the rest are lowercase (`1b`, `eastern`). `get_prefix` normalizes what users type.
- **Order matters in `parse_leader`:** each word is tried as a color, card ID, set, name, then part of a card ID. `P` therefore means purple in leader searches, but promo in `!market`, which uses `utils.get_card_numbers` instead.
- **Every search needs a reply:** send a message when nothing is found. Don't repeat user text back, because it could contain `@everyone`.
- **`HEALTH_GAMES` stays at 5:** changing it makes the meta health index incomparable with past values.
- **The uv version is pinned twice:** keep `Dockerfile` and `.github/workflows/ci.yml` in step.
- **Dependencies live in `pyproject.toml` and `uv.lock`:** change them with `uv add`. `requirements.txt` is out of date and unused.

## Git
- Branch from `main` and open a PR. Don't commit to `main` directly.
- Write commit subjects in lowercase, starting with an "-ing" verb: `adding EB sets to scraper`. Use `-` bullets in the body when there are several changes.
- Update `README.md` in the same PR when a command, dataset or setup step changes. If Discord users would notice, update the guide in `docs/index.html` too. Its privacy policy has to match what the bot logs, stores and sends elsewhere.
