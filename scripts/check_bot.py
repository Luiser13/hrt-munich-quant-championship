"""Check a bot on fabricated inputs. Never reads history."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine import ROOT, TEAM, day_folder
from engine.submissions import git, read_submission
from engine.worker import run_bot

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--day", help="Local bot to check")
    parser.add_argument("--branch", help="PR branch to check against --base")
    parser.add_argument("--base", help="Base commit ID of a PR")
    args = parser.parse_args()
    try:
        if args.branch and args.base:
            if not args.branch.startswith("day-") and not git(
                ROOT, "diff", "--diff-filter=AM", "--name-only", args.base, "HEAD",
                "--", "days/day-*/bot.py",
            ):
                print("Shared change. No daily bot submission.")
                return
            day, _, user = args.branch.partition("/")
            folder = day_folder(day.removeprefix("day-"))
            if user not in TEAM or day != folder.name:
                raise ValueError("Use day-XX/luis, day-XX/javi or day-XX/tommaso.")
            source = read_submission(folder, args.base, "HEAD")
        elif args.day and not (args.branch or args.base):
            source = (day_folder(args.day) / "bot.py").read_bytes()
        else:
            parser.error("Choose --day or both --base and --branch.")
        run_bot(source)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print("Bot interface passed three synthetic examples. No backtest run.")


if __name__ == "__main__":
    main()
