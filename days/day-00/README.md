# Day 00

**Start here.** Javi and Tommy, verify Luis’s `research.zip` and extract it directly into `days/day-00/`. You should see `data/` and `charts/` next to this README.

**Open `charts/research.html`** for hourly prices, daily prices and news. The chart links to all three CSVs.

```text
day-00/
├── README.md                You are here
├── charts/research.html     Interactive charts
├── data/                    First 70% for everyone
│   ├── prices_hourly.csv
│   ├── prices_daily.csv
│   └── news.csv
├── bot.py                   Your strategy, created on your branch
└── recap.md                 Team notes after close
```

## Build your bot

From a clean `main`, open a terminal **inside this folder**. Run only your row.

| Who | Start |
|---|---|
| Javi | `python ../../scripts/start_bot.py --day 00 --user javi` |
| Tommy | `python ../../scripts/start_bot.py --day 00 --user tommaso` |
| Luis | `python ../../scripts/start_bot.py --day 00 --user luis` |

Edit only `bot.py`. Run `python ../../scripts/check_bot.py --day 00`. Push your branch and open a PR to `main`. Luis runs the backtests.

## Luis only

Run `python ../../scripts/prepare_day.py --day 00 --source "path/to/history.zip"` from this folder. Share only `private/research.zip` and its checksum with the team.

```text
private/
├── *.csv           Original history
├── research.zip    Team data and charts
├── backtest/       Next 20% of prices and news
├── validation/     Final 10% of prices and news
└── selection/      Rankings and validation results
```

Keep all data and charts out of public Git.
