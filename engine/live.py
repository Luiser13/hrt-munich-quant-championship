"""Translate qualifier events to the same decisions used in replay."""

from collections import deque
from datetime import datetime
from math import isfinite
from pathlib import Path
from tempfile import TemporaryDirectory

from engine.data import load_history
from engine.strategy import HISTORY, State, Target, decide, headline


class SessionError(RuntimeError):
    """Only operator-safe messages. Never include a key, response or market data."""


def check_bot(client, expected: int) -> None:
    bot = client.account().get("bot")
    if not isinstance(bot, dict) or bot.get("active", True) is not True:
        raise SessionError("Use a dedicated active key from My bots.")
    if type(bot.get("position")) is not int or bot["position"] != expected:
        raise SessionError("Unexpected bot position. Check My bots.")


def check_challenge(client, private: Path, fingerprint: str) -> None:
    # The SDK defaults to the team's current challenge. Round IDs alone
    # cannot link the session to our tested history.
    with TemporaryDirectory(dir=private) as copy:
        client.download_history(copy)
        if load_history(Path(copy)).fingerprint != fingerprint:
            raise SessionError("The active challenge differs from the tested history.")


def _adjust(client, tick_step: int, round_id, position: int, desired: int) -> int:
    check_bot(client, position)
    # Stream messages may have queued during a slow request.
    market = client.market()
    if round_id is not None and market.get("round", round_id) != round_id:
        raise SessionError("Unexpected round change.")
    if market.get("state") == "finished":
        return position
    step = market.get("step")
    if market.get("state") != "running" or type(step) is not int or step < tick_step:
        raise SessionError("Invalid market state before submission.")
    if step > tick_step:
        print("Skipped a stale signal. Waiting for the next tick.", flush=True)
        return position

    # A reversal takes two lots at most. target_position() would retry
    # a refused reversal in smaller clips, changing the intended trade.
    side = "buy" if desired > position else "sell"
    size = abs(desired - position)
    result = client.order(side, size)
    if type(result.get("filled")) is not int or result["filled"] != size or result.get("resting") != 0:
        raise SessionError("Unconfirmed fill. Check My bots.")
    print(f"Filled {side} of {size} {'lot' if size == 1 else 'lots'}.", flush=True)
    return desired


def _headlines(message: dict, at: str):
    for row in message.get("news", []):
        event = headline(row)
        if event["tradable_from_bar"] == at:
            yield event


def trade_stream(client, target: Target, bars) -> None:
    closes = deque((bar["close"] for bar in bars[-HISTORY:]), maxlen=HISTORY)
    position = 0
    last_step = None
    last_bar = bars[-1]["timestamp"]
    snapshot = None
    round_id = None
    for msg in client.stream(until_done=True, give_up_after=10):
        kind = msg.get("type")
        if kind == "finished" or msg.get("state") == "finished":
            return
        if msg.get("round") is not None:
            if round_id is not None and msg["round"] != round_id:
                raise SessionError("Unexpected round change.")
            round_id = msg["round"]
        if kind == "snapshot":
            if snapshot is not None or msg.get("state") != "ready":
                raise SessionError("Expected one pre-open snapshot.")
            snapshot = msg
            print("Connected. Waiting for the first live tick.", flush=True)
            continue
        if kind != "tick":
            continue
        if snapshot is None or not client.feed_account:
            raise SessionError("Missing authenticated pre-open feed.")

        step = msg.get("step")
        if type(step) is not int:
            raise SessionError("Missing tick number.")
        if last_step is not None and step <= last_step:
            continue
        if last_step is not None and step != last_step + 1:
            raise SessionError("Missing ticks after reconnect.")
        first = last_step is None
        last_step = step
        close = msg.get("mid")
        if type(close) not in (int, float) or not isfinite(close) or close <= 0:
            raise SessionError("Invalid close.")
        closes.append(float(close))
        if msg.get("recovered"):
            # A missed first tick also expires the pre-open headlines.
            continue

        clock = msg.get("qualifier") or {}
        bar = clock.get("bar")
        next_bar = clock.get("next_bar")
        if msg.get("state", "running") != "running" or not bar:
            raise SessionError("Invalid market clock.")
        bar = datetime.fromisoformat(bar).isoformat(" ", "minutes")
        if bar <= last_bar:
            raise SessionError("Invalid market clock.")
        last_bar = bar
        if not next_bar:  # No next open on the final tick.
            continue
        next_bar = datetime.fromisoformat(next_bar).isoformat(" ", "minutes")
        if next_bar <= bar:
            raise SessionError("Invalid next bar.")

        news = list(_headlines(snapshot, bar)) if first else []
        news.extend(_headlines(msg, next_bar))
        state = State(bar, next_bar, tuple(closes), tuple(news), position)
        desired = decide(target, state)
        if desired != position:
            position = _adjust(client, step, round_id, position, desired)
    raise SessionError("Feed ended without a finish event.")
