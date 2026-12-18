"""Synthetic weekday sessions with simultaneous and cross-split headlines."""

import csv
import unittest
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from engine.data import CHART, DAILY, FILES, HOURLY, NEWS, PACKAGE
from engine.data import load_day, load_history, prepare_day, visualize


def write_history(folder: Path, count: int = 10):
    folder.mkdir(parents=True, exist_ok=True)
    hourly = ["timestamp,bar_end,close"]
    daily = ["date,close"]
    for i in range(count):
        day = date(2001, 1, 1) + timedelta(days=i + 2 * (i // 5))
        for h in range(8, 20):
            close = 100 + 12 * i + h - 8
            hourly.append(f"{day} {h:02d}:00,{day} {h+1:02d}:00,{close}")
        daily.append(f"{day},{close}")
    (folder / HOURLY).write_text("\n".join(hourly) + "\n", encoding="utf-8")
    (folder / DAILY).write_text("\n".join(daily) + "\n", encoding="utf-8")
    (folder / NEWS).write_text(
        "news_id,timestamp,window,category,sentiment,strength,headline,tradable_from_bar\n"
        "A,2001-01-01 07:25,pre_open,TEST,positive,0,One,2001-01-01 08:00\n"
        "B,2001-01-01 07:25,pre_open,TEST,negative,0.1,Two,2001-01-01 08:00\n"
        "C,2001-01-01 08:35,intraday,TEST,positive,0.65,Three,2001-01-01 09:00\n"
        "D,2001-01-09 21:00,after_close,HOLDOUT,negative,1,Four,2001-01-10 08:00\n",
        encoding="utf-8",
    )


class PrepareTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.source = Path(temp.name) / "download"
        self.folder = Path(temp.name) / "day-01"
        write_history(self.source)

    def replace(self, name, old, new):
        path = self.source / name
        text = path.read_text(encoding="utf-8")
        self.assertIn(old, text)
        path.write_text(text.replace(old, new, 1), encoding="utf-8")

    def test_only_research_rows_and_charts_are_shared(self):
        (self.folder / "data").mkdir(parents=True)
        (self.folder / "data/notes.txt").write_text("private", encoding="utf-8")
        day = prepare_day(self.source, self.folder)
        self.assertEqual((day.research_end, day.development_end, len(day.bars)), (84, 108, 120))
        self.assertEqual(day.bars[84]["timestamp"], "2001-01-10 08:00")
        self.assertEqual(day.bars[108]["timestamp"], "2001-01-12 08:00")
        self.assertEqual(day.news[1]["strength"], 0.1)
        self.assertEqual(load_day(self.folder), day)
        for name in FILES:
            original = (self.source / name).read_bytes()
            self.assertEqual((self.folder / "private" / name).read_bytes(), original)
        with ZipFile(self.folder / PACKAGE) as archive:
            self.assertEqual(set(archive.namelist()), {CHART, *(f"data/{name}" for name in FILES)})
            for name in archive.namelist():
                content = archive.read(name)
                self.assertEqual(content, (self.folder / name).read_bytes())
                self.assertNotIn(b"2001-01-10", content)
                self.assertNotIn(b"holdout", content.lower())
            for name, count in zip(FILES, (84, 7, 3)):
                self.assertEqual(len(archive.read(f"data/{name}").splitlines()), count + 1)

    def test_exports_follow_whole_days_and_first_tradable_bar(self):
        with (self.source / NEWS).open("a", encoding="utf-8") as file:
            file.write(
                "E,2001-01-11 21:00,after_close,FINAL,negative,1,Five,2001-01-12 08:00\n"
                "F,2001-01-12 07:25,pre_open,FINAL,positive,1,Six,2001-01-12 08:00\n"
                "G,2000-12-29 07:25,pre_open,OUT,positive,1,Before,2000-12-29 08:00\n"
                "H,2001-01-12 21:00,after_close,OUT,positive,1,After,2001-01-15 08:00\n"
            )
        day = prepare_day(self.source, self.folder)

        def column(directory, name, key):
            with (self.folder / directory / name).open(encoding="utf-8", newline="") as file:
                return [row[key] for row in csv.DictReader(file)]

        for directory, start, stop, ids in [
            ("data", 0, 7, ["A", "B", "C"]),
            ("private/backtest", 7, 9, ["D"]),
            ("private/validation", 9, 10, ["E", "F"]),
        ]:
            with self.subTest(directory=directory):
                self.assertEqual(column(directory, DAILY, "date"),
                                 [row["date"] for row in day.daily[start:stop]])
                self.assertEqual(column(directory, HOURLY, "timestamp"),
                                 [row["timestamp"] for row in day.bars[start * 12:stop * 12]])
                self.assertEqual(column(directory, NEWS, "news_id"), ids)
        self.assertEqual(column("private", NEWS, "news_id"), list("ABCDEFGH"))

    def test_conflicting_private_export_blocks_all_writes(self):
        path = self.folder / "private/validation" / NEWS
        path.parent.mkdir(parents=True)
        path.write_bytes(b"existing")
        with self.assertRaises(FileExistsError):
            prepare_day(self.source, self.folder)
        self.assertEqual(path.read_bytes(), b"existing")
        self.assertFalse((self.folder / "private/backtest").exists())
        self.assertFalse((self.folder / "private" / DAILY).exists())
        self.assertFalse((self.folder / PACKAGE).exists())

    def test_zip_nested_members_and_repeatable_digest(self):
        source = self.source / "history.zip"
        with ZipFile(source, "w") as archive:
            for name in FILES:
                archive.write(self.source / name, f"history/{name}")
            archive.writestr("../extra.txt", "unused")
        day = prepare_day(source, self.folder)
        self.assertFalse((self.folder.parent / "extra.txt").exists())
        package = (self.folder / PACKAGE).read_bytes()
        prepare_day(self.source, self.folder)
        self.assertEqual((self.folder / PACKAGE).read_bytes(), package)
        path = self.source / NEWS
        path.write_bytes(b"\xef\xbb\xbf" + path.read_bytes().replace(b"\r\n", b"\n"))
        self.assertEqual(load_history(self.source).fingerprint, day.fingerprint)
        self.replace(NEWS, "One", "Changed")
        self.assertNotEqual(load_history(self.source).fingerprint, day.fingerprint)
        with self.assertRaises(FileExistsError):
            prepare_day(self.source, self.folder)
        self.assertEqual(load_day(self.folder), day)

    def test_data_only_visualization_and_empty_news(self):
        path = self.source / NEWS
        path.write_bytes(path.read_bytes().splitlines()[0] + b"\n")
        prepare_day(self.source, self.folder)
        chart = (self.folder / CHART).read_bytes()
        (self.folder / CHART).unlink()
        (self.folder / "private" / NEWS).unlink()
        self.assertEqual(visualize(self.folder).read_bytes(), chart)
        self.assertEqual((self.folder / "data" / NEWS).read_bytes(), path.read_bytes())

    def test_incomplete_windows(self):
        write_history(self.source, count=2)
        with self.assertRaisesRegex(ValueError, "70/20/10"):
            prepare_day(self.source, self.folder)

    def test_invalid_input_never_publishes_files(self):
        for name, old, new in [
            (HOURLY, "2001-01-01 08:00,2001-01-01 09:00,100\n", ""),
            (HOURLY, "08:00", "09:00"),
            (HOURLY, "09:00", "10:00"),
            (HOURLY, ",100\n", ",inf\n"),
            (DAILY, ",111\n", ",110\n"),
            (DAILY, "2001-01-01", "2001-01-02"),
            (NEWS, "B,", "A,"),
            (NEWS, "news_id,", "other,"),
            (NEWS, "timestamp,", "published,"),
            (NEWS, "headline,", "other,"),
            (NEWS, "Two", ""),
            (NEWS, "0.65", "-1"),
            (NEWS, "07:25", "08:25"),
            (NEWS, "08:00", "08:01"),
        ]:
            with self.subTest(name=name, old=old, new=new):
                write_history(self.source)
                self.replace(name, old, new)
                with self.assertRaises(ValueError):
                    prepare_day(self.source, self.folder)
                self.assertFalse(self.folder.exists())

    def test_missing_weekday_in_both_files(self):
        for name in (HOURLY, DAILY):
            path = self.source / name
            lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
            path.write_text("".join(s for s in lines if "2001-01-03" not in s), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "trading day"):
            prepare_day(self.source, self.folder)
