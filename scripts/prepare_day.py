"""Validate local CSVs and create a research-only ZIP for teammates."""

import argparse
import csv
import hashlib
import sys
from pathlib import Path
from zipfile import BadZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import day_folder
from engine.data import CHART, PACKAGE, prepare_day


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--day", required=True)
    parser.add_argument("--source", type=Path, required=True, help="Local ZIP or CSV directory")
    args = parser.parse_args()
    try:
        folder = day_folder(args.day)
        day = prepare_day(args.source, folder)
        with (folder / PACKAGE).open("rb") as file:
            checksum = hashlib.file_digest(file, "sha256").hexdigest()
    except (OSError, ValueError, csv.Error, BadZipFile, RuntimeError) as error:
        parser.error(str(error))
    print(f"Research {day.research_end} bars | backtest {day.development_end - day.research_end}"
          f" | validation {len(day.bars) - day.development_end}")
    prefix = "" if Path.cwd().samefile(folder) else f"days/{folder.name}/"
    print(f"Start here: {prefix}README.md")
    print(f"Charts and CSVs: {prefix}{CHART}")
    print(f"Team only: {prefix}{PACKAGE}")
    print(f"SHA-256: {checksum}")


if __name__ == "__main__":
    main()
