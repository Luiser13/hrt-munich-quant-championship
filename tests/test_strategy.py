import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path
from tempfile import TemporaryDirectory

from engine.strategy import State, decide, load_target


class StrategyTests(unittest.TestCase):
    def setUp(self):
        self.state = State("2001-01-01 08:00", "2001-01-01 09:00", (100.0,), (), 0)

    def test_only_exact_whole_lot_positions_are_valid(self):
        for lots in (-1, 0, 1):
            self.assertEqual(decide(lambda state: lots, self.state), lots)
        for bad in (True, False, None, 1.0, 0.5, "1", -2, 2):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                decide(lambda state: bad, self.state)
        with self.assertRaises(FrozenInstanceError):
            self.state.position = 1

    def test_template_stays_flat(self):
        template = Path(__file__).resolve().parents[1] / "templates" / "bot.py"
        self.assertEqual(decide(load_target(template), self.state), 0)

    def test_reloading_uses_the_current_source(self):
        with TemporaryDirectory() as folder:
            bot = Path(folder) / "bot.py"
            for value in (0, 1):
                bot.write_text(f"def target(state): return {value}\n", encoding="utf-8")
                self.assertEqual(decide(load_target(bot), self.state), value)

    def test_rejects_missing_or_incompatible_callback(self):
        with TemporaryDirectory() as folder:
            bot = Path(folder) / "bot.py"
            for source in ("", "target = 0", "def target(closes, news): return 1"):
                bot.write_text(source, encoding="utf-8")
                with self.subTest(source=source), self.assertRaises(ValueError):
                    load_target(bot)
