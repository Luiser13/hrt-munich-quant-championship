"""Run one reviewed submission in a fresh interpreter, with a wall-clock limit."""

import contextlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import traceback

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.strategy import State, decide, load_target
from engine.submissions import inspect_bot


def run_bot(source: bytes, dataset=None, *, final=False, timeout=15) -> dict:
    inspect_bot(source)
    payload = {}
    if dataset is not None:
        start, stop = ((dataset.development_end, len(dataset.bars)) if final else
                       (dataset.research_end, dataset.development_end))
        last = dataset.bars[stop - 1]["timestamp"]
        payload = {
            "bars": dataset.bars[:stop],
            "news": [n for n in dataset.news if n["tradable_from_bar"] <= last],
            "start": start, "stop": stop,
        }
    with tempfile.TemporaryDirectory(prefix="bot-") as directory:
        Path(directory, "bot.py").write_bytes(source)
        env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR", "TEMP", "TMP") if k in os.environ}
        try:
            proc = subprocess.run(
                [sys.executable, "-I", "-B", "-X", "utf8", str(Path(__file__).resolve())],
                cwd=directory, env=env, input=json.dumps(payload, allow_nan=False).encode(),
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=timeout,
            )
        except subprocess.TimeoutExpired as exc:
            raise ValueError(f"Bot timed out after {timeout} seconds.") from exc
    if proc.returncode:
        raise ValueError("Bot process stopped unexpectedly.")
    result = json.loads(proc.stdout)
    if "error" in result:
        raise ValueError(result["error"])
    return result


def _check(target):
    # An interface check only. No competition history or ranking is involved.
    headline = dict(category="demo", window="intraday", sentiment="positive",
                    strength=0.6, headline="Example", weekday="Mon",
                    timestamp="2026-01-05 09:11", tradable_from_bar="2026-01-05 10:00")
    for position, closes, news in (
        (0, (100.0,), ()), (1, (100.0, 98.0), (headline,)),
        (-1, (100.0, 101.0) * 120, (headline, dict(headline, headline="Second", sentiment="negative"))),
    ):
        decide(target, State("2026-01-05 09:00", "2026-01-05 10:00", closes, news, position))


def _execute(payload):
    from engine.backtest import replay

    target = load_target(Path("bot.py"))
    if not payload:
        _check(target)
        return {}
    result = replay(target, **payload)
    return {k: getattr(result, k) for k in ("total_return", "pnl", "sharpe", "max_drawdown", "trades")}


if __name__ == "__main__":
    try:
        with open(os.devnull, "w") as log, contextlib.redirect_stdout(log):
            answer = json.dumps(_execute(json.load(sys.stdin)), allow_nan=False)
    except Exception as exc:
        # Never echo bot output, secrets or individual holdout rows.
        line = next((frame.lineno for frame in reversed(traceback.extract_tb(exc.__traceback__))
                     if Path(frame.filename).name == "bot.py"), None)
        location = f" on bot.py line {line}" if line else ""
        hint = "Check target(state) and its integer result (-1, 0, 1)."
        answer = json.dumps({"error": f"{type(exc).__name__}{location}. {hint}"})
    print(answer)
