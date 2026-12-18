# Contributing

Every change goes through a branch and a reviewed PR to `main`. This includes docs, tests, recaps and AI edits. Never push directly to `main`.

## Start

Install [Git and Python](PRACTICE.md). From a clean checkout before the countdown, everyone runs

```sh
git switch main
git pull --ff-only origin main
git rev-parse --short HEAD
```

Read the last line to each other. It should match. If you have unfinished edits, save them on their own branch first.

For a bot, replace `01` and `javi` with your day and name.

```sh
python scripts/start_bot.py --day 01 --user javi
```

This creates `day-01/javi` and `days/day-01/bot.py`. The other names are `luis` and `tommaso`. For an existing submission use `git switch day-01/javi`. Work on one idea per person.

**Prompt for an agent**

> Read AGENTS.md. Edit only days/day-01/bot.py. My idea is [entry, exit, when to stay flat]. Use only the research data and the shared State. Show a hand-worked example and run the synthetic interface check. Leave backtesting, commits and PRs to us.

## Submit

```sh
python scripts/check_bot.py --day 01
git status --short
git add days/day-01/bot.py
git diff --cached
git commit -m "Day 01 — Javi — follow the last move"
git push -u origin day-01/javi
```

1. On GitHub choose **Compare & pull request**. Base `main`, compare `day-01/javi`. Open a draft when you have a first version.
2. Describe the hypothesis, entry and exit. Give a made-up example. Ask a teammate to review the code.
3. For revisions repeat the check, add and commit, then `git push`. The existing PR updates. Mark it ready when complete.
4. Luis compares the exact commits. Check the winning PR still has that commit before merging. Squash only after approval and passing **Offline tests**. Close the other PRs without merging.

## Shared changes

For engine, test or documentation changes, branch from current `main` using a descriptive name such as `fix/news-timing`. For recap, `python scripts/recap.py --day 01` creates `recap/day-01` and a blank recap. Stage the specific files, run `python -m unittest discover` and follow the same PR process.

The repo is public. Review every staged line. Keep competition files, detailed performance and credentials out of Git, logs and PRs. Never force-add ignored files or force-push. If a key leaks, revoke it and tell the team privately.
