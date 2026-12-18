# Munich Quant Championship 2026/27

Team workspace for the [muniQuant championship at TUM](https://muniquant.org/), sponsored by Hudson River Trading. Luis, Javi and Tommy build one bot each. Luis compares the three submissions and validates them in rank order. Only the first bot that passes can go live.

**[Session checklist](docs/SESSION.md)** · [Workflow diagram](docs/workflow.png) · [Editable Excalidraw](docs/workflow.excalidraw) · [Contribution guide](docs/CONTRIBUTING.md)

## Open your day

[Practice](days/day-00/README.md) · [01](days/day-01/README.md) · [02](days/day-02/README.md) · [03](days/day-03/README.md) · [04](days/day-04/README.md) · [05](days/day-05/README.md) · [06](days/day-06/README.md) · [07](days/day-07/README.md) · [08](days/day-08/README.md) · [09](days/day-09/README.md) · [10](days/day-10/README.md) · [11](days/day-11/README.md) · [12](days/day-12/README.md) · [13](days/day-13/README.md) · [14](days/day-14/README.md)

Extract the team ZIP inside the day's folder. Open `charts/research.html` for the charts and links to all three research CSVs.

## Architecture

```text
days/day-XX/     Practice (00) and 14 competition days (01–14, December 17–30)
  README.md      Start here. Includes commands for this day
  bot.py         One submitted strategy per branch, only the winner on main
  recap.md       Short public notes after close
  data/          Research CSVs for the first 70% · local
  charts/        Interactive price and news charts · local
  private/       Luis’s original history and research.zip · local
    backtest/    Next 20% of prices and news
    validation/  Final 10% of prices and news
    selection/   Comparison, frozen ranking and final decision
engine/          Data checks, charts, simulator, selection, scoring and live adapter
scripts/         Commands for each phase
templates/       Day guide, starter bot and recap
docs/            Countdown, workflow and guides
tests/           Synthetic data, temporary Git branches and simulated ticks
```

Run `python scripts/rehearse.py` from the repo root with Python 3.11+ and Git. It uses fictional prices and a temporary repository. See [practice](docs/PRACTICE.md) and [the bot contract](docs/RESEARCH.md).
