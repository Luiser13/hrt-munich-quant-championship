# Contributing

**Every change starts on a branch and goes through a pull request (PR).** This includes documentation, tests and changes made with AI. Never push directly to `main`.

Push your branch after the first useful commit so GitHub can compare it with `main`. Open a draft PR straight away. Each new push to that branch updates the same PR, so teammates can comment while you work.

## First setup

Install Git and Python 3.11 or newer. If you have the repository already, open a terminal at its root and skip the clone.

```sh
git clone https://github.com/Luiser13/hrt-munich-quant-championship.git
cd hrt-munich-quant-championship
```

If you lack write access, fork the repository and clone your fork instead. Add the team repository once with `git remote add upstream https://github.com/Luiser13/hrt-munich-quant-championship.git`. Pull from `upstream` in step 1 and push your branch to `origin`.

If you used the old layout, Git leaves ignored data at the old location. Copy each local `day-NN/private/` folder into the matching `days/day-NN/` directory. Compare existing files before copying. Keep the originals until you have checked the new paths.

## 1. Branch before you edit

Agree on the day and the files you plan to change. Run `git status`. If it shows unfinished work, save that work on its own branch before starting another task.

```sh
git switch main
git pull --ff-only origin main
git switch -c feat/day-01-momentum
```

Use a short name for one task, such as `fix/news-timing` or `docs/replay`. To resume an existing PR, switch to its branch with `git switch feat/day-01-momentum`.

## 2. Make a small commit

For this example, edit `days/day-01/bot.py` and add a synthetic test in `tests/test_day_01.py`. Run commands from the repository root.

```sh
python -m unittest discover -v
python run.py 1
git status --short
git diff
git add days/day-01/bot.py tests/test_day_01.py
git diff --cached
git commit -m "feat(day-01): follow the last price move"
```

Replace the example paths and day number with yours. A commit saves the staged changes locally. To unstage a file and keep its edits, run `git restore --staged path/to/file`.

This repository is public. Review every staged line, including AI edits. Use synthetic data in tests, screenshots and review comments. Keep downloads, reports, team research and market paths in `days/day-NN/private/`. Keep keys and sign-in links out of Git and chat. If you expose a key, alert the team privately and revoke it.

The [ignore rules](../.gitignore) exclude new paths by default. Check unexpected omissions with `git check-ignore -v path/to/file`. Add a narrow exception for a new public source file when needed. Never force-add ignored files.

## 3. Push the branch and open a draft PR

```sh
git push -u origin feat/day-01-momentum
```

1. On GitHub, choose **Compare & pull request**. Set the base to `Luiser13/hrt-munich-quant-championship:main` and compare your branch.
2. Describe the behavior you changed, how to reproduce it offline and what you want reviewed. Choose **Create draft pull request** while work is in progress.
3. Invite a teammate to look at **Files changed**. They can comment on individual lines. To respond, edit locally, stage the relevant files, commit and run `git push` on the same branch. Keep the discussion in one PR.

## 4. Review and merge

Mark the PR **Ready for review** when the change is complete. Request a teammate's review. The reviewer should check the latest diff, repeat the relevant test and flag timing errors or private data. If a change affects trading, check costs and the first bar on which the bot may act.

Resolve review comments. After substantive edits, ask the reviewer to check the latest commit. Merge only after a teammate approves and the **Offline tests** check passes. Use **Squash and merge**. If Git rejects a push, inspect the remote changes with your teammate. Never force-push.

After the merge, switch back to `main` and pull with `git pull --ff-only origin main` before branching again.

## Commit and PR titles

Use `type(scope): short action`. Give the change one purpose and name the affected day or component.

| Type | Example |
| --- | --- |
| `feat` | `feat(day-01): follow the last price move` |
| `fix` | `fix(replay): align news with its first tradable bar` |
| `refactor` | `refactor(replay): extract the price reader` |
| `test` | `test(day-02): cover flat prices` |
| `docs` | `docs(research): explain the news columns` |
| `perf` | `perf(replay): index headlines by bar` |
| `ci` | `ci(tests): run the daily smoke test` |
| `chore` | `chore(git): ignore local profiler output` |

## Working with an agent

Start on the task branch. Give the agent a specific check and tell it what it may publish. Adapt this example to your task.

> Follow [AGENTS.md](../AGENTS.md). On this branch, change only `days/day-01/bot.py` and `tests/test_day_01.py`. Stay flat until two closes are available, then follow the last move. Test rising, falling and equal closes. Show the diff and results. Leave the commit and PR to me.
