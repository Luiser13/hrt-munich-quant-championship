"""The interface shared by offline replay and the live runner."""

import inspect
import runpy
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

HISTORY = 240
NEWS_FIELDS = ("timestamp", "weekday", "window", "category", "sentiment", "strength",
               "headline", "tradable_from_bar")


def headline(row: dict) -> dict:
    """Expose the same fields in both feeds. The CSV's news_id is not a live input."""
    event = {key: row[key] for key in NEWS_FIELDS if key in row}
    event["tradable_from_bar"] = datetime.fromisoformat(row["tradable_from_bar"]).isoformat(" ", "minutes")
    if "strength" in event:
        event["strength"] = float(row["strength"])
    return event


@dataclass(frozen=True)
class State:
    """Bar starts are YYYY-MM-DD HH:MM. The last close belongs to bar."""

    bar: str
    next_bar: str
    closes: tuple[float, ...]
    news: tuple[dict, ...]
    position: int


Target = Callable[[State], int]


def load_target(path: Path) -> Target:
    """Load a reviewed bot from source, even after rapid same-size edits."""
    target = runpy.run_path(str(path)).get("target")
    if not callable(target):
        raise ValueError(f"{path.name} must define target(state)")
    try:
        inspect.signature(target).bind(object())
    except (TypeError, ValueError) as error:
        raise ValueError(f"{path.name} must accept target(state)") from error
    return target


def decide(target: Target, state: State) -> int:
    """A decision is an absolute position in whole lots."""
    lots = target(state)
    if type(lots) is not int or lots not in (-1, 0, 1):
        raise ValueError("target(state) must return the integer -1, 0 or 1")
    return lots
