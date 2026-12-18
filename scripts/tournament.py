"""Luis only. Rank submitted branches or freeze the last comparison."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine import TEAM, day_folder
from engine.reporting import show_rows
from engine.tournament import compare, freeze

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--day", required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--fetch", action="store_true", help="Read team branches from origin instead of local Git")
    mode.add_argument("--freeze", action="store_true", help="Lock the displayed commits without rerunning")
    parser.add_argument("--users", nargs="+", choices=TEAM, help="Limit to specific teammates")
    args = parser.parse_args()
    if args.freeze and args.users:
        parser.error("Freeze uses the last comparison. Omit --users.")
    try:
        folder = day_folder(args.day)
        report = freeze(folder) if args.freeze else compare(folder, args.users or TEAM, fetch=args.fetch)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    show_rows(report["submissions"])
    print("Frozen" if args.freeze else "Qualifiers", " > ".join(report["ranking"]) or "none")
    if not args.freeze and any("error" in row for row in report["submissions"]):
        print("Review skipped branches before freezing.")


if __name__ == "__main__":
    main()
