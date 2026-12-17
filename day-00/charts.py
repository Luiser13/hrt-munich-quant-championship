"""Build an offline chart page from the three local practice CSV files."""

import csv
import json
import math
from collections import defaultdict
from datetime import datetime, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WINDOWS = ("pre_open", "intraday", "after_close")
SENTIMENTS = ("positive", "negative")


def rows(path: Path, fields: tuple[str, ...]):
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        missing = set(fields).difference(reader.fieldnames or [])
        if missing:
            raise ValueError(f"{path.name} missing columns: {', '.join(sorted(missing))}")
        for row in reader:
            if any(not row[key] for key in fields):
                raise ValueError(f"{path.name} has an empty field on line {reader.line_num}")
            yield row


def close(row: dict) -> float:
    value = float(row["close"])
    if not math.isfinite(value) or value <= 0:
        raise ValueError("Closing prices must be finite and positive")
    return value


def load_data(folder: Path) -> dict:
    """Keep all news in the totals, but count mixed sentiment only on observed bars."""
    hourly = []
    bars = {}
    for row in rows(folder / "prices_hourly.csv", ("timestamp", "bar_end", "close")):
        start = datetime.fromisoformat(row["timestamp"])
        if start in bars:
            raise ValueError("Duplicate hourly timestamp")
        bars[start] = set()
        hourly.append([row["bar_end"], close(row)])

    daily = [[r["date"], close(r)] for r in rows(folder / "prices_daily.csv", ("date", "close"))]
    for series in (hourly, daily):
        if not series or any(a[0] >= b[0] for a, b in zip(series, series[1:])):
            raise ValueError("Price series must be nonempty, unique and chronological")
    if {t[:10] for t, _ in hourly} != {date for date, _ in daily}:
        raise ValueError("Hourly and daily files must cover the same trading days")

    categories = defaultdict(lambda: [[0, 0] for _ in WINDOWS])
    bins = [[0, 0] for _ in range(10)]
    unmatched = 0
    fields = ("category", "window", "sentiment", "strength", "tradable_from_bar")
    for row in rows(folder / "news.csv", fields):
        window = WINDOWS.index(row["window"])
        side = SENTIMENTS.index(row["sentiment"])
        strength = float(row["strength"])
        if not 0 <= strength <= 1:
            raise ValueError("News strength must be between 0 and 1")
        categories[row["category"]][window][side] += 1
        bins[min(9, int(strength * 10))][side] += 1
        start = datetime.fromisoformat(row["tradable_from_bar"])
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
            counts = mix[0 if start.time() == time(8) else 1]
            counts[0] += int(len(sides) == 2)
            counts[1] += 1

    return {"hourly": hourly, "daily": daily, "topics": topics, "bins": bins,
            "mix": mix, "unmatched": unmatched}


def main():
    folder = ROOT / "private"
    template = (ROOT / "template.html").read_text(encoding="utf-8")
    payload = json.dumps(load_data(folder), separators=(",", ":")).replace("<", "\\u003c")
    output = folder / "charts.html"
    output.write_text(template.replace("__MQ_JSON__", payload), encoding="utf-8")
    print(output)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, csv.Error) as error:
        raise SystemExit(f"Cannot build charts: {error}") from error
