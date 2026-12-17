import io
import math
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from statistics import mean, stdev
from tempfile import TemporaryDirectory
from unittest.mock import patch

from backtest import Execution, evaluate, evaluate_equity
from scoring import Benchmarks, TeamResult, main, qualifier_total


class ScoringTests(unittest.TestCase):
    def test_guide_examples_and_clipping_order(self):
        field = Benchmarks(-2, 3)
        self.assertEqual(field.points(1.5, 12), 70.30)
        self.assertEqual(field.points(2.5, 4), 45.05)
        self.assertEqual(field.points(2.5, 8), 90.10)
        self.assertEqual(field.points(4, 7), 87.50)
        self.assertEqual(field.points(-4, 4), 0.50)
        self.assertEqual(field.points(None, 0), 0)
        self.assertIsNone(field.points(None, 1))
        self.assertEqual(Benchmarks(1, 1).points(5, 4), 25)
        self.assertEqual(Benchmarks(-10, 10).points(15, 8), 100)
        self.assertEqual(Benchmarks(-10, 10).points(-15, 8), 1)
        # 1.0099 * 0.5 -> 0.50495. Rounding the raw score first would give 0.51.
        self.assertEqual(Benchmarks(0, 1).points(0.0001, 4), 0.50)

    def test_field_exclusions_and_fallback(self):
        excluded = [TeamResult(9, 12, member=True), TeamResult(-9, 12, insider=True),
                    TeamResult(-8, 15, active=False), TeamResult(7, 9, ranked=False)]
        small = [TeamResult(-5, 3), TeamResult(6, 2)]
        self.assertEqual(Benchmarks.from_field(excluded + small), Benchmarks(-5, 6))
        normal = [TeamResult(-2, 8), TeamResult(3, 10)]
        self.assertEqual(Benchmarks.from_field(excluded + small + normal), Benchmarks(-2, 3))
        self.assertEqual(Benchmarks.from_field([TeamResult(11, 8), TeamResult(12, 8)]),
                         Benchmarks(10, 10))
        with self.assertRaises(ValueError):
            Benchmarks.from_field(excluded)
        with self.assertRaises(ValueError):
            Benchmarks.from_field([TeamResult(None, 9)])

    def test_invalid_inputs(self):
        for low, high in ((1, -1), (math.nan, 2), (0, math.inf)):
            with self.assertRaises(ValueError):
                Benchmarks(low, high)
        for sr, n in ((0, -1), (1, 1.5), (math.nan, 8)):
            with self.assertRaises(ValueError):
                Benchmarks(-2, 3).points(sr, n)
        for day, points in ((15, 1), (0, 10), (1, 100.1), (1, 0.001)):
            with self.assertRaises(ValueError):
                qualifier_total({day: (points, 0)})

    def test_qualifier_best_eleven_returns_and_misses(self):
        self.assertEqual(qualifier_total({}).points, 0)
        rows = {d: (100, 0.01) for d in range(1, 12)}
        rows.update({12: (99.5, 1.0), 13: (75, 2.0)})
        result = qualifier_total(rows)
        self.assertEqual(result.points, 1100)
        self.assertAlmostEqual(result.summed_return, 0.11)
        self.assertEqual(result.counted_days, tuple(range(1, 12)))
        self.assertEqual(qualifier_total({1: (1, 0.05)}).points, 1)
        rows[14] = (100, 0.9)
        self.assertEqual(qualifier_total(rows).counted_days, result.counted_days)

    def test_totals_cli_and_duplicate_days(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "scores.csv"
            path.write_text("day,points,return\n1,70.30,0.01\n2,45.05,-0.005\n", encoding="utf-8")
            output = io.StringIO()
            with patch("sys.argv", ["scoring.py", str(path)]), redirect_stdout(output):
                main()
            self.assertIn("115.35 / 1100 points | summed return 0.50%", output.getvalue())
            path.write_text("day,points,return\n1,1,0\n1,1,0\n", encoding="utf-8")
            with patch("sys.argv", ["scoring.py", str(path)]), redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit):
                    main()


class AccountTests(unittest.TestCase):
    def test_direct_equity_full_path_and_cap(self):
        path = [100, 100, 110, 110, 121]
        returns = [0, 0.1, 0, 0.1]
        r = evaluate_equity(path, 4)
        self.assertAlmostEqual(r.sharpe, mean(returns) / stdev(returns) * math.sqrt(3024))
        self.assertEqual(r.scored_sharpe, 10)
        self.assertEqual(r.points(Benchmarks(-2, 3)), 50)
        self.assertAlmostEqual(r.total_return, 0.21)
        self.assertEqual(evaluate_equity([100, 90, 90], 1).scored_sharpe, -10)
        self.assertIsNone(evaluate_equity([100, 100, 100], 1).sharpe)
        for bad in ([100], [100, 0], [100, math.nan]):
            with self.assertRaises(ValueError):
                evaluate_equity(bad, 0)

    def test_partial_resizing_reversal_and_terminal_policy(self):
        targets = [0.5, 0.75, 0.25, -0.5, -0.5, 0, 1]
        prices = [100] * 8
        closed = evaluate(prices, targets, cost_bps=10)
        self.assertEqual(closed.trades, 3)
        expected = math.prod(1 - size * 0.001 for size in (0.5, 0.25, 0.5, 0.75, 0, 0.5, 2))
        self.assertAlmostEqual(closed.total_return, expected - 1)
        held = evaluate(prices, targets, cost_bps=10, execution=Execution(liquidate=False))
        self.assertEqual(held.trades, 2)
        self.assertGreater(held.total_return, closed.total_return)
        self.assertEqual(evaluate([100, 105], [0.5], 0, execution=Execution(liquidate=False)).trades, 0)

    def test_lot_rounding_hold_and_actual_exit_notional(self):
        model = Execution(1000, 2)
        # Two lots of two units held unchanged. Costs on 400 at entry and 480 at exit.
        r = evaluate([100, 125, 120], [0.5, 0.5], 10, execution=model)
        self.assertAlmostEqual(r.total_return, (80 - 0.88) / 1000)
        self.assertEqual(r.trades, 1)
        self.assertEqual(evaluate([100, 95], [-0.1], execution=model).trades, 0)
        self.assertAlmostEqual(evaluate([100, 90], [-0.5], 0, execution=model).total_return, 0.04)
        with self.assertRaises(ValueError):
            Execution(1000, 0)
        with self.assertRaises(ValueError):
            evaluate([100, 105], [math.nan])
