"""Luis only. Run one local bot on the middle 20%."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine import day_folder
from engine.tournament import backtest
from engine.reporting import metrics

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--day", required=True)
    args = parser.parse_args()
    try:
        folder = day_folder(args.day)
        print(metrics(backtest(folder, folder / "bot.py")))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
