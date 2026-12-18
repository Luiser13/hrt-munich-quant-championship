"""Synthetic practice history for the offline charts."""

import re
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from engine.data import CHART, DAILY, FILES, NEWS, PACKAGE, load_history, prepare_day
from engine.visualize import chart_data
from tests.test_data import write_history


class ChartTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "day-00"
        self.source = self.folder / "private"
        write_history(self.source)

    def test_price_times_and_news_groups(self):
        day = load_history(self.source)
        day.news[-1]["category"] = "TEST"
        data = chart_data(day.bars[:12], day.daily[:1], day.news)
        self.assertEqual(data["hourly"][0], ["2001-01-01 09:00", 100])
        self.assertEqual(data["daily"], [["2001-01-01", 111]])
        self.assertEqual(data["topics"], [["Test", [1, 1], [1, 0], [0, 1]]])
        self.assertEqual(data["mix"], [[1, 1], [0, 1]])
        self.assertEqual(data["unmatched"], 1)
        self.assertEqual(data["bins"][0], [1, 0])
        self.assertEqual(data["bins"][1], [0, 1])
        self.assertEqual(data["bins"][-1], [0, 1])

    def test_team_chart_links_to_all_three_research_csvs(self):
        prepare_day(self.source, self.folder)
        teammate = self.folder.parent / "teammate" / "day-00"
        with ZipFile(self.folder / PACKAGE) as archive:
            archive.extractall(teammate)
        chart = teammate / CHART
        links = re.findall(r'<a href="([^"]+)"', chart.read_text(encoding="utf-8"))
        self.assertCountEqual(links, [f"../data/{name}" for name in FILES])
        for link in links:
            self.assertTrue((chart.parent / link).is_file())
        self.assertFalse((teammate / "private").exists())

    def test_mismatched_days(self):
        (self.source / DAILY).write_text("date,close\n2001-01-03,101\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "same trading days"):
            prepare_day(self.source, self.folder)

    def test_practice_reuses_private_files_and_escapes_html(self):
        path = self.source / NEWS
        text = path.read_text(encoding="utf-8").replace("TEST", "</script><script>")
        path.write_text(text, encoding="utf-8")
        original = path.read_bytes()
        prepare_day(self.source, self.folder)
        self.assertEqual(path.read_bytes(), original)
        html = (self.folder / CHART).read_text(encoding="utf-8")
        self.assertIn("Day 00", html)
        self.assertNotIn("</script><script>", html.lower())
        self.assertIn(r"\u003c/script>", html.lower())
