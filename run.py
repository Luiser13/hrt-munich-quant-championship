"""Replay one day's bot against local history or a synthetic example."""

import argparse
import csv
import runpy
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from backtest import Execution, evaluate, example_prices, momentum, read_prices
from scoring import Benchmarks
from signals import Market

ROOT = Path(__file__).resolve().parent
DAYS = range(1, 18)


def day_folder(day: int) -> Path:
    if day not in DAYS:
        raise ValueError("Day must be between 1 and 17")
    return ROOT / "days" / f"day-{day:02d}"


def load_bot(day: int, *, local: bool = False):
    path = day_folder(day) / ("private/strategy.py" if local else "bot.py")
    return runpy.run_path(str(path))["target"]


def read_bars(prices_path: Path, bar_column: str) -> list[datetime]:
    with prices_path.open(encoding="utf-8-sig", newline="") as file:
        prices = csv.DictReader(file)
        if bar_column not in (prices.fieldnames or []):
            raise ValueError(f"No {bar_column!r} price timestamp column. Set --bar-column")
        bars = [datetime.fromisoformat(row[bar_column] or "") for row in prices]
    if len({bar.tzinfo is None for bar in bars}) > 1:
        raise ValueError("Use consistent time zones for price bars")
    if any(a >= b for a, b in zip(bars, bars[1:])):
        raise ValueError("Price timestamps must be unique and oldest first")
    return bars


def align_news(prices_path: Path, news_path: Path, bar_column: str) -> dict:
    """Map new headlines to the decision immediately before their first tradable bar."""
    return news_by_decision(read_bars(prices_path, bar_column), news_path)


def news_by_decision(bars: list[datetime], news_path: Path) -> dict:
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


def add_market_options(parser):
    parser.add_argument("day", type=int, help="Bot number, 1 to 17")
    parser.add_argument("--history", action="store_true", help="Read private/prices_hourly.csv")
    parser.add_argument("--news", action="store_true", help="Include private/news.csv with --history")
    parser.add_argument("--column", default="close", help="Price column (default: close)")
    parser.add_argument("--bar-column", default="bar", help="Bar start timestamp for news alignment")
    parser.add_argument("--cost-bps", type=float, default=2.5, help="One-way cost in basis points")
    parser.add_argument("--benchmarks", nargs=2, type=float, metavar=("LOW", "HIGH"),
                        help="Scenario bounds for the field's scoring Sharpe")
    parser.add_argument("--lots", nargs=2, type=float, metavar=("EQUITY", "UNITS"),
                        help="Model whole lots using initial equity and units per lot")
    parser.add_argument("--leave-open", action="store_true",
                        help="Mark any terminal position to market without closing it")


def execution_options(args) -> Execution:
    return Execution(*(args.lots or ()), liquidate=not args.leave_open)


def load_history(args, *, calendar: bool = True) -> Market:
    private = day_folder(args.day) / "private"
    path = private / "prices_hourly.csv"
    prices = read_prices(path, args.column)
    bars = read_bars(path, args.bar_column) if calendar or args.news else []
    events = news_by_decision(bars, private / "news.csv") if args.news else {}
    return Market(prices, bars, events)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_market_options(parser)
    parser.add_argument("--local", action="store_true", help="Run your own private/strategy.py")
    parser.add_argument("--lookback", type=int, default=3, help="Baseline lookback in bars")
    args = parser.parse_args()
    if args.news and not args.history:
        parser.error("--news requires --history")
    try:
        private = day_folder(args.day) / "private"
        private.mkdir(exist_ok=True)
        market = load_history(args, calendar=False) if args.history else Market(example_prices(), [], {})
        prices, events = market.prices, market.events
        execution = execution_options(args)
        field = Benchmarks(*args.benchmarks) if args.benchmarks else None
        trend = momentum(prices, args.lookback)
        strategies = {
            f"Day {args.day:02d}": replay(load_bot(args.day, local=args.local), prices, events),
            "Flat": [0] * len(trend),
            "Momentum": trend,
            "Reversal": [-target for target in trend],
        }
        results = {
            name: evaluate(prices, targets, args.cost_bps, execution=execution)
            for name, targets in strategies.items()
        }
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))

    source = "Local CSV" if args.history else "Synthetic demo"
    print(f"{source} | {len(trend)} intervals | headlines {sum(map(len, events.values()))}"
          f" | lookback {args.lookback} | {args.cost_bps:g} bps per side")
    if execution.lot_size is not None:
        print(f"Whole lots | equity {execution.initial_equity:g} | units per lot {execution.lot_size:g}")
    if not execution.liquidate:
        print("Open terminal positions are marked to market and excluded from completed trades.")
    if field:
        print(f"Estimated points | assumed benchmark Sharpe [{field.low:g}, {field.high:g}]")
    else:
        print("Field unknown. Supply --benchmarks LOW HIGH to estimate points.")
    print(f"{'Signal':<12}{'Return':>10}{'Sharpe':>10}{'Capped':>9}{'Max DD':>10}"
          f"{'Factor':>9}{'Est pts':>10}{'Trades':>9}")
    for name, result in results.items():
        sharpe = "n/a" if result.sharpe is None else f"{result.sharpe:.2f}"
        capped = "n/a" if result.scored_sharpe is None else f"{result.scored_sharpe:.2f}"
        points = result.points(field) if field else (0 if not result.trades else None)
        estimate = "n/a" if points is None else f"{points:.2f}"
        print(f"{name:<12}{result.total_return:>10.2%}{sharpe:>10}{capped:>9}"
              f"{result.max_drawdown:>10.2%}{result.factor:>9.1%}{estimate:>10}{result.trades:>9}")


if __name__ == "__main__":
    main()
