# Contributing

Keep one task per branch and one purpose per commit. A **commit** is a local snapshot. A **push** uploads the branch to GitHub. A **pull request** (PR) asks a teammate to review the branch before merging it into `main`.

> This repository is public. Branches, pull requests, issues and test logs are visible to everyone. Keep the team's files and live market path in the day's ignored `private/` folder. Never paste the API key or sign-in link into code, chat or a GitHub form.

## 1. Get the code once

Install Git and Python 3.11+ if needed. Open a terminal in the folder where you want the project. If you already have this repo locally, open it and skip cloning.

```sh
git clone https://github.com/Luiser13/hrt-munich-quant-championship.git
cd hrt-munich-quant-championship
python run.py 1
python -m unittest discover -v
```

These commands run offline after cloning. The first replay creates `days/day-01/private/`. The starter bot makes zero trades.

If you have no write access, use **Fork** on GitHub and clone your fork instead. Add the team repo once with `git remote add upstream https://github.com/Luiser13/hrt-munich-quant-championship.git`. In step 2, pull from `upstream` and keep pushing to `origin`.

## 2. Start a task

Agree on the day and who is editing which files. Check `git status` first. If you see unfinished work, finish it on its branch before switching. For a new task, start from an updated `main`.

```sh
git status
git switch main
git pull --ff-only origin main
git switch -c feat/day-01-momentum
```

Use a short branch name such as `fix/news-timing` or `test/day-02-warmup`. For an existing branch use `git switch branch-name` without `-c`.

## 3. Make and test the change

For the example branch, edit `days/day-01/bot.py`. Add synthetic tests in a file such as `tests/test_day_01.py`. Replace the day number in the replay command when working on another bot.

```sh
python run.py 1
python -m unittest discover -v
git status --short
git diff
```

Check that all inputs were available at the time of each decision. Never start a challenge, connect a real account or run a downloaded template to test a PR.

## 4. Stage and commit

Stage only the files for this change. Staging selects exactly what the next snapshot includes. Review it before committing.

```sh
git add days/day-01/bot.py
git diff --cached --stat
git diff --cached
git commit -m "feat(day-01): add a momentum signal"
```

If you wrote a test, stage it too before committing. To unstage a file while keeping your edits, use `git restore --staged path/to/file`. New files are ignored by default except the paths listed in [the ignore rules](../.gitignore). If a file is missing, use `git check-ignore -v path/to/file`. Review any new public path with a teammate. Never force-add a private file.

### Commit types

Use `type(scope): short action`. Choose a scope like `day-01`, `replay` or `docs`. Write the action in the imperative and omit the final period.

| Type | When to use it | Example |
| --- | --- | --- |
| `feat` | Add behavior | `feat(day-01): add a momentum signal` |
| `fix` | Correct a bug | `fix(replay): delay news until its tradable bar` |
| `refactor` | Improve structure with unchanged behavior | `refactor(replay): extract the price reader` |
| `test` | Add or correct tests | `test(day-02): cover a flat price series` |
| `docs` | Explain usage or decisions | `docs(readme): explain the news columns` |
| `perf` | Improve runtime or memory use | `perf(replay): index headlines by bar` |
| `ci` | Change automated checks | `ci(tests): run the daily smoke test` |
| `chore` | Maintain tools or project files | `chore(git): ignore local profiler output` |

## 5. Push and get a review

```sh
git push -u origin feat/day-01-momentum
```

1. On GitHub, choose **Compare & pull request**. Set the base to `Luiser13/hrt-munich-quant-championship` on `main`.
2. Give the PR a commit-style title. Explain the change, how you tested it and what could go wrong. Only include synthetic examples.
3. Ask a teammate to review **Files changed** and wait for the offline tests. To address comments, commit to the same branch and run `git push`. The PR updates automatically.
4. Once reviewed and green, use **Squash and merge** with a clear title. Update your local `main` using step 2 before the next task.

If Git rejects a push, check your branch and access. Avoid force-pushing over a teammate's changes. If a key has been pushed, treat it as exposed, tell the team privately and have it revoked or rotated immediately. Removing it in another commit leaves it in history.

## Working with an AI assistant

Start with a small task. A prompt you can reuse follows.

> Read AGENTS.md and CONTRIBUTING.md. Work on days/day-01/bot.py and tests/test_day_01.py only. Implement a momentum rule that stays flat until enough closes exist. Use synthetic data, run the tests and explain the diff. Leave staging, commits and pushes to me.

Review every changed line. Ask the assistant to explain timing, edge cases and failed tests. Check `git diff --cached` yourself before publishing. A passing test alone cannot establish that a strategy works on unseen data.
