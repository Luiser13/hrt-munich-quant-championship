"""Offline comparison of simple hourly signals. Uses only the standard library."""

import csv
import math
import random
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from scoring import Benchmarks, capped_sharpe, full_path_sharpe, trade_factor


@dataclass(frozen=True)
class Result:
    total_return: float
    sharpe: float | None
    max_drawdown: float
    trades: int

    @property
    def scored_sharpe(self) -> float | None:
        return capped_sharpe(self.sharpe) if self.sharpe is not None else None

    @property
    def factor(self) -> float:
        return trade_factor(self.trades)

    def points(self, benchmarks: Benchmarks) -> float | None:
        return benchmarks.points(self.sharpe, self.trades)


@dataclass(frozen=True)
class Execution:
    """Optional whole-lot approximation. Otherwise use the original exposure model."""

    initial_equity: float = 1.0
    lot_size: float | None = None
    liquidate: bool = True

    def __post_init__(self):
        if not math.isfinite(self.initial_equity) or self.initial_equity <= 0:
            raise ValueError("Initial equity must be positive and finite")
        if self.lot_size is not None and (not math.isfinite(self.lot_size) or self.lot_size <= 0):
            raise ValueError("Units per lot must be positive and finite")


def example_prices() -> list[float]:
    """Make a repeatable, fictional price series for a smoke test."""
    rng = random.Random(42)
    prices = [2000.0]
    for _ in range(120):
        prices.append(prices[-1] * (1 + rng.gauss(0, 0.003)))
    return prices


def read_prices(path: Path, column: str) -> list[float]:
    """Read one close per row, in chronological order as provided."""
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if column not in (reader.fieldnames or []):
            raise ValueError(f"CSV has no {column!r} column")
        try:
            return [float(row[column]) for row in reader]
        except (ValueError, TypeError) as error:
            raise ValueError(f"Invalid price on CSV line {reader.line_num}") from error


def momentum(prices: Sequence[float], lookback: int) -> list[int]:
    """At each close, use only that close and the one lookback bars earlier."""
    if lookback < 1 or lookback >= len(prices) - 1:
        raise ValueError("Need a positive lookback and at least one later return")
    targets = [0] * lookback
    for i in range(lookback, len(prices) - 1):
        change = prices[i] - prices[i - lookback]
        targets.append((change > 0) - (change < 0))
    return targets


def evaluate_equity(equity: Sequence[float], completed_trades: int) -> Result:
    """Score observed account equity including initial equity and every hourly mark."""
    trade_factor(completed_trades)
    if len(equity) < 2 or any(not math.isfinite(e) or e <= 0 for e in equity):
        raise ValueError("Need positive finite initial and hourly equity")
    returns = []
    peak = equity[0]
    max_drawdown = 0.0
    for i in range(1, len(equity)):
        returns.append(equity[i] / equity[i - 1] - 1)
        peak = max(peak, equity[i])
        max_drawdown = max(max_drawdown, 1 - equity[i] / peak)
    return Result(equity[-1] / equity[0] - 1, full_path_sharpe(returns),
                  max_drawdown, completed_trades)


def evaluate(prices: Sequence[float], targets: Sequence[float], cost_bps: float = 2.5,
             *, execution: Execution = Execution()) -> Result:
    """Hold targets[i] from close i to i+1. Count exits after at least one bar."""
    equity, trades = simulate(prices, targets, cost_bps, execution=execution)
    return evaluate_equity(equity, trades)


def simulate(prices: Sequence[float], targets: Sequence[float], cost_bps: float = 2.5,
             *, execution: Execution = Execution()) -> tuple[list[float], int]:
    """Return all equity marks, starting balance included, and completed round trips."""
    if len(prices) < 2 or len(targets) != len(prices) - 1:
        raise ValueError("Provide one target per interval between consecutive prices")
    if any(not math.isfinite(price) or price <= 0 for price in prices):
        raise ValueError("Prices must be finite and positive")
    if not math.isfinite(cost_bps) or cost_bps < 0:
        raise ValueError("Cost must be finite and nonnegative")

    equity = [execution.initial_equity]
    previous = last_target = 0.0
    trades = 0
    for i, target in enumerate(targets):
        if not -1 <= target <= 1:
            raise ValueError("Target exposure must be between -1 and 1")
        price = prices[i]
        if execution.lot_size is None:
            position = target
            unit_value = exit_value = equity[-1]
            gross = position * equity[-1] * (prices[i + 1] / price - 1)
        else:
            # Like the template, send a new exposure only when the target changes.
            unit_value = price * execution.lot_size
            position = previous if target == last_target else math.trunc(
                target * equity[-1] / unit_value
            )
            exit_value = prices[i + 1] * execution.lot_size
            gross = position * (exit_value - unit_value)
        if previous and (not position or (position > 0) != (previous > 0)):
            trades += 1
        turnover = abs(position - previous) * unit_value
        if execution.liquidate and i == len(targets) - 1 and position:
            turnover += abs(position) * exit_value
            trades += 1
        balance = equity[-1] + gross - turnover * cost_bps / 10_000
        if not math.isfinite(balance) or balance <= 0:
            raise ValueError("Invalid return or exhausted equity")
        equity.append(balance)
        previous, last_target = position, target
    return equity, trades
