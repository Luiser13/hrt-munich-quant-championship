"""Build offline charts from the team's research CSVs in data/."""

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import day_folder
from engine.data import visualize


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--day", required=True)
    args = parser.parse_args()
    try:
        folder = day_folder(args.day)
        chart = visualize(folder)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))
    print(f"Team only: days/{folder.name}/{chart.relative_to(folder).as_posix()}")


if __name__ == "__main__":
    main()
