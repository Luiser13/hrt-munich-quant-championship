# Munich Quant Championship 2026/27

Independent team workspace for the [muniQuant championship at TUM](https://muniquant.org/), sponsored by Hudson River Trading. Each day has its own Python bot. All bots share an offline simulator so we can compare strategies under the same assumptions.

## Architecture

```text
hrt-munich-quant-championship/
├── day-01/ … day-17/    One folder per bot, with days 15–17 held in reserve
│   ├── bot.py           Daily strategy
│   └── private/         Local data and experiments, ignored by Git
├── run.py               Aligns news with prices and replays the selected bot
├── research.py          Tests rule candidates in chronological sessions
├── signals.py           Defines price, calendar and news rules
├── backtest.py          Simulates positions and measures account performance
├── scoring.py           Scores a challenge and totals the best 11 days
└── test_*.py            Synthetic tests for replay, research and scoring
```

At each hourly close, [run.py](run.py) passes the price history and newly tradable headlines to the bot’s `target(closes, news)` function. The bot chooses exposure from `-1` (fully short) through `0` (flat) to `1` (fully long) for the next bar. [backtest.py](backtest.py) evaluates those positions after trading costs.

Run `python research.py 1` for a synthetic demonstration. See the [offline research and scoring guide](RESEARCH.md) for private CSV inputs, validation, execution assumptions and scoring examples.
