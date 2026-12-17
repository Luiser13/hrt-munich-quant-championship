# Day 00 · Practice charts

Compare hourly and daily aluminium closes, then explore news by category, publication time and strength. Everything runs offline with Python 3.11+ and a browser.

1. Create `days/day-00/private/` and place your own `prices_hourly.csv`, `prices_daily.csv` and `news.csv` directly inside it.
2. From the repository root, run `python days/day-00/charts.py`.
3. Open `days/day-00/private/charts.html` in your browser. Run the command again when the CSVs change.

Both price charts use the same scale. The range ends on the last trading day in the data. The hourly chart uses the end of each bar and the daily chart uses the session close.

News counts cover all headlines. The timing view groups them by publication window. The mixed sentiment comparison groups them by `tradable_from_bar` and counts each hour with news once. Headlines outside the available price history are excluded from that comparison.

Keep the generated page private. It contains the price history and news summaries. Git ignores the entire `private/` folder.
