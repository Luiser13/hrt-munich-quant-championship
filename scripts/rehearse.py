"""Rehearse the full selection process in a disposable local repository."""

from datetime import date, timedelta
from pathlib import Path
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine import ROOT, day_folder
from engine.data import prepare_day
from engine.reporting import show_rows
from engine.submissions import git, start_bot
from engine.tournament import compare, freeze, validate, verify_winner

# Fictional pattern solely to exercise the fallback. It changes on the final two days.
EXAMPLES = {
    "luis": "1 if hour % 2 else -1",
    "javi": "1 if hour % 2 else 0",
    "tommaso": "-1 if not hour % 2 and hour != 10 else 0",
}


def history(path):
    path.mkdir()
    hourly = ["timestamp,bar_end,close"]
    daily = ["date,close"]
    price = 2400
    for i in range(20):
        day = date(2030, 1, 7) + timedelta(days=i + 2 * (i // 5))
        for hour in range(8, 20):
            price += 10 if hour % 2 else (-9 if i < 18 else 24)
            hourly.append(f"{day} {hour:02d}:00,{day} {hour+1:02d}:00,{price}")
        daily.append(f"{day},{price}")
    (path / "prices_hourly.csv").write_text("\n".join(hourly) + "\n", encoding="utf-8")
    (path / "prices_daily.csv").write_text("\n".join(daily) + "\n", encoding="utf-8")
    (path / "news.csv").write_text(
        "news_id,timestamp,window,category,sentiment,strength,headline,tradable_from_bar\n"
        "a,2030-01-07 07:55,pre_open,demo,positive,0.5,Fictional event,2030-01-07 08:00\n",
        encoding="utf-8",
    )


def setup(parent):
    """Only call with a new temporary directory. Never initialize over an existing repo."""
    root = parent / "team"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    for key, value in (("user.name", "Offline Demo"), ("user.email", "demo@example.invalid"),
                       ("commit.gpgSign", "false"), ("core.hooksPath", ".disabled-hooks")):
        git(root, "config", "--local", key, value)
    public = (".gitignore", ".gitattributes", "templates/bot.py", "templates/recap.md",
              "days/day-00/README.md")
    for name in public:
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, root / name)
    git(root, "add", *public)
    git(root, "commit", "-qm", "Shared starting point")
    folder = day_folder("00", root)
    history(parent / "fictional")
    prepare_day(parent / "fictional", folder)
    return folder


def submit(folder, user, expression):
    root = folder.parents[1]
    bot = start_bot(folder, user)
    bot.write_text("def target(state):\n    hour = int(state.next_bar[11:13])\n"
                   f"    return {expression}\n", encoding="utf-8", newline="\n")
    git(root, "add", bot.relative_to(root).as_posix())
    git(root, "commit", "-qm", f"Practice submission by {user}")
    git(root, "switch", "-q", "main")


def main():
    with tempfile.TemporaryDirectory(prefix="rehearsal-") as directory:
        folder = setup(Path(directory))
        root = folder.parents[1]
        print("Offline rehearsal | fictional prices | temporary Git repository")
        print("20 days split into 14 for research, 4 for comparison and 2 for validation.")
        for user, expression in EXAMPLES.items():
            submit(folder, user, expression)
        report = compare(folder)
        show_rows(report["submissions"])
        print("Frozen order", " > ".join(freeze(folder)["ranking"]))
        result = validate(folder, seconds_left=1200)
        print("Validation", ", ".join(f"{r['user']} {'passed' if r['passed'] else 'failed'}"
                                      for r in result["attempts"]))
        if result["winner"] != "javi" or len(result["attempts"]) != 2:
            raise SystemExit("Unexpected rehearsal result. Review the comparison.")
        git(root, "merge", "--ff-only", result["attempts"][-1]["commit"])
        verify_winner(folder)
        print("Verified the winning file. No network, orders or changes to your checkout.")


if __name__ == "__main__":
    main()
