"""Start the day's public recap on its own local branch."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine import day_folder
from engine.submissions import create_from_template

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--day", required=True)
    args = parser.parse_args()
    try:
        folder = day_folder(args.day)
        path = create_from_template(folder, f"recap/{folder.name}", "recap.md")
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(f"Edit {path.relative_to(folder.parents[1])}. Keep private results out of the PR.")


if __name__ == "__main__":
    main()
