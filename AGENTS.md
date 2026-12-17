# Working in this repository

- Read [CONTRIBUTING.md](docs/CONTRIBUTING.md) and check `git status` before editing. Preserve teammates' work. Stay within the requested day unless the task needs a shared change.
- Default to offline development. Do not start a challenge, sign in, create keys, change account state or submit orders as part of coding or testing.
- Use synthetic inputs for tests and public examples. Keep credentials, sign-in links, downloaded files, live paths, private strategies and logs out of public content. Leave `private/` and environment files alone unless explicitly asked to work with specific local data. Never print keys.
- Keep the daily contract `target(closes, news)` in `days/day-NN/bot.py`. Use information available at decision time only. Keep imports free of side effects.
- Run `python -m unittest discover -v` and `python run.py 1` from the repo root, substituting the affected day. Put new tests in `tests/test_*.py` files.
- Explain the diff and test results. Only commit, push or open a PR when asked. Follow the branch and commit conventions in the contribution guide. Never force-push or bypass ignore rules.
