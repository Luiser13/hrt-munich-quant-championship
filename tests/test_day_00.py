"""Synthetic practice history for the offline charts."""

import runpy
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

CHARTS = Path(__file__).resolve().parents[1] / "days" / "day-00" / "charts.py"
load_data = runpy.run_path(str(CHARTS))["load_data"]


class ChartTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.write("prices_hourly.csv", """timestamp,bar_end,close
2001-01-02 08:00,2001-01-02 09:00,100
2001-01-02 09:00,2001-01-02 10:00,101
""")
        self.write("prices_daily.csv", "date,close\n2001-01-02,101\n")
        self.write("news.csv", """category,window,sentiment,strength,tradable_from_bar
TEST,pre_open,positive,0,2001-01-02 08:00
TEST,pre_open,negative,0.1,2001-01-02 08:00
TEST,intraday,positive,0.65,2001-01-02 09:00
TEST,after_close,negative,1,2001-01-03 08:00
""")

    def write(self, name, text):
        (self.folder / name).write_text(text, encoding="utf-8")

    def test_price_times_and_news_groups(self):
        data = load_data(self.folder)
        self.assertEqual(data["hourly"][0], ["2001-01-02 09:00", 100])
        self.assertEqual(data["daily"], [["2001-01-02", 101]])
        self.assertEqual(data["topics"], [["Test", [1, 1], [1, 0], [0, 1]]])
        self.assertEqual(data["mix"], [[1, 1], [0, 1]])
        self.assertEqual(data["unmatched"], 1)
        self.assertEqual(data["bins"][0], [1, 0])
        self.assertEqual(data["bins"][1], [0, 1])
        self.assertEqual(data["bins"][-1], [0, 1])

    def test_mismatched_days(self):
        self.write("prices_daily.csv", "date,close\n2001-01-03,101\n")
        with self.assertRaisesRegex(ValueError, "same trading days"):
            load_data(self.folder)
