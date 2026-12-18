"""muniQuant 2026/27 qualifier rules, guide p. 3. No dependence on a trading model."""

import argparse
import csv
import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

from . import CHALLENGES

BARS_PER_YEAR = 252 * 12
FULL_TRADES = 8
COUNTED = 11


def full_path_sharpe(returns: Sequence[float]) -> float | None:
    """Annualized hourly sample Sharpe, including every flat hour. No scoring cap here."""
    n = len(returns)
    if n < 2 or min(returns) == max(returns):
        return None
    mean = math.fsum(returns) / n
    variance = math.fsum((r - mean) ** 2 for r in returns) / (n - 1)
    return mean / math.sqrt(variance) * math.sqrt(BARS_PER_YEAR) if variance else None


def capped_sharpe(sharpe: float) -> float:
    if not math.isfinite(sharpe):
        raise ValueError("Sharpe must be finite")
    return min(10.0, max(-10.0, sharpe))


def trade_factor(trades: int) -> float:
    if type(trades) is not int or trades < 0:
        raise ValueError("Completed trades must be a nonnegative integer")
    return min(1.0, trades / FULL_TRADES)


@dataclass(frozen=True)
class TeamResult:
    sharpe: float | None
    trades: int
    ranked: bool = True
    active: bool = True
    member: bool = False
    insider: bool = False


@dataclass(frozen=True)
class Benchmarks:
    low: float
    high: float

    def __post_init__(self):
        if self.low > self.high:
            raise ValueError("Lower benchmark exceeds upper benchmark")
        object.__setattr__(self, "low", capped_sharpe(self.low))
        object.__setattr__(self, "high", capped_sharpe(self.high))

    @classmethod
    def from_field(cls, teams: Iterable[TeamResult]) -> "Benchmarks":
        eligible = [t for t in teams if t.ranked and t.active and not t.member and not t.insider]
        for team in eligible:
            trade_factor(team.trades)
        pool = [t for t in eligible if t.trades >= FULL_TRADES] or eligible
        if not pool:
            raise ValueError("No eligible teams to establish benchmarks")
        if any(t.sharpe is None for t in pool):
            raise ValueError("Missing Sharpe for a benchmark team")
        values = [capped_sharpe(t.sharpe) for t in pool]
        return cls(min(values), max(values))

    def points(self, sharpe: float | None, trades: int) -> float | None:
        """Clip raw points first, then scale and round once. Half-cent ties round up."""
        factor = trade_factor(trades)
        if not trades:
            return 0.0
        if sharpe is None:
            return None  # The guide does not define a zero-variance score.
        sr = capped_sharpe(sharpe)
        if self.low == self.high:
            raw = Fraction(50)
        else:
            lo, hi, value = (Fraction(str(x)) for x in (self.low, self.high, sr))
            raw = min(100, max(1, 1 + 99 * (value - lo) / (hi - lo)))
        cents = int(raw * Fraction(factor) * 100 + Fraction(1, 2))
        return cents / 100


@dataclass(frozen=True)
class Total:
    points: float
    summed_return: float
    counted_days: tuple[int, ...]


def qualifier_total(results: Mapping[int, tuple[float, float]]) -> Total:
    """Map day to (rounded points, decimal return). Missing days score zero."""
    rows = []
    for day, (points, ret) in results.items():
        if type(day) is not int or not 1 <= day <= CHALLENGES:
            raise ValueError(f"Scored days must be 1 through {CHALLENGES}")
        if not 0 <= points <= 100 or round(points, 2) != points or not math.isfinite(ret):
            raise ValueError("Use 0 to 100 points with at most two decimals and a finite return")
        rows.append((day, points, ret))
    # The guide does not specify which day to keep on a tie at the cutoff.
    rows.sort(key=lambda row: (-row[1], row[0]))
    best = rows[:COUNTED]
    return Total(round(math.fsum(row[1] for row in best), 2),
                 math.fsum(row[2] for row in best), tuple(row[0] for row in best))


def main():
    parser = argparse.ArgumentParser(description="Sum the best 11 challenge scores.")
    parser.add_argument("file", type=Path, help="Local CSV with day,points,return (decimal return)")
    args = parser.parse_args()
    try:
        results = {}
        with args.file.open(encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            if not {"day", "points", "return"}.issubset(reader.fieldnames or []):
                raise ValueError("CSV needs day,points,return")
            for row in reader:
                day = int(row["day"])
                if day in results:
                    raise ValueError(f"Duplicate challenge day {day}")
                results[day] = (float(row["points"]), float(row["return"]))
        total = qualifier_total(results)
    except (OSError, ValueError, TypeError, csv.Error) as error:
        parser.error(str(error))
    print(f"{total.points:.2f} / 1100 points | summed return {total.summed_return:.2%}"
          f" | counted days {', '.join(map(str, total.counted_days)) or 'none'}")


if __name__ == "__main__":
    main()
