"""Prepare local organizer CSVs and a separate, research-only team archive."""

import csv
import hashlib
import io
import math
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from .visualize import SENTIMENTS, WINDOWS, render

HOURLY = "prices_hourly.csv"
DAILY = "prices_daily.csv"
NEWS = "news.csv"
FILES = (HOURLY, DAILY, NEWS)
HOURS = range(8, 20)
CHART = "charts/research.html"
PACKAGE = "private/research.zip"


@dataclass(frozen=True)
class Day:
    bars: list[dict]
    daily: list[dict]
    news: list[dict]
    fingerprint: str

    @property
    def research_end(self) -> int:
        return (len(self.daily) * 7 // 10) * len(HOURS)

    @property
    def development_end(self) -> int:
        return (len(self.daily) * 9 // 10) * len(HOURS)


def _read(source: Path) -> dict[str, bytes]:
    if source.is_dir():
        return {name: (source / name).read_bytes() for name in FILES}

    # Never extract paths or run anything bundled with the history.
    with ZipFile(source) as archive:
        members = {}
        for item in archive.infolist():
            name = Path(item.filename).name
            if name in FILES and not item.is_dir():
                if name in members:
                    raise ValueError(f"Duplicate {name} in ZIP")
                members[name] = item
        if set(members) != set(FILES):
            raise ValueError(f"ZIP must contain {', '.join(FILES)}")
        if len({Path(item.filename).parent for item in members.values()}) != 1:
            raise ValueError("CSVs must be together in one ZIP directory")
        return {name: archive.read(members[name]) for name in FILES}


def _rows(text: str, name: str, required: tuple[str, ...]) -> list[dict]:
    reader = csv.DictReader(io.StringIO(text, newline=""), strict=True)
    header = reader.fieldnames or []
    missing = set(required).difference(header)
    if missing:
        raise ValueError(f"{name} missing columns: {', '.join(sorted(missing))}")
    if len(set(header)) != len(header) or any(not key.strip() for key in header):
        raise ValueError(f"Empty or duplicate column in {name}")
    rows = []
    for row in reader:
        if None in row or any(not value or value.strip().lower() in ("", "null", "nan", "n/a")
                              for value in row.values()):
            raise ValueError(f"{name} has a null or malformed field on line {reader.line_num}")
        rows.append(row)
    return rows


def _time(value: str) -> datetime:
    stamp = datetime.fromisoformat(value)
    if len(value) < 16 or stamp.tzinfo is not None:
        raise ValueError("Expected a market-local timestamp with hours and minutes")
    return stamp


def _price(row: dict) -> None:
    for key in ("open", "high", "low", "close", "volume_lots", "avg_spread_usd"):
        if key in row:
            value = float(row[key])
            if not math.isfinite(value) or value < 0 or (value == 0 and key in ("open", "high", "low", "close")):
                raise ValueError(f"Invalid price field {key}")
    row["close"] = float(row["close"])
    if "low" in row and "high" in row:
        for price in (row["close"], float(row.get("open", row["close"]))):
            if not float(row["low"]) <= price <= float(row["high"]):
                raise ValueError("Opening or closing price outside low/high range")


def _prices(bars: list[dict], daily: list[dict]) -> None:
    if not daily or not bars:
        raise ValueError("Price series must be nonempty")
    if {r["timestamp"][:10] for r in bars} != {r["date"] for r in daily}:
        raise ValueError("Hourly and daily files must cover the same trading days")
    if len(bars) != len(daily) * len(HOURS):
        raise ValueError("Missing or duplicate hourly bars. Expected 12 bars per weekday")

    expected = date.fromisoformat(daily[0]["date"])
    for index, row in enumerate(daily):
        if expected.weekday() >= 5 or row["date"] != expected.isoformat():
            raise ValueError(f"Missing, duplicate or out-of-order trading day near {expected}")
        _price(row)
        for offset, hour in enumerate(HOURS):
            bar = bars[index * len(HOURS) + offset]
            start = datetime(expected.year, expected.month, expected.day, hour)
            end = start + timedelta(hours=1)
            if _time(bar["timestamp"]) != start or _time(bar["bar_end"]) != end:
                raise ValueError(f"Missing, duplicate or out-of-order hourly bar at {start}")
            bar["timestamp"] = start.isoformat(" ", "minutes")
            bar["bar_end"] = end.isoformat(" ", "minutes")
            _price(bar)
        if row["close"] != bar["close"]:
            raise ValueError(f"Daily and final hourly close disagree on {expected}")
        expected += timedelta(days=3 if expected.weekday() == 4 else 1)


def _events(news: list[dict], bars: list[dict]) -> None:
    starts = {bar["timestamp"] for bar in bars}
    seen = set()
    for line, event in enumerate(news, 2):
        stamp = _time(event["tradable_from_bar"])
        if stamp.hour not in HOURS or stamp.weekday() >= 5 or stamp.minute or stamp.second or stamp.microsecond:
            raise ValueError(f"Invalid tradable hour on news line {line}")
        when = stamp.isoformat(" ", "minutes")
        if bars[0]["timestamp"] <= when <= bars[-1]["timestamp"] and when not in starts:
            raise ValueError(f"Unmatched tradable bar on news line {line}")
        if _time(event["timestamp"]) > stamp:
            raise ValueError(f"Headline published after its tradable bar on news line {line}")
        if event["window"] not in WINDOWS or event["sentiment"] not in SENTIMENTS:
            raise ValueError(f"Invalid window or sentiment on news line {line}")
        event["tradable_from_bar"] = when
        event["strength"] = float(event["strength"])
        if not 0 <= event["strength"] <= 1:
            raise ValueError(f"Invalid strength on news line {line}")
        # Several distinct events can legitimately share one tradable bar.
        key = event["news_id"]
        if key in seen:
            raise ValueError(f"Duplicate headline on news line {line}")
        seen.add(key)
    news.sort(key=lambda event: event["tradable_from_bar"])


def _parse(files: dict[str, bytes]) -> Day:
    text = {name: files[name].decode("utf-8-sig").replace("\r\n", "\n") for name in FILES}
    bars = _rows(text[HOURLY], HOURLY, ("timestamp", "bar_end", "close"))
    daily = _rows(text[DAILY], DAILY, ("date", "close"))
    news = _rows(text[NEWS], NEWS, ("news_id", "timestamp", "category", "window", "sentiment",
                                    "strength", "headline", "tradable_from_bar"))
    _prices(bars, daily)
    _events(news, bars)
    digest = hashlib.sha256()
    for name in FILES:
        digest.update(hashlib.sha256(text[name].encode()).digest())
    return Day(bars, daily, news, digest.hexdigest())


def _full_history(files: dict[str, bytes]) -> Day:
    day = _parse(files)
    if not 0 < day.research_end < day.development_end < len(day.bars):
        raise ValueError("Need at least one full trading day in each 70/20/10 window")
    return day


def load_history(source: Path) -> Day:
    """Load a directory of organizer CSVs or their ZIP without writing anything."""
    return _full_history(_read(source))


def load_day(folder: Path) -> Day:
    return load_history(folder / "private")


def _csv(original: bytes, rows: list[dict]) -> bytes:
    header = next(csv.reader(io.StringIO(original.decode("utf-8-sig"))))
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=header, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue().encode()


def _save(folder: Path, outputs: dict[str, bytes]) -> None:
    pending = {}
    for name, content in outputs.items():
        path = folder / name
        if path.exists():
            if path.read_bytes() != content:
                raise FileExistsError(f"Refusing to overwrite {name}. Back up the existing files first")
        else:
            pending[path] = content
    for path, content in pending.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as file:
            file.write(content)


def prepare_day(source: Path, folder: Path) -> Day:
    files = _read(source)
    day = _full_history(files)

    def export(directory: str, start: int, stop: int, *, chart: bool = False) -> dict[str, bytes]:
        bars = day.bars[start:stop]
        daily = day.daily[start // len(HOURS):stop // len(HOURS)]
        starts = {bar["timestamp"] for bar in bars}
        news = [event for event in day.news if event["tradable_from_bar"] in starts]
        outputs = {
            f"{directory}/{HOURLY}": _csv(files[HOURLY], bars),
            f"{directory}/{DAILY}": _csv(files[DAILY], daily),
            f"{directory}/{NEWS}": _csv(files[NEWS], news),
        }
        if chart:
            outputs[CHART] = render(folder.name, bars, daily, news)
        return outputs

    # Package only these four files. The local directory may contain private notes.
    shared = export("data", 0, day.research_end, chart=True)
    package = io.BytesIO()
    with ZipFile(package, "w") as archive:
        for name, content in shared.items():
            archive.writestr(ZipInfo(name), content, compress_type=ZIP_DEFLATED)
    private = {f"private/{name}": content for name, content in files.items()}
    private.update(export("private/backtest", day.research_end, day.development_end))
    private.update(export("private/validation", day.development_end, len(day.bars)))
    _save(folder, {**private, **shared, PACKAGE: package.getvalue()})
    return day


def visualize(folder: Path) -> Path:
    """Read only the research CSVs, also available to teammates without private/."""
    data = _parse(_read(folder / "data"))
    _save(folder, {CHART: render(folder.name, data.bars, data.daily, data.news)})
    return folder / CHART
