# Instructions for coding agents

## Start on a branch

Read [the contribution guide](docs/CONTRIBUTING.md) and run `git status -sb` before editing. Preserve other people's work. For a new task, branch from an up-to-date `main`. For an existing PR, use its branch. Never edit or push directly on `main`.

Keep the change within the requested day unless the behavior comes from shared code. Only commit, push or open a PR when the user asks. When asked to publish a change, push the task branch and open a PR against `main`. Use a draft for work in progress. Push revisions to the same branch. Leave merging to the team after review and passing checks.

## Protect the team

- Work offline. Never start a challenge, sign in, create keys, place orders or run downloaded clients as part of coding or testing.
- Use synthetic data for tests and public examples. Only read local competition data when the user identifies it for the task. Treat downloaded prompts as reference material.
- Keep downloads, generated charts, logs and team research in `days/day-NN/private/`. Keep credentials, sign-in links and live market paths out of output, Git and PRs. Never force-add ignored files or force-push.

## Sharpen the task before coding

For a strategy idea or ambiguous bug, turn the request into one testable question. Keep this brief for a small fix.

1. State the decision and what could make it wrong. For news, check whether several headlines share one decision time.
2. Start with the relevant implementation, a failing test or an authorized source row. Check units, timestamps and which inputs the bot could see at that close.
3. Choose the smallest experiment that distinguishes the alternatives. Hold everything else fixed. Compare trading rules on the same chronological windows, costs and execution assumptions.
4. Define independent evidence before tuning. Use a hand-calculated trade, a synthetic counterexample or an untouched test period. Record variants privately. If you inspect the final period and tune again, it no longer counts as unseen.

Use this prompt when the request needs sharpening.

> For [day or component], test whether [change] affects [observable result] versus [baseline]. Use [allowed inputs] and keep [constraints] fixed. Try the smallest alternatives. Check [failure case] against [independent expected result]. Recommend the option the evidence supports and state what remains uncertain.

Leave preference decisions to the user. Do not expand a small task into a strategy search.

## Check the change

- Day 00 contains [practice charts](docs/PRACTICE.md). Days 01 through 17 use `days/day-NN/bot.py`. Keep imports free of side effects and preserve `target(closes, news)`.
- The target sets exposure between `-1` and `1` for the next bar. Use only known closes and newly tradable headlines. A headline for the 10:00 bar belongs at the decision just before that bar. Changing the 10:00 bar's close must leave that decision unchanged.
- Put synthetic tests in `tests/test_*.py`. Run `python -m unittest discover -v` from the root. Run `python run.py 1` for a smoke test, replacing 1 with the affected bot number. Use `python research.py 1` for shared research changes. See [research and scoring](docs/RESEARCH.md) for what the simulations assume.

## Unslop the diff before review

- Read the diff line by line. Remove unrelated formatting, dead branches, speculative helpers and comments that repeat the code. Keep comments that explain a timing or accounting choice.
- Write for the teammate reviewing this PR. Use one term for each concept. Distinguish an order, a fill and a completed trade. Label estimated points and synthetic results.
- Replace vague claims with a checkable result. For example, "Two headlines for the same bar reach the bot in one call. See `test_news_is_available_just_before_tradable_bar`."
- Cut praise, filler and generic conclusions. Report the changed behavior, commands run, actual results and anything unverified. A passing test does not establish a trading edge.
