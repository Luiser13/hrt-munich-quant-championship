"""Luis only. Validate the frozen ranking once, stopping at the first pass."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine import day_folder
from engine.reporting import show_rows
from engine.tournament import validate

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--day", required=True)
    parser.add_argument("--seconds-left", type=int, required=True, help="Site countdown in seconds, e.g. 1200 at 20:00")
    args = parser.parse_args()
    if not 0 <= args.seconds_left <= 1200:
        parser.error("Validation runs after the 20:00 coding freeze. Enter 0 to 1200 seconds.")
    try:
        folder = day_folder(args.day)
        decision = validate(folder, seconds_left=args.seconds_left)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    show_rows(decision["attempts"])
    if decision["winner"] is None:
        print("Stay flat.", decision["reason"])
    else:
        winner = decision["attempts"][-1]
        print(f"Winner {folder.name}/{winner['user']} at {winner['commit']}. Check review and CI before merge.")


if __name__ == "__main__":
    main()
