"""Replay one day's bot against local history or a synthetic example."""

import argparse
import csv
import runpy
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from backtest import evaluate, example_prices, momentum, read_prices

ROOT = Path(__file__).resolve().parent
DAYS = range(1, 18)


def day_folder(day: int) -> Path:
    if day not in DAYS:
        raise ValueError("Day must be between 1 and 17")
    return ROOT / f"day-{day:02d}"


def load_bot(day: int, *, local: bool = False):
    path = day_folder(day) / ("private/strategy.py" if local else "bot.py")
    return runpy.run_path(str(path))["target"]


def align_news(prices_path: Path, news_path: Path, bar_column: str) -> dict:
    """Map new headlines to the decision immediately before their first tradable bar."""
    with prices_path.open(encoding="utf-8-sig", newline="") as file:
        prices = csv.DictReader(file)
        if bar_column not in (prices.fieldnames or []):
            raise ValueError(f"No {bar_column!r} price timestamp column. Set --bar-column")
        bars = [datetime.fromisoformat(row[bar_column] or "") for row in prices]
    if len({bar.tzinfo is None for bar in bars}) > 1:
        raise ValueError("Use consistent time zones for price bars")
    if any(a >= b for a, b in zip(bars, bars[1:])):
        raise ValueError("Price timestamps must be unique and oldest first")

    decision = {bar: i - 1 for i, bar in enumerate(bars) if i}
    events = defaultdict(list)
    with news_path.open(encoding="utf-8-sig", newline="") as file:
        news = csv.DictReader(file)
        if "tradable_from_bar" not in (news.fieldnames or []):
            raise ValueError("News CSV needs a tradable_from_bar column")
        for row in news:
            when = datetime.fromisoformat(row["tradable_from_bar"] or "")
            if bars and (when.tzinfo is None) != (bars[0].tzinfo is None):
                raise ValueError("Use matching time zones for news and prices")
            if when in decision:
                events[decision[when]].append(row)
            elif bars and bars[0] < when <= bars[-1]:
                raise ValueError(f"Unmatched tradable bar on news line {news.line_num}")
    return {i: tuple(rows) for i, rows in events.items()}


def replay(target, prices, events):
    closes = tuple(prices)
    return [target(closes[:i + 1], events.get(i, ())) for i in range(len(closes) - 1)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("day", type=int, help="Bot number, 1 to 17")
    parser.add_argument("--local", action="store_true", help="Run your own private/strategy.py")
    parser.add_argument("--history", action="store_true", help="Read private/prices_hourly.csv")
    parser.add_argument("--news", action="store_true", help="Include private/news.csv with --history")
    parser.add_argument("--column", default="close", help="Price column (default: close)")
    parser.add_argument("--bar-column", default="bar", help="Bar start timestamp for news alignment")
    parser.add_argument("--lookback", type=int, default=3, help="Baseline lookback in bars")
    parser.add_argument("--cost-bps", type=float, default=2.5, help="One-way cost in basis points")
    args = parser.parse_args()
    if args.news and not args.history:
        parser.error("--news requires --history")
    try:
        private = day_folder(args.day) / "private"
        private.mkdir(exist_ok=True)
        path = private / "prices_hourly.csv"
        prices = read_prices(path, args.column) if args.history else example_prices()
        events = align_news(path, private / "news.csv", args.bar_column) if args.news else {}
        trend = momentum(prices, args.lookback)
        strategies = {
            f"Day {args.day:02d}": replay(load_bot(args.day, local=args.local), prices, events),
            "Flat": [0] * len(trend),
            "Momentum": trend,
            "Reversal": [-target for target in trend],
        }
        results = {
            name: evaluate(prices, targets, args.cost_bps)
            for name, targets in strategies.items()
        }
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))

    source = "Local CSV" if args.history else "Synthetic demo"
    print(f"{source} | {len(trend)} intervals | headlines {sum(map(len, events.values()))}"
          f" | lookback {args.lookback} | {args.cost_bps:g} bps per side")
    print(f"{'Signal':<12}{'Return':>10}{'Sharpe':>10}{'Max DD':>10}{'Trades':>9}")
    for name, result in results.items():
        sharpe = "n/a" if result.sharpe is None else f"{result.sharpe:.2f}"
        print(f"{name:<12}{result.total_return:>10.2%}{sharpe:>10}"
              f"{result.max_drawdown:>10.2%}{result.trades:>9}")


if __name__ == "__main__":
    main()
