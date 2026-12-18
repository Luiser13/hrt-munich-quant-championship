# Offline practice

Install Git and Python 3.11 or newer. Run commands at the repo root. On Windows, `py -3` also works if you have the Python launcher.

## Rehearse in one command

```sh
python scripts/rehearse.py
```

The rehearsal creates a temporary Git repository, generates 20 fictional weekdays and submits three example bots. Expect the first to fail validation and the second to pass. It checks the winner's file and discards the temporary repo. Your current branch, real days and account stay untouched.

Run `python -m unittest discover -v` for the full offline suite.

## Use Day 00

For your own practice ZIP or a folder with the three CSVs, run

```sh
python scripts/prepare_day.py --day 00 --source "practice.zip"
```

If the CSVs are already under `days/day-00/private/`, use that folder as `--source`. Identical outputs are reused. Different existing files are protected.

- **Source** — `prices_hourly.csv`, `prices_daily.csv` and `news.csv` together. Preparation checks consecutive weekdays, 12 bars starting 08:00–19:00, matching closes, required fields and duplicate events. An unexpected holiday gap stops preparation for review.
- **Research** — `days/day-00/data/` contains only the first 70% by whole days. A headline joins its first tradable bar. The 70% and 90% boundaries round down.
- **Testing** — The same three filenames appear in `private/backtest/` for the next 20% and `private/validation/` for the final 10%. These copies are for Luis. The simulator still reads the original files in `private/` to warm up the price history and verify the data fingerprint.
- **Charts** — Open `days/day-00/charts/research.html` locally. Zoom hourly and daily prices and compare news by category, publication time, strength and mixed sentiment. Recreate a missing chart with `python scripts/visualize.py --day 00`.
- **Team** — Share only `days/day-00/private/research.zip` with teammates. In PowerShell, compare `Get-FileHash .\research.zip` with the sender's SHA-256. Extract the archive into `days/day-00/`.

Follow [the checklist](SESSION.md) with `00` to practice the commands. A frozen day stays frozen. Use the temporary rehearsal for repeated drills.

## Before a session

Only the live operator needs `python -m pip install -r requirements.txt`. Copy the trusted organizer's `muniquant_client.py` into that day's `private/` folder separately. The preparer only reads CSVs.

`python scripts/deploy.py --day 01` is offline. Only the explicit `--live` flag enables the qualifier connection and orders. Launch from clean `main` with one dedicated bot key. Keep all other order writers off the team account. The adapter checks the active challenge history and the bot position before trading. It does not start a challenge.

Recovered ticks update prices only. Stale signals are skipped. There is no P&L stop. A technical fault or uncertain fill can stop the runner with a position still open. In that case check **My bots** before taking any action. Never launch a second copy blindly.
