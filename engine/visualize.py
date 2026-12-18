"""Offline price and headline charts for the research split."""

import json
from collections import defaultdict
from html import escape
from pathlib import Path

WINDOWS = ("pre_open", "intraday", "after_close")
SENTIMENTS = ("positive", "negative")


def chart_data(hourly: list[dict], daily: list[dict], news: list[dict]) -> dict:
    bars = {row["timestamp"]: set() for row in hourly}
    categories = defaultdict(lambda: [[0, 0] for _ in WINDOWS])
    bins = [[0, 0] for _ in range(10)]
    unmatched = 0
    for row in news:
        window = WINDOWS.index(row["window"])
        side = SENTIMENTS.index(row["sentiment"])
        categories[row["category"]][window][side] += 1
        bins[min(9, int(row["strength"] * 10))][side] += 1
        start = row["tradable_from_bar"]
        if start in bars:
            bars[start].add(side)
        else:
            unmatched += 1

    topics = [[name.replace("_", " ").capitalize(), *counts] for name, counts in categories.items()]
    topics.sort(key=lambda topic: sum(map(sum, topic[1:])), reverse=True)

    # Each row holds mixed bars and all news-bearing bars, split by opening hour.
    mix = [[0, 0], [0, 0]]
    for start, sides in bars.items():
        if sides:
            counts = mix[0 if start.endswith(" 08:00") else 1]
            counts[0] += int(len(sides) == 2)
            counts[1] += 1

    return {
        "hourly": [[row["bar_end"], row["close"]] for row in hourly],
        "daily": [[row["date"], row["close"]] for row in daily],
        "topics": topics, "bins": bins, "mix": mix, "unmatched": unmatched,
    }


def render(day: str, hourly: list[dict], daily: list[dict], news: list[dict]) -> bytes:
    template = Path(__file__).with_name("template.html").read_text(encoding="utf-8")
    data = chart_data(hourly, daily, news)
    payload = json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
    title = escape(day.replace("-", " ").title())
    return template.replace("__MQ_DAY__", title).replace("__MQ_JSON__", payload).encode()
