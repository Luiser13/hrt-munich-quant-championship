"""Luis's local comparison, freeze and one-time validation ledger."""

from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
import time

from engine import TEAM
from engine.data import load_day
from engine.submissions import branch_commit, digest, git, read_submission
from engine.worker import run_bot

# Team choices. Set these before comparison and keep them fixed for the session.
MIN_TRADES = 8
RULES = {"min_trades": MIN_TRADES, "positive_pnl": True, "positive_sharpe": True,
         "rank": ["-sharpe", "max_drawdown", "-total_return", "user"]}


def qualifies(result):
    return (result["trades"] >= MIN_TRADES and result["pnl"] > 0
            and result["sharpe"] is not None and result["sharpe"] > 0)


def _rank(row):
    return -row["sharpe"], row["max_drawdown"], -row["total_return"], row["user"]


def _context(folder, data):
    engine = Path(__file__).parent
    revision = {path.name: digest(path.read_bytes()) for path in sorted(engine.glob("*.py"))}
    return {"day": folder.name, "data": data.fingerprint, "engine": revision, "rules": RULES}


def _ledger(folder):
    return folder / "private" / "selection"


def _read(path):
    if not path.is_file():
        raise ValueError(f"Missing {path.name}. Complete the previous step first.")
    return json.loads(path.read_text(encoding="utf-8"))


def _write(path, report):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as file:
        json.dump(report, file, indent=2, allow_nan=False)
        file.write("\n")
    Path(file.name).replace(path)


def _same_context(folder, data, report):
    if _context(folder, data) != report["context"]:
        raise ValueError("Day, data, engine or criteria changed. Do not mix runs.")


def _timestamp():
    return datetime.now(timezone.utc).isoformat()


def _open_round(folder):
    ledger = _ledger(folder)
    if any((ledger / name).exists() for name in ("frozen.json", "started", "validation.json")):
        raise ValueError("This day is frozen. No further backtests or edits.")
    return ledger


def backtest(folder: Path, bot: Path):
    _open_round(folder)
    return run_bot(bot.read_bytes(), load_day(folder))


def compare(folder: Path, users=TEAM, *, fetch=False):
    """Read each ref once. A missing branch or broken bot need not block the rest."""
    ledger = _open_round(folder)
    data = load_day(folder)
    root = folder.parents[1]
    base = git(root, "rev-parse", "--verify", "refs/heads/main^{commit}")
    context = _context(folder, data)
    if (ledger / "comparison.json").exists():
        previous = _read(ledger / "comparison.json")
        _same_context(folder, data, previous)
        if previous["base"] != base:
            raise ValueError("The agreed main commit changed during the session.")
    rows = []
    for user in dict.fromkeys(users):
        row = {"user": user, "qualified": False}
        try:
            row["commit"] = branch_commit(folder, user, fetch)
            source = read_submission(folder, base, row["commit"])
            row["digest"] = digest(source)
            # Match the PR check before ranking. Replay gets a fresh interpreter.
            run_bot(source)
            row.update(run_bot(source, data))
            row["qualified"] = qualifies(row)
        except (ValueError, OSError) as exc:
            row["error"] = str(exc)
        rows.append(row)
    ranked = sorted((r for r in rows if r["qualified"]), key=_rank)
    report = {"context": context, "base": base, "at": _timestamp(), "submissions": rows,
              "ranking": [row["user"] for row in ranked]}
    _write(ledger / "comparison.json", report)
    return report


def freeze(folder: Path):
    """Seal the last comparison exactly as displayed, even if branches advanced."""
    ledger = _open_round(folder)
    report = _read(ledger / "comparison.json")
    _same_context(folder, load_day(folder), report)
    report["frozen_at"] = _timestamp()
    with (ledger / "frozen.json").open("x", encoding="utf-8") as file:
        json.dump(report, file, indent=2, allow_nan=False)
    return report


def _frozen(folder):
    path = _ledger(folder) / "frozen.json"
    frozen = _read(path)
    data = load_day(folder)
    _same_context(folder, data, frozen)
    return frozen, data, digest(path.read_bytes())


def _decision(ledger, frozen_digest):
    report = _read(ledger / "validation.json")
    if report["freeze"] != frozen_digest:
        raise ValueError("The frozen report changed after validation.")
    return report


def validate(folder: Path, *, seconds_left=None):
    """Stop at the first qualifying frozen commit. Repeats only read the decision."""
    deadline = None if seconds_left is None else time.monotonic() + seconds_left - 300
    ledger = _ledger(folder)
    frozen, data, fingerprint = _frozen(folder)
    if (ledger / "validation.json").exists():
        return _decision(ledger, fingerprint)
    # Claim the holdout before evaluating any bot. An interrupted attempt fails closed.
    try:
        (ledger / "started").touch(exist_ok=False)
    except FileExistsError as exc:
        raise ValueError("Validation already started. If it was interrupted, stay flat.") from exc

    rows = {r["user"]: r for r in frozen["submissions"]}
    report = {"freeze": fingerprint, "attempts": [], "winner": None, "reason": "No passing bot."}
    for user in frozen["ranking"]:
        if deadline is not None and time.monotonic() >= deadline:
            report["reason"] = "Time expired."
            break
        row = rows[user]
        attempt = {"user": user, "commit": row["commit"], "digest": row["digest"]}
        source = read_submission(folder, frozen["base"], row["commit"])
        if digest(source) != row["digest"]:
            raise ValueError("Frozen source changed. Stay flat.")
        try:
            timeout = 15 if deadline is None else max(0.01, min(15, deadline - time.monotonic()))
            attempt.update(run_bot(source, data, final=True, timeout=timeout))
            attempt["passed"] = qualifies(attempt)
        except ValueError as exc:
            attempt.update(error=str(exc), passed=False)
        report["attempts"].append(attempt)
        if deadline is not None and time.monotonic() >= deadline:
            report["reason"] = "Time expired."
            break
        if attempt["passed"]:
            report.update(winner=user, reason="First passing frozen bot.")
            break
    report["at"] = _timestamp()
    _write(ledger / "validation.json", report)
    return report


def verify_winner(folder: Path) -> Path:
    """Squashing a PR can change its commit ID. Verify the actual merged file."""
    frozen, _, fingerprint = _frozen(folder)
    report = _decision(_ledger(folder), fingerprint)
    winner = report["winner"]
    if winner is None:
        raise ValueError("Stay flat. No winner was approved by validation.")
    attempts = report["attempts"]
    if (not attempts or [r["user"] for r in attempts] != frozen["ranking"][:len(attempts)]
            or any(r["passed"] for r in attempts[:-1]) or not attempts[-1]["passed"]
            or attempts[-1]["user"] != winner or not qualifies(attempts[-1])):
        raise ValueError("Invalid validation record.")
    entry = next(r for r in frozen["submissions"] if r["user"] == winner)
    bot = folder / "bot.py"
    if (entry["commit"] != attempts[-1]["commit"] or entry["digest"] != attempts[-1]["digest"]
            or bot.is_symlink() or not bot.is_file() or digest(bot.read_bytes()) != entry["digest"]):
        raise ValueError("bot.py does not match the winning submission.")
    return bot
