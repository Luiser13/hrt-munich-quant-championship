"""Shared tools for the six phases of a competition day."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEAM = ("luis", "javi", "tommaso")
CHALLENGES = 14


def day_folder(day: str, root: Path = ROOT) -> Path:
    number = str(day)
    if not (number.isascii() and number.isdecimal() and len(number) <= 2 and int(number) <= CHALLENGES):
        raise ValueError(f"Choose practice day 00 or a competition day from 01 to {CHALLENGES}.")
    return root / "days" / f"day-{int(number):02d}"
