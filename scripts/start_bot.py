"""Create a personal local branch and its single editable file."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine import TEAM, day_folder
from engine.submissions import start_bot

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--day", required=True)
    parser.add_argument("--user", required=True, choices=TEAM)
    args = parser.parse_args()
    try:
        folder = day_folder(args.day)
        bot = start_bot(folder, args.user)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    inside_day = Path.cwd().samefile(folder)
    target = bot.name if inside_day else bot.relative_to(folder.parents[1]).as_posix()
    prefix = "../../" if inside_day else ""
    print(f"Branch {folder.name}/{args.user}. Edit only {target}.")
    print(f"Check with python {prefix}scripts/check_bot.py --day {args.day}")


if __name__ == "__main__":
    main()
