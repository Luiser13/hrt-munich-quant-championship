"""Causal features and fixed holding rules for offline strategy research."""

import math
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Market:
    prices: list[float]
    bars: list[datetime]  # Start times. At close i the next scheduled bar is bars[i+1].
    events: dict[int, tuple[dict[str, str], ...]]  # Keyed by decision, not publication time.

    def __post_init__(self):
        if any(not math.isfinite(p) or p <= 0 for p in self.prices):
            raise ValueError("Prices must be finite and positive")
        if self.bars and len(self.bars) != len(self.prices):
            raise ValueError("Expected one timestamp per price")
        if any(a >= b for a, b in zip(self.bars, self.bars[1:])):
            raise ValueError("Price timestamps must be unique and oldest first")
        for i, rows in self.events.items():
            if not 0 <= i < len(self.prices) - 1:
                raise ValueError("News falls outside the decision range")
            for row in rows:
                if row.get("strength") and not 0 <= float(row["strength"]) <= 1:
                    raise ValueError("News strength must be between 0 and 1")


def sign(x: float) -> int:
    return (x > 0) - (x < 0)


@dataclass(frozen=True)
class Feature:
    kind: str
    lookback: int = 0
    regime: str = ""
    hour: int | None = None
    weekday: int | None = None
    category: str = ""
    window: str = ""
    sentiment: str = ""
    min_strength: float = 0

    def __post_init__(self):
        if self.kind == "trend" and (type(self.lookback) is not int or self.lookback < 1):
            raise ValueError("Trend lookback must be a positive integer")
        if self.kind not in ("trend", "news", "calendar") or self.regime not in ("", "high", "low"):
            raise ValueError("Unsupported feature or volatility regime")
        if self.kind == "calendar" and self.hour is None and self.weekday is None:
            raise ValueError("Calendar rule needs an hour or weekday")

    def impulse(self, market: Market, i: int) -> int:
        """Direction observable at close i. The next price is never inspected."""
        if self.kind == "trend":
            p = market.prices
            if i < self.lookback:
                return 0
            if self.regime:
                if i < 24:
                    return 0
                # Last six bars' mean squared move versus the previous eighteen.
                moves = [(p[j] / p[j - 1] - 1) ** 2 for j in range(i - 23, i + 1)]
                high = sum(moves[-6:]) * 3 > sum(moves[:-6])
                if high != (self.regime == "high"):
                    return 0
            return sign(p[i] - p[i - self.lookback])
        if self.kind == "calendar":
            bar = market.bars[i + 1]
            return int((self.hour is None or self.hour == bar.hour)
                       and (self.weekday is None or self.weekday == bar.weekday()))
        vote = 0
        for item in market.events.get(i, ()):
            if self.category and item.get("category") != self.category:
                continue
            if self.window and item.get("window") != self.window:
                continue
            sentiment = (item.get("sentiment") or "").lower()
            if self.sentiment and sentiment != self.sentiment:
                continue
            if self.min_strength and float(item.get("strength") or 0) < self.min_strength:
                continue
            vote += (sentiment == "positive") - (sentiment == "negative")
        return sign(vote)

    def label(self) -> str:
        if self.kind == "trend":
            return f"trend {self.lookback}h" + (f" {self.regime} vol" if self.regime else "")
        if self.kind == "calendar":
            if self.hour is not None:
                return f"hour {self.hour:02}:00"
            return ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")[self.weekday]
        tags = [self.category, self.window, self.sentiment]
        if self.min_strength:
            tags.append(f"strength>={self.min_strength:g}")
        return " ".join(["news"] + [tag for tag in tags if tag])


@dataclass(frozen=True)
class Rule:
    feature: Feature
    side: int = 1
    hold: int = 1
    delay: int = 0
    exposure: float = 1.0

    @classmethod
    def from_dict(cls, data: dict) -> "Rule":
        """Restore the parameters in a research report without executing generated code."""
        params = dict(data)
        return cls(Feature(**params.pop("feature")), **params)

    def __post_init__(self):
        if (self.side not in (-1, 1) or type(self.hold) is not int or self.hold < 1
                or type(self.delay) is not int or self.delay < 0):
            raise ValueError("Invalid direction, hold or delay")
        if not 0 < self.exposure <= 1:
            raise ValueError("Exposure must be in (0, 1]")

    def targets(self, market: Market, start: int, stop: int) -> list[float]:
        """Fresh account per session. Warm up price features with known prior closes."""
        if not 0 <= start < stop < len(market.prices):
            raise ValueError("Invalid decision interval")
        out = [0.0] * (stop - start)
        i = start + self.delay
        while i < stop:
            pulse = self.feature.impulse(market, i - self.delay)
            if not pulse:
                i += 1
                continue
            end = min(i + self.hold, stop)
            out[i - start:end - start] = [pulse * self.side * self.exposure] * (end - i)
            i = end
        return out

    def label(self) -> str:
        side = ("long" if self.side > 0 else "short") if self.feature.kind == "calendar" else (
            "follow" if self.side > 0 else "fade"
        )
        delay = f" lag={self.delay}" if self.delay else ""
        return f"{side} {self.feature.label()}{delay} hold={self.hold} size={self.exposure * 100:g}%"


def news_features(market: Market, discovery_stop: int) -> Iterator[Feature]:
    """Limit data-dependent choices to the discovery prefix."""
    categories = Counter()
    windows = Counter()
    sentiments = Counter()
    strength = False
    for i in range(discovery_stop):
        for row in market.events.get(i, ()):
            if row.get("category"):
                categories[row["category"]] += 1
            if row.get("window"):
                windows[row["window"]] += 1
            sentiments[(row.get("sentiment") or "").lower()] += 1
            strength |= bool(row.get("strength"))
    if not (sentiments["positive"] or sentiments["negative"]):
        return
    yield Feature("news")
    if strength:
        yield Feature("news", min_strength=0.7)
    for sentiment in ("positive", "negative"):
        if sentiments[sentiment]:
            yield Feature("news", sentiment=sentiment)
    for category, _ in categories.most_common(6):
        yield Feature("news", category=category)
        for window, _ in windows.most_common(3):
            yield Feature("news", category=category, window=window)
    for window, _ in windows.most_common(3):
        yield Feature("news", window=window)


def candidates(market: Market, discovery_stop: int, exposures: tuple[float, ...]) -> Iterator[Rule]:
    """Small, reproducible grid. Do not infer the calendar or vocabulary from later data."""
    features = [Feature("trend", n) for n in (1, 3, 6, 12, 24)]
    features.extend(Feature("trend", 3, regime=r) for r in ("high", "low"))
    if market.bars:
        known = market.bars[1:discovery_stop + 1]
        features.extend(Feature("calendar", hour=h) for h in sorted({b.hour for b in known}))
        features.extend(Feature("calendar", weekday=d) for d in sorted({b.weekday() for b in known}))
    features.extend(news_features(market, discovery_stop))
    for feature in features:
        delays = (0, 1, 3) if feature.kind == "news" else (0,)
        holds = (1, 3, 6) if feature.kind != "calendar" else (1,)
        for side in (1, -1):
            for delay in delays:
                for hold in holds:
                    for size in exposures:
                        yield Rule(feature, side, hold, delay, size)
