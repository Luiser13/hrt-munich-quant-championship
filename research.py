"""Offline search with sequential validation and a final, untouched evaluation window."""

import argparse
import csv
import json
import random
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from statistics import mean

from backtest import Execution, Result, evaluate, evaluate_equity, momentum, simulate
from run import add_market_options, day_folder, execution_options, load_history
from scoring import Benchmarks, FULL_TRADES
from signals import Market, Rule, candidates


def demo_market() -> Market:
    """Fictional 100-day series with a deliberately planted hour-of-day effect."""
    rng = random.Random(37)
    day = datetime(2001, 1, 1, 8)
    bars = []
    while len(bars) < 1200:
        if day.weekday() < 5:
            bars.extend(day + timedelta(hours=h) for h in range(12))
        day += timedelta(days=1)
    prices = [2000.0]
    events = {}
    for i, bar in enumerate(bars[1:]):
        if i % 11 == 0:
            events[i] = ({"category": "EXAMPLE", "window": "intraday",
                          "sentiment": rng.choice(("positive", "negative")),
                          "strength": str(rng.random())},)
        move = rng.gauss(0, 0.002) + (0.004 if bar.hour == 11 else 0)
        prices.append(prices[-1] * (1 + move))
    return Market(prices, bars, events)


def session_windows(intervals: int, folds: int, session_bars: int | None):
    """One discovery session, then successive validation sessions and one holdout."""
    if folds < 1:
        raise ValueError("Need at least one walk-forward fold")
    count = folds + 2
    width = intervals // count if session_bars is None else session_bars
    if width < FULL_TRADES or count * width > intervals:
        raise ValueError(f"Need {count} sessions of at least {FULL_TRADES} bars each. "
                         "Check --session-bars, --folds and the history length")
    first = intervals - count * width
    return [(i, i + width) for i in range(first, intervals, width)]


@dataclass(frozen=True)
class Trial:
    rule: Rule
    results: tuple[Result, ...]
    points: tuple[float, ...]

    def rank(self):
        # Estimate points per session. A points tie favors the better worst session,
        # then the higher mean return. No hindsight from the next session.
        return mean(self.points), min(self.points), mean(r.total_return for r in self.results)

    def summary(self):
        return {
            "rule": asdict(self.rule),
            "label": self.rule.label(),
            "mean_points": mean(self.points),
            "worst_points": min(self.points),
            "mean_return": mean(r.total_return for r in self.results),
            "worst_drawdown": max(r.max_drawdown for r in self.results),
            "min_trades": min(r.trades for r in self.results),
            "positive_sessions": sum(r.total_return > 0 for r in self.results),
            "full_trade_sessions": sum(r.trades >= FULL_TRADES for r in self.results),
            "session_points": self.points,
            "sessions": [asdict(r) for r in self.results],
        }


def metrics(result: Result, field: Benchmarks) -> dict:
    return {**asdict(result), "scored_sharpe": result.scored_sharpe,
            "trade_factor": result.factor, "estimated_points": result.points(field)}


def block_interval(equity: list[float]) -> dict | None:
    """Descriptive 95% resampling interval for the holdout's mean net hourly return.

    Draw circular 12-bar blocks to retain short-range dependence. Do not report
    bounds for fewer than ten blocks. No new rule is selected with these results.
    """
    block = 12
    n = len(equity) - 1
    if n < 10 * block:
        return None
    bps = [(b / a - 1) * 10_000 for a, b in zip(equity, equity[1:])]
    circular = bps + bps[:block]
    sums = [sum(circular[i:i + block]) for i in range(n)]
    rng = random.Random(42)
    whole, extra = divmod(n, block)
    means = []
    for _ in range(1000):
        total = sum(rng.choice(sums) for _ in range(whole))
        if extra:
            i = rng.randrange(n)
            total += sum(circular[i:i + extra])
        means.append(total / n)
    means.sort()
    return {"mean_bps": mean(bps), "low_bps": means[25], "high_bps": means[974]}


