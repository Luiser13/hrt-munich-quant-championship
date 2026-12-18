"""Short operator output. Keep results in the local terminal."""


def metrics(row):
    if "error" in row:
        return f"Skipped. {row['error']}"
    sharpe = "n/a" if row["sharpe"] is None else f"{row['sharpe']:.2f}"
    return (f"PnL {row['pnl']:+,.2f} USD | return {row['total_return']:+.3%} | "
            f"Sharpe {sharpe} | drawdown {row['max_drawdown']:.3%} | {row['trades']} trades")


def show_rows(rows):
    for row in rows:
        print(f"{row['user']:8} {row.get('commit', '')[:10]:10} {metrics(row)}")
