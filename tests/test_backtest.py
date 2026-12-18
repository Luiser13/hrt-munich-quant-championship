import math
import unittest
from datetime import datetime, timedelta
from statistics import mean, stdev

from engine.backtest import replay


def bars(*prices):
    start = datetime(2001, 1, 1, 8)
    return [{"timestamp": (start + timedelta(hours=i)).strftime("%Y-%m-%d %H:%M"),
             "close": price} for i, price in enumerate(prices)]


class TimingTests(unittest.TestCase):
    def test_snapshot_and_new_headlines_only_once_before_the_tradable_bar(self):
        rows = bars(90, 100, 110, 120, 130, 140)
        news = [{"tradable_from_bar": rows[i]["timestamp"], "headline": text}
                for i, text in [(0, "old"), (1, "snapshot"), (2, "A"), (2, "B"),
                                (4, "C"), (5, "future")]]
        calls = []

        def observe(state):
            calls.append(state)
            return 0

        replay(observe, rows, news, 1, 5)
        self.assertEqual(len(calls), 3)
        first = calls[0]
        self.assertEqual(first.bar, "2001-01-01 09:00")
        self.assertEqual(first.next_bar, "2001-01-01 10:00")
        self.assertEqual(first.closes, (90, 100))
        self.assertEqual(first.news, tuple(news[1:4]))
        self.assertEqual(calls[1].news, ())
        self.assertEqual(calls[2].news, (news[4],))

        rows[2]["close"] = 1
        replay(observe, rows, news, 1, 5)
        self.assertEqual(calls[3], first)
        self.assertNotEqual(calls[4], calls[1])

    def test_headline_mutation_cannot_change_another_run(self):
        rows = bars(100, 110)
        news = [{"tradable_from_bar": rows[1]["timestamp"], "strength": 0.4}]

        def mutate(state):
            state.news[0]["strength"] = 1
            return 0

        replay(mutate, rows, news, 0, 2)
        self.assertEqual(news[0]["strength"], 0.4)

    def test_last_240_prices_include_the_fresh_close(self):
        calls = []

        def observe(state):
            calls.append(state.closes)
            return 0

        replay(observe, bars(*range(1, 244)), [], 240, 243)
        self.assertEqual(calls[0], tuple(range(2, 242)))
        self.assertEqual(calls[1], tuple(range(3, 243)))

    def test_single_tick_has_no_following_bar_or_order(self):
        result = replay(lambda state: self.fail("unexpected order"), bars(50, 500), [], 1, 2)
        self.assertEqual(result.pnl, 0)
        self.assertEqual(result.trades, 0)
        self.assertIsNone(result.sharpe)


class AccountingTests(unittest.TestCase):
    def test_first_tick_earns_nothing_and_both_sides_pay_costs(self):
        result = replay(lambda state: -1, bars(100, 2000, 1990), [], 1, 3)
        # 25 tonnes at a $10 gain, less $12.50 entry and $12.4375 forced exit.
        self.assertAlmostEqual(result.pnl, 225.0625)
        self.assertAlmostEqual(result.total_return, 225.0625 / 1_000_000)
        self.assertEqual(result.trades, 1)
        self.assertAlmostEqual(result.sharpe, math.sqrt(252 * 12 / 2))
        self.assertEqual(result.max_drawdown, 0)

    def test_hold_reversal_and_discretionary_exit(self):
        positions = []
        targets = iter([1, 1, -1, 0])

        def trade(state):
            positions.append(state.position)
            return next(targets)

        result = replay(trade, bars(2000, 2100, 2100, 1900, 1800), [], 0, 5)
        self.assertEqual(positions, [0, 1, 1, -1])
        self.assertEqual(result.trades, 2)
        self.assertAlmostEqual(result.pnl, 7500 - 12.50 - 2 * 13.125 - 11.875)
        returns = [0, 2487.50 / 1_000_000, 0, 4973.75 / 1002487.50, -11.875 / 1007461.25]
        self.assertAlmostEqual(result.sharpe, mean(returns) / stdev(returns) * math.sqrt(3024))

    def test_drawdown_from_peak_to_net_liquidation(self):
        result = replay(lambda state: 1, bars(1000, 1200, 900), [], 0, 3)
        self.assertAlmostEqual(result.max_drawdown, 1 - 997488.125 / 1004993.75)
        self.assertEqual(result.trades, 1)

    def test_flat_is_unscored(self):
        result = replay(lambda state: 0, bars(100, 95, 105), [], 0, 3)
        self.assertEqual(result.total_return, 0)
        self.assertEqual(result.trades, 0)
        self.assertIsNone(result.sharpe)

    def test_rejects_bad_windows_prices_and_lots(self):
        for start, stop in [(-1, 1), (0, 0), (1, 0), (1, 3)]:
            with self.subTest(start=start, stop=stop), self.assertRaises(ValueError):
                replay(lambda s: 0, bars(100, 101), [], start, stop)
        for price in [0, -1, math.inf, math.nan]:
            with self.subTest(price=price), self.assertRaises(ValueError):
                replay(lambda s: 0, bars(100, price), [], 0, 2)
        with self.assertRaises(ValueError):
            replay(lambda s: 0.5, bars(100, 101), [], 0, 2)

    def test_rejects_unaffordable_lots_and_exhausted_equity(self):
        with self.assertRaisesRegex(ValueError, "Insufficient"):
            replay(lambda s: 1, bars(40000, 40001), [], 0, 2)
        with self.assertRaisesRegex(ValueError, "exhausted"):
            replay(lambda s: -1, bars(1000, 42000), [], 0, 2)
