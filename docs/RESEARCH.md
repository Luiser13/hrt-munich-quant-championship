# Bot contract and backtesting

[Session checklist](SESSION.md) · [Starter bot](../templates/bot.py) · [Simulator](../engine/backtest.py)

## One function

Write `target(state)` in `days/day-XX/bot.py`. Return an integer target in **lots**. `-1` means short one lot, `0` closes the position and `1` means long one lot. Return `state.position` to hold. These are absolute positions. A switch from −1 to +1 buys two lots.

| Field | What you know |
|---|---|
| `state.bar` | Start of the just-closed hour, e.g. `2030-01-07 09:00` |
| `state.next_bar` | Start of the next tradable hour, possibly the next weekday |
| `state.closes` | Up to 240 closes, oldest first, including the just-closed bar |
| `state.news` | Newly tradable headline dictionaries, grouped by `tradable_from_bar` |
| `state.position` | Current signed lots |

A 09:35 headline tradable at 10:00 arrives at the close of the 09:00 bar. The decision can use that close. The 10:00 close is still unknown. Several headlines may arrive together. A fresh session starts flat. Pre-open headlines from the snapshot wait for the first fresh tick.

Use a self-contained, deterministic file up to 64 KiB. Helpers can use `math`, `statistics`, `collections`, `datetime` for parsing, `bisect`, `itertools`, `typing` and `from engine.strategy import State`. Avoid global state, file access, wall clocks, printing and external calls. Keep the decision fast enough for a tick every half second.

## Selection

These are team defaults. Set them in [the tournament code](../engine/tournament.py) before starting.

1. Compare on the middle 20%. Require positive net P&L, positive full-path Sharpe and at least eight completed trades **in that window**.
2. Rank by higher uncapped Sharpe, smaller maximum drawdown, higher return, then username. A bot that crashes, times out or changes extra files is skipped. Review skipped entries before freezing.
3. Freeze the last comparison. The first qualifying bot to pass the same criteria on the last 10% wins. Stop immediately. If none pass by 05:00, stay flat.

The timer uses the seconds you enter. Include the five minutes reserved for deployment. The final window helps pick a bot, so it cannot independently prove performance. Eight trades is our screen. Official points depend on the field and the live session.

## Luis's commands

| Task | Command |
|---|---|
| Check your working file on 20% | `python scripts/backtest.py --day 01` |
| Compare committed local branches | `python scripts/tournament.py --day 01` |
| Read team branches from origin | `python scripts/tournament.py --day 01 --fetch` |
| Compare a subset | Append `--users luis javi` |
| Lock the last ranking | `python scripts/tournament.py --day 01 --freeze` |
| Validate in order | `python scripts/validate.py --day 01 --seconds-left 1200` |

Use the same local `main` commit throughout. The script reads branch commits without checking them out. With `--fetch` it reads named branches on `origin`. It never approves or merges PRs. Check PR status and reviews on GitHub.

Each bot runs in a fresh Python process with a 15-second limit. Source checks and process isolation catch common mistakes. Only run code reviewed by the team. Python can still access local resources. Keep account keys away from research.

`private/selection/` holds the comparison, frozen order and validation record. Repeating validation shows the recorded decision. If it was interrupted, stay flat. Changed history or engine files invalidate the run. Deployment checks the bytes of the winning file because a squash merge changes the Git commit ID.

## Accounting

The simulator starts each window with $1,000,000 and one instrument. One lot is 25 tonnes. A changed target pays 2.5 basis points per side on traded notional. Reversals pay twice. A new position earns only the next close-to-close move. The final mark includes an estimated exit charge. A trade must be held through a bar and closed to count.

Hourly returns include flat hours. Sharpe uses sample standard deviation and annualizes with `sqrt(252 × 12)`. Zero variance gives an undefined Sharpe. The simulator assumes immediate fills, no competing writers and no latency. It does not model stale signals or rejected live orders.

[Scoring](../engine/scoring.py) retains field-based point estimates and the best 11 of 14 totals. Run `python -m engine.scoring days/day-01/private/scores.csv` on a local CSV with columns `day,points,return` and decimal returns.
