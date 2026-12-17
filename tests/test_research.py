import io
import json
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import research
import run
from backtest import evaluate
from scoring import Benchmarks
from signals import Feature, Market, Rule, candidates


class FeatureTests(unittest.TestCase):
    def test_bad_parameters_cannot_enable_lookahead(self):
        with self.assertRaises(ValueError):
            Feature("trend", -1)
        with self.assertRaises(ValueError):
            Rule(Feature("news"), delay=-1)
        with self.assertRaises(ValueError):
            Market([1, 2], [], {0: ({"strength": "nan"},)})

    def test_calendar_uses_next_bar_even_across_a_weekend(self):
        bars = [datetime(2001, 1, 5, 19), datetime(2001, 1, 8, 8), datetime(2001, 1, 8, 9)]
        market = Market([100, 120, 110], bars, {})
        rule = Rule(Feature("calendar", hour=8, weekday=0), side=-1, exposure=0.5)
        self.assertEqual(rule.targets(market, 0, 2), [-0.5, 0])

    def test_delayed_news_hold_and_simultaneous_votes(self):
        good = {"sentiment": "positive", "category": "A", "window": "intraday", "strength": "0.9"}
        bad = {**good, "sentiment": "negative", "strength": "0.2"}
        market = Market([100] * 8, [], {1: (good, bad), 5: (bad,)})
        self.assertEqual(Feature("news").impulse(market, 1), 0)
        rule = Rule(Feature("news", min_strength=0.7), side=-1, hold=2, delay=1)
        self.assertEqual(rule.targets(market, 0, 7), [0, 0, -1, -1, 0, 0, 0])
        self.assertEqual(rule.targets(market, 2, 7), [0] * 5)

    def test_future_changes_cannot_affect_earlier_targets_or_grid(self):
        prefix = [100 + i % 4 for i in range(32)]
        news = {30: ({"category": "X", "sentiment": "negative"},)}
        a = Market(prefix + [90, 85], [], news)
        b = Market(prefix + [125, 150], [], {**news, 32: ({"category": "Y", "sentiment": "positive"},)})
        grid = list(candidates(a, 31, (1.0,)))
        self.assertEqual(grid, list(candidates(b, 31, (1.0,))))
        for rule in grid:
            self.assertEqual(rule.targets(a, 0, 33)[:32], rule.targets(b, 0, 33)[:32])

    def test_price_warmup_and_regime(self):
        market = Market([100] * 24 + [102, 90, 50], [], {})
        high = Rule(Feature("trend", 3, regime="high"))
        low = Rule(Feature("trend", 3, regime="low"))
        self.assertEqual(high.targets(market, 23, 26), [0, 1, -1])
        self.assertEqual(low.targets(market, 24, 26), [0, 0])


class ResearchTests(unittest.TestCase):
    def test_repeatable_block_interval_and_small_sample_policy(self):
        self.assertIsNone(research.block_interval([100] * 120))
        flat = research.block_interval([100] * 121)
        self.assertEqual(flat, {"mean_bps": 0, "low_bps": 0, "high_bps": 0})
        path = [100 + i % 7 for i in range(150)]
        self.assertEqual(research.block_interval(path), research.block_interval(path))
        self.assertLess(research.block_interval(path)["low_bps"], 0)

    def test_windows(self):
        self.assertEqual(research.session_windows(43, 2, 10),
                         [(3, 13), (13, 23), (23, 33), (33, 43)])
        for args in ((39, 3, None), (100, 0, 10), (200, 3, 50), (100, 2, -1)):
            with self.assertRaises(ValueError):
                research.session_windows(*args)

    def test_planted_calendar_rule_and_replay(self):
        market = research.demo_market()
        report = research.research(market)
        winner = report["leaderboard"][0]["rule"]
        self.assertEqual(winner["feature"]["kind"], "calendar")
        self.assertEqual(winner["feature"]["hour"], 11)
        self.assertEqual(winner["side"], 1)
        self.assertEqual(len(report["walk_forward"]), 3)
        self.assertGreaterEqual(report["holdout"]["selected"]["trades"], 8)
        self.assertGreater(report["holdout"]["selected"]["total_return"],
                           report["holdout"]["selected_double_cost"]["total_return"])
        self.assertEqual(report["holdout"]["flat"]["estimated_points"], 0)
        start, stop = report["windows"][-1]
        rule = Rule.from_dict(winner)
        direct = evaluate(market.prices[start:stop + 1], rule.targets(market, start, stop))
        self.assertEqual(report["holdout"]["selected"], research.metrics(direct, Benchmarks(-10, 10)))

    def test_holdout_and_forward_selection_do_not_leak(self):
        prices = [100 + i % 3 for i in range(201)]
        first = research.research(Market(prices, [], {}))
        # Last fold is [160, 200). Make all of its returns negative, add a new category.
        news = {160: ({"category": "NEW", "sentiment": "negative"},)}
        changed = prices[:161] + [prices[160] - i for i in range(1, 41)]
        second = research.research(Market(changed, [], news))
        self.assertEqual(first["leaderboard"], second["leaderboard"])
        self.assertEqual(first["walk_forward"], second["walk_forward"])
        self.assertNotEqual(first["holdout"], second["holdout"])
        # A change in the first validation session cannot affect that session's pick.
        third = research.research(Market(prices[:41] + list(range(101, 261)), [], {}))
        self.assertEqual(first["walk_forward"][0]["label"], third["walk_forward"][0]["label"])

    def test_flat_data_is_not_claimed_as_an_edge(self):
        report = research.research(Market([100] * 81, [], {}))
        self.assertEqual(report["holdout"]["selected"]["estimated_points"], 0)
        self.assertTrue(report["warnings"])

    def test_history_cli_aligned_news_and_scores(self):
        with TemporaryDirectory() as folder, patch("run.ROOT", Path(folder)):
            private = run.day_folder(1) / "private"
            private.mkdir(parents=True)
            prices = ["bar,close"]
            news = ["tradable_from_bar,category,sentiment,strength,window"]
            start = datetime(2001, 1, 1, 8)
            price = 100
            for i in range(241):
                bar = start + timedelta(hours=i)
                if i % 3 == 1:
                    positive = (i // 3) % 2 == 0
                    news.append(f"{bar},A,{'positive' if positive else 'negative'},0.9,intraday")
                    price += 1 if positive else -1
                prices.append(f"{bar},{price}")
            (private / "prices_hourly.csv").write_text("\n".join(prices), encoding="utf-8")
            (private / "news.csv").write_text("\n".join(news), encoding="utf-8")
            argv = ["research.py", "1", "--history", "--news", "--benchmarks", "-2", "3",
                    "--exposures", "0.5", "1", "--session-bars", "48", "--json"]
            output = io.StringIO()
            with patch("sys.argv", argv), redirect_stdout(output):
                research.main()
            report = json.loads(output.getvalue())
            self.assertEqual(report["benchmarks"], {"low": -2, "high": 3})
            self.assertEqual(report["leaderboard"][0]["rule"]["feature"]["kind"], "news")
            self.assertEqual(report["holdout"]["selected"]["estimated_points"], 100)
            self.assertEqual(report["holdout"]["selected"]["trades"], 16)

    def test_daily_run_with_field(self):
        output = io.StringIO()
        with patch("sys.argv", ["run.py", "1", "--benchmarks", "-2", "3"]), redirect_stdout(output):
            run.main()
        self.assertIn("assumed benchmark Sharpe [-2, 3]", output.getvalue())
