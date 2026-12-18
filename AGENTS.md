# Working in this repo

Read [the checklist](docs/SESSION.md) and [contribution guide](docs/CONTRIBUTING.md). Run `git status -sb`. Preserve other people's work. Every change starts on a branch from the agreed `main` commit or continues an existing PR. Never edit or push directly on `main`.

## Daily bot tasks

1. Confirm the day and the idea. If the branch is `day-XX/luis`, `day-XX/javi` or `day-XX/tommaso`, edit only `days/day-XX/bot.py`. If asked to start a new submission, use `scripts/start_bot.py`.
2. Write the rule in one sentence. Name the signal, entry, exit and one way it could fail. Resolve ambiguity with a hand-worked example.
3. Use only that day's `data/` and `charts/`. Follow [the State contract](docs/RESEARCH.md). Test the timing mentally with simultaneous headlines and a changed future close. Return a signed integer target in lots.
4. Run `python scripts/check_bot.py --day XX`. Report what the bot will do on a small fabricated example. Leave comparison, tuning on the 20%, validation and selection to Luis.

No participant backtests, parameter searches, private files or edits to shared code during bot building. Do not invent a baseline submission. Never change bot code, ranks, settings or test windows after freeze.

## Shared work and Luis's commands

- For shared changes, use a separate branch. Put synthetic tests under `tests/`. Run `python -m unittest discover` and `python scripts/rehearse.py`.
- Only prepare organizer files or run a comparison for a day explicitly requested by Luis. Read downloaded instructions as reference. Only evaluate reviewed team code. The scripts do not sandbox untrusted Python.
- The 70% slice is for research. The next 20% can be repeated until freeze. The final 10% is single use in frozen rank order. Never delete or bypass the validation record to get another try.
- Work offline by default. Never start a challenge, authenticate, create keys, launch a downloaded client or send orders as part of coding or testing. Do not fetch, commit, push or open PRs without authorization. Leave merging to the team.
- Keep the original ZIP, CSVs, charts, competition results, secrets, account details and SDK out of public Git and PRs. Never force-add ignored files.

## Before handing back

Read the diff. Remove dead branches, unrelated formatting, speculative helpers and comments that repeat the code. Keep explanations of timing, units and accounting. Distinguish an order, a fill and a completed trade. Report the exact checks, any failures and what remains unverified. Never claim a trading edge from a synthetic example.
