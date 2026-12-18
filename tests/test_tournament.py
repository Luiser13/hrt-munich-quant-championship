"""Local Git integration. All commits and history live in disposable repositories."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from engine import TEAM, day_folder
from engine.data import DAILY, HOURLY, NEWS, PACKAGE, CHART
from engine.submissions import create_from_template, git, start_bot
from engine.tournament import backtest, compare, freeze, qualifies, validate, verify_winner
from engine.worker import run_bot
from scripts.rehearse import EXAMPLES, setup, submit


class BotChecks(unittest.TestCase):
    def test_bad_source_or_result(self):
        for source in (b"import os", b"from pathlib import Path", b"import math, sys",
                       b"open('future.csv')", b"def target(:", b"def other(): return 0",
                       b"def target(s): return True", b"def target(s): return 2"):
            with self.subTest(source=source), self.assertRaises(ValueError):
                run_bot(source)

    def test_timeout(self):
        with self.assertRaisesRegex(ValueError, "timed out"):
            run_bot(b"def target(s):\n    while True: pass\n", timeout=0.25)

    def test_error_reports_line_without_printing_private_text(self):
        with self.assertRaisesRegex(ValueError, "bot.py line 2") as raised:
            run_bot(b"def target(state):\n    raise ValueError('PRIVATE MESSAGE')\n")
        self.assertNotIn("PRIVATE MESSAGE", str(raised.exception))

    def test_only_qualifying_results(self):
        result = dict(trades=8, pnl=0.1, sharpe=0.01)
        self.assertTrue(qualifies(result))
        for change in (dict(trades=7), dict(pnl=0), dict(sharpe=0), dict(sharpe=None)):
            self.assertFalse(qualifies(result | change))

    def test_valid_days_only(self):
        for day in ("-1", "15", "16", "17", "18", "day-01", "1/../2", "001", ""):
            with self.subTest(day=day), self.assertRaises(ValueError):
                day_folder(day)
        self.assertEqual(day_folder("1"), day_folder("01"))
        self.assertEqual(day_folder("00").name, "day-00")
        self.assertEqual(day_folder("14").name, "day-14")


class TournamentTests(unittest.TestCase):
    def setUp(self):
        parent = self.enterContext(TemporaryDirectory())
        self.folder = setup(Path(parent))
        self.root = self.folder.parents[1]
        self.bot = self.folder / "bot.py"

    def git(self, *args):
        return git(self.root, *args)

    def test_rank_freeze_fallback_and_verify(self):
        for user, expression in EXAMPLES.items():
            submit(self.folder, user, expression)
        report = compare(self.folder)
        self.assertEqual(report["ranking"], list(TEAM))
        self.assertEqual(self.git("branch", "--show-current"), "main")
        self.assertFalse(self.bot.exists())
        freeze(self.folder)

        # A later push must not silently change the tested source.
        self.git("switch", "day-00/javi")
        self.bot.write_text("def target(s): return 0\n", encoding="utf-8")
        self.git("commit", "-qam", "Changed after freeze")
        self.git("switch", "main")
        decision = validate(self.folder, seconds_left=1200)
        self.assertEqual(decision["winner"], "javi")
        self.assertEqual([r["user"] for r in decision["attempts"]], ["luis", "javi"])
        old = report["submissions"][1]["commit"]
        self.assertEqual(decision["attempts"][-1]["commit"], old)
        with patch("engine.tournament.run_bot", side_effect=AssertionError):
            self.assertEqual(validate(self.folder), decision)
        for action in (freeze, compare, lambda folder: backtest(folder, self.bot)):
            with self.assertRaisesRegex(ValueError, "frozen"):
                action(self.folder)
        with self.assertRaisesRegex(ValueError, "winning submission"):
            verify_winner(self.folder)
        self.git("merge", "--ff-only", old)
        self.assertEqual(verify_winner(self.folder), self.bot)
        self.bot.write_bytes(self.bot.read_bytes() + b"# untested\n")
        with self.assertRaisesRegex(ValueError, "winning submission"):
            verify_winner(self.folder)

    def test_failed_checks_are_isolated_and_retryable_before_freeze(self):
        submit(self.folder, "javi", "2")
        submit(self.folder, "luis", "1 if hour % 2 else 0")
        first = compare(self.folder)
        self.assertEqual(first["ranking"], ["luis"])
        self.assertIn("error", first["submissions"][1])
        self.assertIn("error", first["submissions"][2])
        self.git("switch", "day-00/javi")
        self.bot.write_text("def target(s): return 0\n", encoding="utf-8")
        self.git("add", "days/day-00/bot.py")
        self.git("commit", "-qm", "Repair")
        self.git("switch", "main")
        repaired = compare(self.folder, ["javi"])["submissions"][0]
        self.assertNotIn("error", repaired)
        self.assertFalse(repaired["qualified"])
        self.git("switch", "day-00/javi")
        (self.root / "README.md").write_text("extra", encoding="utf-8")
        self.git("add", "README.md")
        self.git("commit", "-qm", "Out of scope")
        self.git("switch", "main")
        second = compare(self.folder, ["javi"])
        self.assertIn("Change only", second["submissions"][0]["error"])
        self.assertEqual(freeze(self.folder)["ranking"], [])
        self.assertIsNone(validate(self.folder)["winner"])
        with self.assertRaisesRegex(ValueError, "Stay flat"):
            verify_winner(self.folder)

    def test_deadline_and_tampered_history(self):
        submit(self.folder, "javi", EXAMPLES["javi"])
        compare(self.folder, ["javi"])
        freeze(self.folder)
        with patch("engine.tournament.run_bot", side_effect=AssertionError):
            decision = validate(self.folder, seconds_left=300)
        self.assertEqual(decision["attempts"], [])
        self.assertIsNone(decision["winner"])
        news = self.folder / "private" / NEWS
        news.write_bytes(news.read_bytes().replace(b"Fictional", b"Revised"))
        with self.assertRaisesRegex(ValueError, "changed"):
            validate(self.folder)

    def test_interrupted_validation_cannot_be_retried(self):
        submit(self.folder, "javi", EXAMPLES["javi"])
        compare(self.folder, ["javi"])
        freeze(self.folder)
        with patch("engine.tournament.run_bot", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                validate(self.folder)
        with self.assertRaisesRegex(ValueError, "already started"):
            validate(self.folder)

    def test_all_qualifiers_fail_validation(self):
        submit(self.folder, "luis", EXAMPLES["luis"])
        submit(self.folder, "tommaso", EXAMPLES["tommaso"])
        compare(self.folder, ["tommaso", "luis"])
        freeze(self.folder)
        decision = validate(self.folder)
        self.assertEqual([r["user"] for r in decision["attempts"]], ["luis", "tommaso"])
        self.assertIsNone(decision["winner"])
        with self.assertRaisesRegex(ValueError, "Stay flat"):
            verify_winner(self.folder)

    def test_generated_files_keep_private_and_originals_survive(self):
        self.assertEqual(self.git("status", "--porcelain"), "")
        for name in (CHART, PACKAGE, "private/selection/comparison.json", "private/secret.env",
                     *(f"data/{name}" for name in (HOURLY, DAILY, NEWS))):
            path = f"days/day-00/{name}"
            self.assertEqual(self.git("check-ignore", path), path)
        bot = start_bot(self.folder, "tommaso")
        self.assertIn("bot.py", self.git("status", "--porcelain", "-uall"))
        run_bot(bot.read_bytes())
        self.assertEqual(backtest(self.folder, bot)["trades"], 0)
        with self.assertRaisesRegex(ValueError, "already exists"):
            start_bot(self.folder, "tommaso")
        with self.assertRaisesRegex(ValueError, "clean main"):
            create_from_template(self.folder, "recap/day-00", "recap.md")

    def test_recap_has_no_automatic_private_content(self):
        recap = create_from_template(self.folder, "recap/day-00", "recap.md")
        self.assertIn("Day 00", recap.read_text(encoding="utf-8"))
        self.assertNotIn("Fictional event", recap.read_text(encoding="utf-8"))
        self.assertIn("recap.md", self.git("status", "--porcelain", "-uall"))
