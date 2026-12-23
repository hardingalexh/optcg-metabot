# OPTCG-Metabot

This bot runs for the Cross Guild server, providing One Piece TCG matchup, meta and card price data when asked. There is a [guide for Discord users](https://discord.crossguild.gg/), which is published from the `docs` directory when changes merge to `main`.

## Bot Commands

| Command | What it shows |
| --- | --- |
| `!matchup <leader>` | The leader's top 10 matchups by games played, with win rates going first and second. If other matching leaders are left out, it names them. |
| `!matchup <leader>, <opponent>` | A specific matchup, including mirrors |
| `/matchup` | The same searches as a slash command, with suggestions for the leader, opponent and dataset |
| `!meta` | A chart of the top 20 leaders, plus the meta health gauge |
| `!meta <leader>` | A chart of the leader's top 20 matchups |
| `/meta` | The same charts as a slash command, with suggestions for the leader and dataset |
| `!market <set> <card>` | The card's image, latest price and price history |

`!matchups` works the same as `!matchup`.

### Choosing a leader
Leaders can be described in any of these ways, and combined to narrow the search:

| Type | Examples |
| --- | --- |
| Name | `Buggy`, `Luffy` |
| Color | `Blue`, `U`, `UP`, `blue/purple` |
| Set | `OP09`, `OP-09`, `09`, `EB01`, `ST10` |
| Card ID | `OP08-001` |
| Combined | `UP Luffy`, `OP09 Buggy` |

Color letters are `R`, `G`, `U` (blue), `P`, `B` (black) and `Y`.

#### When several leaders match
The bot uses every leader that matches instead of picking one. For example, `Buggy` matches both OP09 and OP16 Buggy:

| Command | What happens |
| --- | --- |
| `!matchup Buggy` | Matchups for every Buggy are ranked together by games played, and the top 10 are shown. A popular leader can fill all 10. |
| `!matchup Buggy, Enel` | Shows every Buggy against every Enel, or asks for a narrower search if there are more than 10 matchups |
| `!meta Buggy` | Makes a chart for each Buggy, or says there are too many if more than 10 leaders match |

To get one leader, add a set (`OP16 Buggy`) or use a card ID (`OP16-041`). A color only helps if the leaders' colors differ: `Blue Buggy` still matches both.

### Choosing a dataset
`!matchup` and `!meta` use the `all` dataset unless you add another in parentheses, like `!matchup Buggy (OP15)` or `!meta (1b)`. `/matchup` and `/meta` have a `dataset` option instead.

| Dataset | Data |
| --- | --- |
| `all` | Current stats |
| `1b`, `2b` | 1 billion and 2 billion bounty stats |
| `eastern` | Eastern stats |
| `special` | Special queue stats |
| `OP08`, `EB02`, ... | A past meta, for OP sets from `OP08` on and EB sets |

Capitalization doesn't matter, and sets can be shortened as above, like `(15)`. The bot says so if there's no data for a dataset, since not every set is published.

### Reading the meta chart
- **Left to right** is how much a leader is played, in standard deviations from the average of the leaders shown.
- **Bottom to top** is win rate, in points above or below 50%.
- **The meta health gauge** is the chance that your next 5 opponents all play different leaders. It uses every leader in the dataset, not just the 20 shown.

| Meta health | Label |
| --- | --- |
| Up to 30% | Unhealthy |
| 30% to 50% | Concentrated |
| 50% to 70% | Healthy |
| Over 70% | Very Diverse |

### Looking up card prices
Start with the set, then the card name: `!market OP09 Roger`, `!market 09 Roger` or `!market PRB02 Koby`. Use `P` for promos, like `!market P Roger`.

The bot posts one image for each treatment of the card (base, alt, SP, etc).

### Tournament mode
Set `TOURNAMENT_MODE = True` in `src/bot/discord_bot.py` to turn off `!matchup` and `/matchup` during an event. `!meta`, `/meta` and `!market` keep working.

## Dev Setup
This application leverages `uv` for managing environments, dependencies, and run scripts. Install `uv` with the [method of your choosing](https://docs.astral.sh/uv/getting-started/installation/).

1. Install dependencies by running `uv sync`.
2. Scrape the data, in this order. Files are saved to the `data` directory.
    1. `uv run src/scrapers/leaders.py`
    2. `uv run src/scrapers/stats.py`
3. Try a command without Discord: `uv run src/bot/harness.py "!matchup Buggy"`.

To connect to Discord, create a [Discord App](https://docs.discord.com/developers/quick-start/getting-started) with the message content intent enabled, and copy its token into a new `.env` file based on `.env.example`. Then run `uv run src/bot/discord_bot.py`. Slash commands are registered with Discord each time the bot starts.

*__Note__: use a separate app for development. If you run the live bot's token locally, both copies will answer your users.*

### Trying commands without Discord
`src/bot/harness.py` runs a message through the bot's real command handling and prints what it would send, so it doesn't need a token or a server:

```bash
uv run src/bot/harness.py "!market P Roger"
uv run src/bot/harness.py "/matchup leader:Buggy opponent:Enel"
```

Images are saved to `tmp`, or to `--output-dir` if you pass one. It doesn't cover logging in, registering slash commands, autocomplete, permissions, or Discord's own limits on messages and uploads.

### Tests and linting
These run on every pull request through GitHub Actions. To run them locally:

1. `uv run pytest`
2. `uv run ruff check .`
3. `uv run ruff format .`

Tests never touch the network, and run bot commands through the same harness. Known bugs are marked `xfail`; remove the marker when you fix one.

### Working with Claude
`AGENTS.md` describes the code style, layout and gotchas for AI agents. `CLAUDE.md` imports it, so only edit `AGENTS.md`.

## Data Scrapers
The scrapers in `src/scrapers` pull leaders from limitlesstcg.com and matchups from tcgmatchmaking.com.

1. `leaders.py` creates `leaders.json`, which has metadata for all leaders, and downloads leader card images for the `!meta` charts.
2. `stats.py` creates two files for each dataset. It needs `leaders.json` to run.
    1. `meta_X.csv` has each leader's games played and win rate.
    2. `out_X.csv` has each leader's matchups.
3. `scraper.py` runs both at startup and every night at midnight, using the [schedule package](https://schedule.readthedocs.io/en/stable/). In Docker, it also clears old images from `tmp`.

When a new set comes out, extend the set ranges in `scrape` in `stats.py`.

## Deployment
The `run.sh` bash script runs both the scraper and discord bot as background tasks, with logs in the `logs` directory. To build and deploy the docker image:

1. `docker build . -t buggy-bot`
2. `docker run -d --restart always buggy-bot`

*__Note__: the build copies your `.env` file into the image, so don't push the image to a public registry.*
