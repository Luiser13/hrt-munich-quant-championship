"""Replay a single strategy on a chronological slice of prepared hourly bars."""

import math
from collections import defaultdict, deque
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise

from .scoring import Benchmarks, capped_sharpe, full_path_sharpe, trade_factor
from .strategy import HISTORY, State, Target, decide, headline

INITIAL_EQUITY = 1_000_000.0
TONNES_PER_LOT = 25
COST_RATE = 2.5 / 10_000


@dataclass(frozen=True)
class Result:
    total_return: float
    sharpe: float | None
    max_drawdown: float
    trades: int
    pnl: float

    @property
    def scored_sharpe(self) -> float | None:
        return capped_sharpe(self.sharpe) if self.sharpe is not None else None

    def points(self, benchmarks: Benchmarks) -> float | None:
        return benchmarks.points(self.sharpe, self.trades)


def evaluate_equity(equity: Sequence[float], completed_trades: int) -> Result:
    """Include initial equity and every hourly mark, including hours spent flat."""
    trade_factor(completed_trades)
    if len(equity) < 2 or any(not math.isfinite(e) or e <= 0 for e in equity):
        raise ValueError("Need positive finite initial and hourly equity")
    returns = []
    peak = equity[0]
    max_drawdown = 0.0
    for previous, current in pairwise(equity):
        returns.append(current / previous - 1)
        peak = max(peak, current)
        max_drawdown = max(max_drawdown, 1 - current / peak)
    pnl = equity[-1] - equity[0]
    return Result(pnl / equity[0], full_path_sharpe(returns), max_drawdown, completed_trades, pnl)


def _close(bar: dict) -> float:
    price = float(bar["close"])
    if not math.isfinite(price) or price <= 0:
        raise ValueError("Close must be positive and finite")
    return price


def replay(target: Target, bars: Sequence[dict], news: Sequence[dict],
           start: int, stop: int) -> Result:
    """Start flat on [start, stop). Earlier closes only warm the price history."""
    if not 0 <= start < stop <= len(bars):
        raise ValueError("Need a nonempty window within the prepared bars")
    first, last = bars[start]["timestamp"], bars[stop - 1]["timestamp"]
    headlines = defaultdict(list)
    for row in news:
        when = row["tradable_from_bar"]
        if first <= when <= last:
            headlines[when].append(headline(row))

    # No orders at the snapshot. Its headlines wait for the first fresh tick.
    pending = headlines.pop(first, [])
    history = bars[max(0, start + 1 - HISTORY):start + 1]
    closes = deque(map(_close, history), maxlen=HISTORY)
    equity = [INITIAL_EQUITY, INITIAL_EQUITY]
    position = trades = 0
    for i in range(start, stop - 1):
        bar, next_bar = bars[i]["timestamp"], bars[i + 1]["timestamp"]
        pending.extend(headlines.pop(next_bar, ()))
        state = State(bar, next_bar, tuple(closes), tuple(pending), position)
        lots = decide(target, state)
        pending.clear()

        price = closes[-1]
        if lots != position:
            entry_price = price * (1 + lots * COST_RATE)
            if lots and entry_price * TONNES_PER_LOT > equity[-1]:
                raise ValueError(f"Insufficient equity for one lot at {bar}")
            if position:
                trades += 1
        # A reversal pays for two sides. The new lots earn only the next move.
        cost = abs(lots - position) * TONNES_PER_LOT * price * COST_RATE
        position = lots
        closes.append(_close(bars[i + 1]))
        gross = position * TONNES_PER_LOT * (closes[-1] - price)
        if i + 1 == stop - 1 and position:
            cost += abs(position) * TONNES_PER_LOT * closes[-1] * COST_RATE
            trades += 1
        balance = equity[-1] + gross - cost
        if not math.isfinite(balance) or balance <= 0:
            raise ValueError(f"Invalid or exhausted equity at {next_bar}")
        equity.append(balance)
    return evaluate_equity(equity, trades)
