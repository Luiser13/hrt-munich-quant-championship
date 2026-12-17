"""Offline comparison of simple hourly signals. Uses only the standard library."""

import csv
import math
import random
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from statistics import mean, stdev

BARS_PER_YEAR = 252 * 12


@dataclass(frozen=True)
class Result:
    total_return: float
    sharpe: float | None
    max_drawdown: float
    trades: int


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


def evaluate(prices: Sequence[float], targets: Sequence[int], cost_bps: float = 2.5) -> Result:
    """Hold targets[i] from close i to close i+1, then exit at the final close."""
    if len(prices) < 2 or len(targets) != len(prices) - 1:
        raise ValueError("Provide one target per interval between consecutive prices")
    if any(not math.isfinite(price) or price <= 0 for price in prices):
        raise ValueError("Prices must be finite and positive")
    if not math.isfinite(cost_bps) or cost_bps < 0:
        raise ValueError("Cost must be finite and nonnegative")

    returns = []
    previous = trades = 0
    equity = peak = 1.0
    max_drawdown = 0.0
    for i, target in enumerate(targets):
        if target not in (-1, 0, 1):
            raise ValueError("Use -1, 0 or 1 for short, flat or long")
        if target and target != previous:
            trades += 1  # Each entry spans a bar and is closed by the end.
        turnover = abs(target - previous)
        if i == len(targets) - 1:
            turnover += abs(target)
        net = target * (prices[i + 1] / prices[i] - 1) - turnover * cost_bps / 10_000
        if not math.isfinite(net) or net <= -1:
            raise ValueError("Invalid return or exhausted equity")
        returns.append(net)
        equity *= 1 + net
        peak = max(peak, equity)
        max_drawdown = max(max_drawdown, 1 - equity / peak)
        previous = target

    volatility = stdev(returns) if len(returns) > 1 else 0
    sharpe = mean(returns) / volatility * math.sqrt(BARS_PER_YEAR) if volatility else None
    return Result(equity - 1, sharpe, max_drawdown, trades)
