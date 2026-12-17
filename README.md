# Munich Quant Championship 2026/27

Independent team workspace for the [muniQuant championship at TUM](https://muniquant.org/), sponsored by Hudson River Trading. Each day has its own Python bot. All bots share an offline simulator so we can compare strategies under the same assumptions.

## Architecture

```text
hrt-munich-quant-championship/
├── day-01/ … day-17/    One folder per bot, with days 15–17 held in reserve
│   ├── bot.py           Daily strategy
│   └── private/         Local data and experiments, ignored by Git
├── run.py               Aligns news with prices and replays the selected bot
├── backtest.py          Computes returns, trading costs, Sharpe and drawdown
├── test_run.py          Tests bot loading, replay and news timing
└── test_backtest.py     Tests signals, costs and performance metrics
```

At each hourly close, [run.py](run.py) passes the price history and newly tradable headlines to the bot’s `target(closes, news)` function. The bot chooses short (`-1`), flat (`0`) or long (`1`) for the next bar. [backtest.py](backtest.py) evaluates those positions after trading costs.
