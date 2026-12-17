# Munich Quant Championship 2026/27

Independent team workspace for the [muniQuant championship at TUM](https://muniquant.org/), sponsored by Hudson River Trading. Each day has its own Python bot. All bots share an offline simulator so we can compare strategies under the same assumptions.

**First time here?** Read [CONTRIBUTING.md](CONTRIBUTING.md) for cloning, branches, commits and pull requests.

## Run Day 1

Use Python 3.11 or newer from the repository root. No packages, API key or sign-in required.

```sh
python run.py 1
python -m unittest discover -v
```

The first command generates fictional prices and compares Day 1 with flat, momentum and reversal signals. Each starter bot stays flat until its strategy is implemented. An undefined Sharpe appears as `n/a`. Nothing here starts a challenge or sends an order.

## Daily bots

The qualifier schedule lists 14 daily unlocks in December 2026. A folder number follows unlock order, even when the team plays a challenge later.

| Week 1 | Unlock | Week 2 | Unlock |
| --- | --- | --- | --- |
| [Day 01](day-01/bot.py) | Dec 17 | [Day 08](day-08/bot.py) | Dec 24 |
| [Day 02](day-02/bot.py) | Dec 18 | [Day 09](day-09/bot.py) | Dec 25 |
| [Day 03](day-03/bot.py) | Dec 19 | [Day 10](day-10/bot.py) | Dec 26 |
| [Day 04](day-04/bot.py) | Dec 20 | [Day 11](day-11/bot.py) | Dec 27 |
| [Day 05](day-05/bot.py) | Dec 21 | [Day 12](day-12/bot.py) | Dec 28 |
| [Day 06](day-06/bot.py) | Dec 22 | [Day 13](day-13/bot.py) | Dec 29 |
| [Day 07](day-07/bot.py) | Dec 23 | [Day 14](day-14/bot.py) | Dec 30 |

[Day 15](day-15/bot.py), [Day 16](day-16/bot.py) and [Day 17](day-17/bot.py) are undated reserve slots.

## Work on a bot

Edit the day's `bot.py` for public code. Its `target(closes, news)` function gets prices through the current close and headlines first tradable on the next bar. Return `-1` for short, `0` for flat or `1` for long. This example follows the last price move.

```python
def target(closes, news):
    if len(closes) < 2:
        return 0
    return (closes[-1] > closes[-2]) - (closes[-1] < closes[-2])
```

For a private experiment, copy the bot to `day-01/private/strategy.py` and use `python run.py 1 --local`. Only run code you have reviewed. The runner creates the day's ignored `private/` folder on first use.

### Use local history

Once the team has started its attempt, keep the ZIP, extracted data, organizer template, client and notes inside that day's `private/` folder. Extract the two CSV files there. Check the headers before replaying.

```sh
python run.py 1 --history
python run.py 1 --history --news --column close --bar-column bar
```

- `prices_hourly.csv` needs one positive close per row, oldest first. Select its price column with `--column`.
- With `--news`, the runner matches `news.csv`'s `tradable_from_bar` to the **start** of a price bar. Use matching ISO date-times and select the price timestamp with `--bar-column`. The first price has no preceding close, so replay starts with the next bar.
- Add `--local` to use your private strategy. The runner never loads the downloaded bot template automatically.

## The analysis hour

| Minutes | Team plan |
| --- | --- |
| 0–10 | Check timestamps, missing rows and the first tradable time of each headline. Reserve the latest stretch of history for validation. |
| 10–35 | One person tests a signal, one checks the data and one reviews assumptions and edge cases. |
| 35–50 | Compare with the baselines on the reserved stretch. Check costs, drawdown and completed trades. |
| 50–60 | Freeze one version, run tests and have a teammate review it before the live phase. |

The qualifier guide describes one team attempt per challenge. The live phase begins automatically after analysis. Fewer than eight completed trades reduce that challenge's points. Multiple fills can belong to a single trade.

## How to read the replay

[backtest.py](backtest.py) applies the target to the following close-to-close return. It charges 2.5 basis points per side by default, including the final exit. Reversing costs two sides. Sharpe uses all hourly returns, including flat hours, with sample standard deviation and annualization by √(252 × 12). Maximum drawdown is measured from peak equity.

This is an approximation. It skips lot rounding and order limits, charges only changes in target exposure, and counts a reversal as closing one trade and opening another. Only the organizer calculates official points.

**Fair play.** The qualifier forbids sharing live price paths between teams. Keep replay data, trading logs, personal links and keys out of Git, issues, pull requests, screenshots and AI prompts. Public tests use synthetic examples only.
