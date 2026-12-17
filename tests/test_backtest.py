import math
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from backtest import evaluate, momentum, read_prices


class MomentumTests(unittest.TestCase):
    def test_warmup_and_direction(self):
        self.assertEqual(momentum([10, 12, 11, 12, 9, 8], 2), [0, 0, 1, 0, -1])

    def test_future_prices_cannot_change_earlier_targets(self):
        history = [100, 105, 99]
        up = momentum(history + [120, 130], 1)
        down = momentum(history + [80, 70], 1)
        self.assertEqual(up[:3], down[:3])
        self.assertNotEqual(up[3], down[3])

    def test_lookback_requires_a_later_return(self):
        for lookback in (-1, 0, 2, 3):
            with self.subTest(lookback=lookback), self.assertRaises(ValueError):
                momentum([10, 11, 12], lookback)


class EvaluationTests(unittest.TestCase):
    def test_flat_has_no_trades_or_sharpe(self):
        result = evaluate([100, 95, 105], [0, 0])
        self.assertEqual(result.total_return, 0)
        self.assertEqual(result.trades, 0)
        self.assertIsNone(result.sharpe)

    def test_compounding_and_peak_drawdown(self):
        result = evaluate([100, 120, 90, 110], [1, 1, 1], cost_bps=0)
        self.assertAlmostEqual(result.total_return, 0.10)
        self.assertAlmostEqual(result.max_drawdown, 0.25)
        self.assertEqual(result.trades, 1)

    def test_sharpe_includes_flat_intervals(self):
        result = evaluate([100, 100, 90], [0, -1], cost_bps=0)
        self.assertAlmostEqual(result.sharpe, math.sqrt(252 * 12 / 2))

    def test_entry_hold_reversal_and_final_exit_costs(self):
        result = evaluate([100] * 5, [1, 1, -1, -1], cost_bps=10)
        self.assertAlmostEqual(result.total_return, 0.999 * 0.998 * 0.999 - 1)
        self.assertEqual(result.trades, 2)

    def test_single_bar_round_trip(self):
        result = evaluate([100, 100], [1])
        self.assertAlmostEqual(result.total_return, -0.0005)
        self.assertIsNone(result.sharpe)

    def test_rejects_invalid_inputs_and_exhausted_equity(self):
        cases = [
            ([100], [], 0), ([100, 101], [], 0), ([100, 101], [2], 0),
            ([100, 0], [1], 0), ([100, math.nan], [1], 0),
            ([100, 101], [1], -1), ([100, 101], [1], math.inf),
            ([100, 200], [-1], 0),
        ]
        for case in cases:
            with self.subTest(case=case), self.assertRaises(ValueError):
                evaluate(*case)


class CsvTests(unittest.TestCase):
    def test_custom_column_with_utf8_bom_and_missing_header(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "prices.csv"
            path.write_text("mid,hour\n12.5,1\n10,2\n", encoding="utf-8-sig")
            self.assertEqual(read_prices(path, "mid"), [12.5, 10])
            with self.assertRaises(ValueError):
                read_prices(path, "close")

    def test_invalid_price_reports_line_number(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "prices.csv"
            path.write_text("close\n100\nmissing\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "line 3"):
                read_prices(path, "close")


if __name__ == "__main__":
    unittest.main()
