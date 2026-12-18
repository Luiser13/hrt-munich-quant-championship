"""Verify the winning file offline. Only --live connects to the qualifier."""

import argparse
import getpass
import importlib
import logging
import runpy
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine import ROOT, day_folder
from engine.data import load_day
from engine.live import SessionError, check_bot, check_challenge, trade_stream
from engine.strategy import load_target
from engine.submissions import git
from engine.tournament import verify_winner

SERVER = "https://qualifier.muniquant.org"


def require_clean_main() -> None:
    if git(ROOT, "branch", "--show-current") != "main" or git(ROOT, "status", "--porcelain"):
        raise SessionError("Deploy from a clean main checkout after review and merge.")


def load_client(private: Path):
    sdk = private / "muniquant_client.py"
    if not sdk.is_file():
        raise SessionError("Place the trusted organizer client in this day's private folder.")
    try:
        importlib.import_module("websockets.sync.client")
        # The SDK logs server response details that may be private.
        logging.getLogger("muniquant_client").disabled = True
        return runpy.run_path(str(sdk))["Client"]
    except ImportError:
        raise SessionError("Live mode needs httpx and websockets >= 13.") from None


def launch(folder: Path, winner: Path) -> None:
    private = folder / "private"
    history = load_day(folder)
    target = load_target(winner)
    client_type = load_client(private)
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        key = getpass.getpass("Dedicated My bots key (hidden): ").strip()
    if not key:
        raise SessionError("Missing bot key.")
    with client_type(SERVER, key, retries=0) as client:
        check_bot(client, expected=0)
        check_challenge(client, private, history.fingerprint)
        trade_stream(client, target, history.bars)


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--day", required=True, help="Local competition day, e.g. 01")
    parser.add_argument("--live", action="store_true", help="Enable qualifier orders")
    args, extra = parser.parse_known_args(argv)
    if extra:
        parser.error("Unexpected arguments. Never put a key on the command line.")
    try:
        folder = day_folder(args.day)
        if args.live:
            require_clean_main()
        winner = verify_winner(folder)
    except OSError:
        parser.error("Cannot read the winning file, local history or validation record.")
    except (ValueError, RuntimeError) as error:
        parser.error(str(error))

    if not args.live:
        print("Verified winner and history offline. No connection or orders.")
        return
    try:
        launch(folder, winner)
    except SessionError as error:
        raise SystemExit(f"Stopped. {error} Check any open position manually.") from None
    except (Exception, KeyboardInterrupt):
        # SDK exceptions can include private responses. Never retry an uncertain order.
        raise SystemExit("Stopped. Check My bots and any open position manually.") from None
    print("Session finished. Check the final result in My bots.")


if __name__ == "__main__":
    main()