def research(market: Market, *, field: Benchmarks = Benchmarks(-10, 10), folds: int = 3,
             session_bars: int | None = None, cost_bps: float = 2.5,
             execution: Execution = Execution(), exposures: tuple[float, ...] = (1.0,),
             top: int = 5) -> dict:
    """Select by mean scenario points. Evaluate only the frozen winner and controls at the end."""
    if top < 1 or not exposures:
        raise ValueError("Choose a positive --top and at least one exposure")
    windows = session_windows(len(market.prices) - 1, folds, session_bars)
    pool = [Trial(rule, (), ()) for rule in candidates(market, windows[0][1], exposures)]
    tested = len(pool)
    forward = []
    for index, (start, stop) in enumerate(windows[:-1]):
        prices = market.prices[start:stop + 1]
        updated = []
        # pool[0] was selected before any outcomes from this session were observed.
        for j, trial in enumerate(pool):
            targets = trial.rule.targets(market, start, stop)
            result = evaluate(prices, targets, cost_bps, execution=execution)
            if index and j == 0:
                forward.append({"start": start, "stop": stop, "label": trial.rule.label(),
                                **metrics(result, field)})
            points = result.points(field)
            if points is not None:
                updated.append(Trial(trial.rule, trial.results + (result,),
                                     trial.points + (points,)))
        if not updated:
            raise ValueError("No rules produced defined scores in every selection session")
        pool = sorted(updated, key=Trial.rank, reverse=True)

    winner = pool[0]
    start, stop = windows[-1]
    prices = market.prices[start:stop + 1]
    chosen = winner.rule.targets(market, start, stop)
    trend = momentum(market.prices[:stop + 1], 3)[start:stop]
    path, completed = simulate(prices, chosen, cost_bps, execution=execution)
    interval = block_interval(path)
    holdout = {"selected": metrics(evaluate_equity(path, completed), field)}
    controls = {
        "flat": [0] * len(chosen),
        "momentum_3": trend,
        "reversal_3": [-x for x in trend],
    }
    for name, targets in controls.items():
        holdout[name] = metrics(evaluate(prices, targets, cost_bps, execution=execution), field)
    holdout["selected_double_cost"] = metrics(
        evaluate(prices, chosen, 2 * cost_bps, execution=execution), field
    )
    warnings = []
    if interval is None:
        warnings.append("Fewer than 120 final bars. Too little data for the block interval.")
    elif interval["low_bps"] <= 0:
        warnings.append("The lower bound for mean hourly return is zero or negative.")
    if market.events and not any(t.rule.feature.kind == "news" for t in pool):
        warnings.append("No news rules survived. Check discovery coverage and sentiment labels.")
    if not any(r.trades for r in winner.results):
        warnings.append("No trading signal in the leading rule's selection sessions.")
    if any(row["trades"] < FULL_TRADES for row in forward):
        warnings.append("At least one walk-forward pick missed eight completed trades.")
    if sum(row["total_return"] > 0 for row in forward) <= folds / 2:
        warnings.append("Walk-forward picks were profitable in at most half the sessions.")
    if holdout["selected"]["trades"] < FULL_TRADES:
        warnings.append("The final test missed eight completed trades.")
    if holdout["selected"]["total_return"] <= 0 or holdout["selected_double_cost"]["total_return"] <= 0:
        warnings.append("The final test lost money or broke even at base or doubled costs.")
    return {
        "benchmarks": asdict(field), "cost_bps": cost_bps, "execution": asdict(execution),
        "exposures": exposures,
        "headlines": sum(map(len, market.events.values())), "holdout_interval": interval,
        "session_bars": stop - start, "windows": windows, "tested": tested,
        "excluded_undefined": tested - len(pool),
        "leaderboard": [trial.summary() for trial in pool[:top]],
        "walk_forward": forward, "holdout": holdout, "warnings": warnings,
    }


