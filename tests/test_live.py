"""Synthetic feed only. Never import or run a downloaded client."""

import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, call, patch

from engine.backtest import replay
from engine.live import SessionError, check_bot, check_challenge, trade_stream
from engine.strategy import HISTORY


def hour(index):
    return f"2030-01-02 {8 + index:02}:00"


def tick(index, **fields):
    return {"type": "tick", "step": index, "mid": 101 + index,
            "qualifier": {"bar": hour(index), "next_bar": hour(index + 1)}, **fields}


READY = {"type": "snapshot", "state": "ready"}
END = {"type": "finished"}
BARS = [{"timestamp": "2030-01-01 19:00", "close": 100.0}]


class LiveTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(redirect_stdout(io.StringIO()))
        self.client = Mock(feed_account="team")
        self.client.account.return_value = {"bot": {"position": 0, "active": True}}
        self.client.market.return_value = {"state": "running", "step": 0}
        self.client.order.side_effect = lambda side, n: {"filled": n, "resting": 0}

    def feed(self, *messages, target, bars=BARS):
        self.client.stream.return_value = iter(messages)
        trade_stream(self.client, target, bars)

    def test_snapshot_and_fresh_news_match_replay(self):
        before = [{"timestamp": "2030-01-01 19:00", "close": float(i + 1)}
                  for i in range(HISTORY)]
        news = [{"tradable_from_bar": hour(i), "headline": str(j), "strength": 0.3}
                for j, i in enumerate([0, 1, 1, 2])]
        seen = []
        target = lambda state: seen.append(state) or 0
        preopen = dict(news[0], tradable_from_bar=hour(0) + ":00", strength="0.3")
        clock = {"bar": hour(0) + ":00", "next_bar": hour(1) + ":00"}
        self.feed(dict(READY, news=[preopen]), tick(0, news=news[1:3], qualifier=clock),
                  tick(1, news=news[3:]), tick(2, qualifier={"bar": hour(2)}),
                  END, target=target, bars=before)
        self.assertEqual(len(seen), 2)
        self.assertEqual(seen[0].news, tuple(news[:3]))
        self.assertEqual(seen[0].closes, tuple(range(2, HISTORY + 1)) + (101,))
        expected = seen.copy()
        seen.clear()
        bars = before + [{"timestamp": hour(i), "close": 101 + i} for i in range(3)]
        offline = [dict(n, news_id=str(i)) for i, n in enumerate(news)]
        replay(target, bars, offline, len(before), len(bars))
        self.assertEqual(seen, expected)
        self.client.order.assert_not_called()

    def test_only_new_ticks_act_and_reversal_is_one_order(self):
        target = Mock(side_effect=[1, 1, -1])
        self.client.account.side_effect = [{"bot": {"position": p}} for p in (0, 1)]
        self.client.market.side_effect = [{"step": i, "state": "running"} for i in (0, 3)]
        self.feed(READY, tick(0), tick(0), tick(1, recovered=True, qualifier=None),
                  tick(2), tick(3), END, tick(4), target=target)
        self.assertEqual(target.call_count, 3)
        latest = target.call_args.args[0]
        self.assertEqual(latest.closes, (100, 101, 102, 103, 104))
        self.assertEqual(latest.position, 1)
        self.assertEqual(self.client.order.call_args_list, [call("buy", 1), call("sell", 2)])

    def test_recovered_first_tick_expires_snapshot_news(self):
        target = Mock(return_value=0)
        snapshot = dict(READY, news=[{"tradable_from_bar": hour(0)}])
        self.feed(snapshot, tick(0, recovered=True), tick(1), END, target=target)
        target.assert_called_once()
        self.assertEqual(target.call_args.args[0].news, ())
        self.client.order.assert_not_called()

    def test_rejects_bad_session_or_feed(self):
        for events in [(dict(READY, state="running"), tick(0)), (tick(0),),
                       (READY, tick(0, mid=float("nan"))), (READY, tick(0), tick(2)),
                       (READY, tick(0, qualifier=None)), (READY,)]:
            with self.subTest(events=events), self.assertRaises(SessionError):
                self.feed(*events, target=lambda _: 0)
        self.client.order.assert_not_called()

    def test_no_retry_after_timeout_or_partial_fill(self):
        for result in [TimeoutError(), {"filled": 0, "resting": 0}]:
            self.client.order.reset_mock()
            self.client.order.side_effect = [result]
            with self.assertRaises((TimeoutError, SessionError)):
                self.feed(READY, tick(0), tick(1), END, target=lambda _: 1)
            self.client.order.assert_called_once_with("buy", 1)

    def test_rejects_personal_key_wrong_position_or_disabled_bot(self):
        for account in [{"position": 0}, {"bot": {"position": 1}},
                        {"bot": {"position": 0, "active": False}}]:
            self.client.account.return_value = account
            with self.assertRaises(SessionError):
                check_bot(self.client, 0)
        self.client.order.assert_not_called()

    def test_skip_stale_signal_and_continue(self):
        self.client.market.return_value["step"] = 1
        self.feed(READY, tick(0), tick(1), END, target=Mock(side_effect=[1, -1]))
        self.client.order.assert_called_once_with("sell", 1)

    def test_wrong_challenge_discards_temporary_history(self):
        with TemporaryDirectory() as folder, patch("engine.live.load_history") as load:
            load.return_value.fingerprint = "other"
            with self.assertRaises(SessionError):
                check_challenge(self.client, Path(folder), "tested")
            self.assertEqual(list(Path(folder).iterdir()), [])
            self.client.stream.assert_not_called()


class DeployTests(unittest.TestCase):
    def test_dry_run_verifies_without_key_or_client(self):
        from scripts import deploy

        with patch.object(deploy, "verify_winner") as verify, patch.object(deploy, "launch") as launch:
            with redirect_stdout(io.StringIO()):
                deploy.main(["--day", "01"])
            verify.assert_called_once_with(deploy.day_folder("01"))
            launch.assert_not_called()

    def test_live_requires_clean_main(self):
        from scripts import deploy

        for answers in [["feature"], ["main", " M bot.py"]]:
            with (
                patch.object(deploy, "git", side_effect=answers),
                patch.object(deploy, "verify_winner") as verify,
                patch.object(deploy, "launch") as launch,
            ):
                with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
                    deploy.main(["--day", "01", "--live"])
                verify.assert_not_called()
                launch.assert_not_called()

    def test_operator_mode_disables_retries_and_redacts_sdk_errors(self):
        from scripts import deploy

        with (
            patch.object(deploy, "git", side_effect=["main", ""]),
            patch.object(deploy, "verify_winner"),
            patch.object(deploy, "load_target"),
            patch.object(deploy, "load_day"),
            patch.object(deploy, "load_client") as sdk,
            patch.object(deploy.getpass, "getpass", return_value="synthetic"),
        ):
            client_type = sdk.return_value
            client = client_type.return_value.__enter__.return_value
            client.account.side_effect = TimeoutError("synthetic response")
            with self.assertRaises(SystemExit) as stopped:
                deploy.main(["--day", "01", "--live"])
            self.assertNotIn("synthetic", str(stopped.exception))
            client_type.assert_called_once_with(deploy.SERVER, "synthetic", retries=0)
            client.order.assert_not_called()
