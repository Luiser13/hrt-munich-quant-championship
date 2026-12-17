# Offline research and scoring

Use Python 3.11+ from the repository root. On Windows, `py -3` works in place of `python`. The tools use only the standard library. They never start a challenge or submit orders. Keep data, report output, strategy choices and any account details private.

## Try it without competition files

```sh
python research.py 1
python run.py 1 --benchmarks -2 3
python -m unittest discover -v
```

The first command searches a fictional series with a deliberate 11:00 effect. The second runs the existing Day 1 bot and baselines on a separate random demo using the guide's illustrative benchmark range. Neither demo predicts competition performance.

## Research a day

When history is available locally, use the matching `days/day-NN/private/` folder. Choose the validation settings before viewing results. If the bar start column is named `timestamp`, add `--bar-column timestamp` to both commands.

```sh
python research.py 1 --history --news --exposures 0.5 1 --top 5
python run.py 1 --history --news --benchmarks -2 3
```

- `prices_hourly.csv` needs positive `close` prices and ISO `bar` start timestamps in strictly increasing order. Override names with `--column` and `--bar-column`. The research scanner needs calendar timestamps even without news.
- `--news` reads `news.csv`. Its `tradable_from_bar` must match a bar start. Use consistent time zones. Each row is released at the preceding close. The first bar has no preceding close and events outside the replay are skipped. The scanner uses `sentiment` (positive or negative) and optional `category`, `window` and `strength` (0 to 1). Check the aligned headline count and any warnings.
- The scanner reads data only. The daily replay loads the selected day's `bot.py`, or a reviewed `private/strategy.py` with `--local`. Both keep the two-argument `target(closes, news)` contract. Calendar rules in the scanner use the next scheduled bar from the history. The daily callback has no clock argument.

## Read the results in order

1. **Selection.** The default split uses five equal-length sessions, one for discovery, three for walk-forward validation and one for the final test. Use `--folds N` to change the number of validation sessions. Set `--session-bars N` to match a known live horizon in simulated hours. The default divides the available intervals evenly and makes no assumption about the live horizon. The trade penalty is sensitive to this choice. Each session requires at least eight bars. Extra history precedes the sessions and can warm up price features and identify available categories.
2. **Walk-forward validation.** The first session and its prefix define the candidate set. Each validation pick uses only the completed earlier sessions. Positions start flat and the eight-trade factor resets in each session. The scanner ranks by mean estimated session points, breaking ties by worst session points and then mean return. The selection table includes the discovery session, so use the walk-forward rows to assess the selection process.
3. **Final test.** The leading rule is frozen before the last session. Compare its net return, Sharpe, drawdown and completed trades with flat, three-bar momentum, reversal and the same rule at twice the cost. No other candidates are selected on this window. Repeated tuning on this result consumes the holdout. Use fresh data for a new independent test.
4. **Uncertainty.** With at least 120 final bars, the report shows the middle 95% of 1,000 resampled hourly means in basis points. It resamples consecutive 12-bar blocks with wraparound and a fixed seed. This descriptive interval can miss longer dependence, regime changes and the effect of testing many rules. A high score alone does not establish a persistent pattern.

### Candidate definitions

- Follow or fade price changes over 1, 3, 6, 12 or 24 bars. Additional three-bar rules compare the mean squared return over the last six bars with the preceding eighteen to filter volatility regimes.
- Go long or short by hour or weekday of the next scheduled bar. The scanner treats timestamps as known calendar information and never uses the next close in a decision.
- Follow or fade news with sentiment, strength (at least 0.7), category, publication window and category-by-window filters. Up to six categories and three windows are selected by past frequency. Opposing votes cancel. Delays are 0, 1 or 3 bars.
- Price and news rules hold for 1, 3 or 6 bars. New entries wait for that period to end. Consecutive same-side targets remain one position. Exposure defaults to 100%. To compare sizing, supply positive fractions up to 1 with `--exposures`.

Use `--json` to print a machine-readable report with parameters, session boundaries, scores, warnings and controls. A rule can be restored for offline evaluation without modifying a bot.

```python
from backtest import evaluate
from research import demo_market, research
from signals import Rule

market = demo_market()
report = research(market)
rule = Rule.from_dict(report["leaderboard"][0]["rule"])
start, stop = report["windows"][-1]
targets = rule.targets(market, start, stop)
result = evaluate(market.prices[start:stop + 1], targets)
print(result)
```

## From simulated positions to team equity

By default each interval earns target exposure times the close-to-close return. The model charges `--cost-bps` (default 2.5) on changes in exposure, including the final exit. A long-to-short reversal pays for two sides. A partial resize on the same side does not complete a trade. A position must span at least one bar and be closed. The default assumes a final liquidation. Use `--leave-open` to mark the last position without counting an exit.

Optional `--lots 100000 2` models 100,000 starting equity and two units per lot. These example parameters are illustrative. On a changed target, the model rounds signed lots toward zero and charges costs on the traded value. Otherwise it holds the same lots. Account limits, order rejection, latency and additional fills are outside this model. Use observed equity and completed trades for a direct score when available.

## Qualifier scoring

The muniQuant 2026/27 Qualifier Guide, page 3, defines full-path Sharpe as mean hourly team equity return divided by sample standard deviation times `sqrt(252 * 12)`. Include all flat hours and trading costs. The displayed Sharpe is uncapped. Scoring clips it to ±10.

- Per challenge, use the lowest and highest capped Sharpe among ranked, active teams completing at least eight trades. If nobody qualifies, use all ranked active teams. Exclude members and insiders in both cases.
- Map the range linearly to 1–100 points and clip to those bounds. Equal benchmarks give 50 raw points. Multiply by `min(1, completed_trades / 8)` and round to cents. Zero completed trades always gives zero points.
- `run.py` leaves unknown points blank as `n/a`. Research needs a ranking scenario and defaults to the full possible range of −10 to +10. Supply `--benchmarks LOW HIGH` to either command. Only the organizer can determine official points from the live field.

```python
from backtest import evaluate_equity
from scoring import Benchmarks, TeamResult

field = Benchmarks.from_field([TeamResult(-2, 8), TeamResult(3, 10)])
assert field.points(1.5, 12) == 70.30
assert field.points(2.5, 4) == 45.05
account = evaluate_equity([100, 101, 101, 100, 102], completed_trades=2)
print(account.points(field))
```

Use `python scoring.py days/day-01/private/scores.csv` for the best 11 of 14 and the sum of those days' returns for tied totals. Use one row per played day, with header `day,points,return` and decimal returns, for example `1,70.30,0.015` for a 1.5% return. Missed days contribute zero.

The guide leaves some edge cases unspecified. This implementation rounds half-cent ties up, keeps the earlier day on equal points at the cutoff and reports undefined Sharpe for constant returns. A trading rule with undefined points in a selection session is excluded. No benchmark is inferred from missing Sharpe values.
