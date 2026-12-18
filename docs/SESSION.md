# Competition day checklist

[View workflow](workflow.png) · [Edit in Excalidraw](workflow.excalidraw) · [Git steps](CONTRIBUTING.md) · [Bot rules](RESEARCH.md)

Use the site countdown. Replace `01` with today's day. **Freeze at 20:00. Choose by 05:00. Open at 00:00.**

Before Luis clicks Start, everyone pulls the same `main` commit. Agree on the [pass criteria](RESEARCH.md#selection) and have the [live dependencies](PRACTICE.md#before-a-session) ready.

## 1. Prepare · 60:00–55:00

- [ ] Luis runs `python scripts/prepare_day.py --day 01 --source "history.zip"`. A CSV folder also works.
- [ ] If a check fails, inspect the source, correct the issue and rerun. Keep the original download.
- [ ] Share only `days/day-01/private/research.zip` and its printed checksum with the team. This repo is public.
- [ ] Javi and Tommy verify the checksum and extract into [the day's folder](../days/day-01/README.md), next to its README. Open `charts/research.html` for charts and CSV links.

The ZIP contains the first 70% and charts. Luis has the next 20% in `private/backtest/` and the last 10% in `private/validation/` within the same day.

## 2. Build and rank · 55:00–20:00

- [ ] Each person runs `python scripts/start_bot.py --day 01 --user javi`. Use `luis`, `javi` or `tommaso`.
- [ ] Draft separately. Compare the pattern, expected edge, entry, exit and overlap.
- [ ] Edit only `days/day-01/bot.py`. Run `python scripts/check_bot.py --day 01`. [Push your branch and open a PR](CONTRIBUTING.md#submit).
- [ ] Review each other's PRs. Luis checks the submitted code and runs `python scripts/tournament.py --day 01 --fetch`. Omit `--fetch` for local branches.
- [ ] Check skipped branches and commit IDs. If nobody qualifies and time remains, revise on the same branches and repeat the comparison.
- [ ] At 20:00 Luis runs `python scripts/tournament.py --day 01 --freeze`. This locks the last comparison, including an empty ranking.

## 3. Validate · 20:00–05:00

- [ ] Luis runs `python scripts/validate.py --day 01 --seconds-left 1200`. Enter the actual seconds remaining on the site.
- [ ] Stop at the first pass. Check the winning commit against the PR. Merge only that PR with approval and green checks.
- [ ] No pass, no approval or out of time by 05:00? Stay flat. Skip deployment and go to recap.

## 4. Deploy · 05:00–00:00

- [ ] Luis switches to `main`, pulls with `git pull --ff-only origin main` and runs `python scripts/deploy.py --day 01` to verify the winning file offline.
- [ ] Create one bot in **My bots**. Launch `python scripts/deploy.py --day 01 --live` once. Enter its dedicated key at the hidden prompt. Wait for the first tick.

## 5. Live · About 17 minutes

- [ ] Let it cook. The frozen strategy runs on fresh ticks until close.

## 6. Recap · After close

- [ ] From clean `main`, run `python scripts/recap.py --day 01`. Record hypotheses, the decision and the result.
- [ ] Keep detailed results private. Send `recap.md` through a reviewed PR.