def print_report(report: dict):
    field = report["benchmarks"]
    sessions = len(report["windows"]) - 1
    print(f"{report['tested']} rules | {sessions} selection sessions + 1 final test"
          f" | {report['session_bars']} bars each | {report['headlines']} aligned headlines")
    model = report["execution"]
    mode = "fractional exposure" if model["lot_size"] is None else (
        f"initial equity {model['initial_equity']:g}, {model['lot_size']:g} units per lot"
    )
    close = "final liquidation" if model["liquidate"] else "no final liquidation"
    print(f"{mode} | {close} | {report['cost_bps']:g} bps per side")
    print(f"Estimated points only | assumed field [{field['low']:g}, {field['high']:g}]"
          f" | undefined rules excluded {report['excluded_undefined']}")
    print("\nSelection (discovery + validation sessions)")
    print("Mean pts  Worst pts   Mean ret   Worst DD  Min trades  Positive  Rule")
    for row in report["leaderboard"]:
        positive = f"{row['positive_sessions']}/{sessions}"
        print(f"{row['mean_points']:8.2f}{row['worst_points']:11.2f}{row['mean_return']:11.2%}"
              f"{row['worst_drawdown']:11.2%}{row['min_trades']:12}{positive:>10}  {row['label']}")

    def show(label, row):
        sr = "n/a" if row["sharpe"] is None else f"{row['sharpe']:.2f}"
        points = row["estimated_points"]
        pts = "n/a" if points is None else f"{points:.2f}"
        print(f"{pts:>8}{row['total_return']:11.2%}{sr:>9}{row['max_drawdown']:10.2%}"
              f"{row['trades']:8}  {label}")

    print("\nWalk-forward validation (each pick used earlier sessions only)")
    print(" Est pts     Return   Sharpe    Max DD  Trades  Pick")
    for index, row in enumerate(report["walk_forward"], 1):
        show(f"{index}. {row['label']}", row)
    print(f"\nFinal test | frozen rule: {report['leaderboard'][0]['label']}")
    print(" Est pts     Return   Sharpe    Max DD  Trades  Signal")
    for name, row in report["holdout"].items():
        show(name, row)
    if interval := report["holdout_interval"]:
        print(f"Final net mean {interval['mean_bps']:.3f} bps/hour | 95% block interval"
              f" [{interval['low_bps']:.3f}, {interval['high_bps']:.3f}]")
    for warning in report["warnings"]:
        print(f"Warning: {warning}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_market_options(parser)
    parser.add_argument("--folds", type=int, default=3, help="Walk-forward validation sessions")
    parser.add_argument("--session-bars", type=int, help="Hourly intervals per simulated session")
    parser.add_argument("--exposures", type=float, nargs="+", default=[1.0],
                        help="Positive fractions up to 1, e.g. 0.5 1")
    parser.add_argument("--top", type=int, default=5, help="Number of leading rules to display")
    parser.add_argument("--json", action="store_true", help="Emit the report as JSON to stdout")
    args = parser.parse_args()
    if args.news and not args.history:
        parser.error("--news requires --history")
    try:
        day_folder(args.day)
        market = load_history(args) if args.history else demo_market()
        field = Benchmarks(*(args.benchmarks or (-10, 10)))
        report = research(market, field=field, folds=args.folds, session_bars=args.session_bars,
                          cost_bps=args.cost_bps, execution=execution_options(args),
                          exposures=tuple(dict.fromkeys(args.exposures)), top=args.top)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))
    report["source"] = "Local CSV" if args.history else "Synthetic demo with planted hour effect"
    if args.news and not report["headlines"]:
        report["warnings"].append("No headlines aligned to tradable bars. Check timestamps.")
    report["day"] = args.day
    if args.json:
        print(json.dumps(report, indent=2, allow_nan=False))
    else:
        print(f"Day {args.day:02d} | {report['source']}")
        print_report(report)


if __name__ == "__main__":
    main()
