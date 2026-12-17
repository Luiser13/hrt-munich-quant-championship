import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from backtest import evaluate, example_prices
from run import DAYS, align_news, day_folder, load_bot, main, replay


class DailyBotTests(unittest.TestCase):
    def test_all_17_bots_can_replay_synthetic_prices(self):
        prices = example_prices()
        self.assertEqual(len(DAYS), 17)
        for day in DAYS:
            with self.subTest(day=day):
                targets = replay(load_bot(day), prices, {})
                evaluate(prices, targets)

    def test_invalid_days(self):
        for day in (0, 18):
            with self.assertRaises(ValueError):
                day_folder(day)

    def test_target_cannot_see_next_close_or_future_headlines(self):
        calls = []

        def observe(closes, news):
            calls.append((closes, news))
            return 0

        event = ({"headline": "Example"},)
        replay(observe, [12, 14, 11, 15], {1: event})
        self.assertEqual(calls, [((12,), ()), ((12, 14), event), ((12, 14, 11), ())])


class RunnerTests(unittest.TestCase):
    def test_explicit_private_replay_with_csv_and_news(self):
        with TemporaryDirectory() as folder, patch("run.ROOT", Path(folder)):
            private = Path(folder) / "days" / "day-01" / "private"
            private.mkdir(parents=True)
            (private / "prices_hourly.csv").write_text(
                "bar,close\n" + "".join(f"2001-01-02 {hour:02}:00,100\n" for hour in range(8, 14)),
                encoding="utf-8",
            )
            (private / "news.csv").write_text(
                "tradable_from_bar,headline\n2001-01-02 10:00,Example\n", encoding="utf-8"
            )
            (private / "strategy.py").write_text(
                "def target(closes, news):\n    return int(bool(news))\n", encoding="utf-8"
            )
            output = io.StringIO()
            args = ["run.py", "1", "--history", "--news", "--local"]
            with patch("sys.argv", args), redirect_stdout(output):
                main()
            self.assertIn("Local CSV | 5 intervals | headlines 1", output.getvalue())
            self.assertRegex(output.getvalue(), r"Day 01\s+-0.05%.*\s1\n")


class NewsTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.prices = Path(folder.name) / "prices.csv"
        self.news = Path(folder.name) / "news.csv"
        self.prices.write_text(
            "start,close\n2001-01-02 08:00,10\n2001-01-02 09:00,11\n2001-01-02 10:00,12\n",
            encoding="utf-8",
        )

    def test_news_is_available_just_before_tradable_bar(self):
        self.news.write_text(
            "tradable_from_bar,headline\n"
            "2001-01-02 08:00,No prior close\n"
            "2001-01-02 10:00,A\n2001-01-02 10:00,B\n"
            "2001-01-03 08:00,Outside replay\n",
            encoding="utf-8",
        )
        events = align_news(self.prices, self.news, "start")
        self.assertEqual(list(events), [1])
        self.assertEqual([x["headline"] for x in events[1]], ["A", "B"])

    def test_rejects_bad_alignment(self):
        self.news.write_text("tradable_from_bar\n2001-01-02 09:30\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Unmatched"):
            align_news(self.prices, self.news, "start")
        with self.assertRaisesRegex(ValueError, "bar-column"):
            align_news(self.prices, self.news, "missing")
        self.prices.write_text("bar\n2001-01-02 10:00\n2001-01-02 09:00\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "oldest first"):
            align_news(self.prices, self.news, "bar")
