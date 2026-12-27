"""Test one strategy on practice prices and log the result, pass or fail.

Usage: python lab/run_trial.py trend SPY
       python lab/run_trial.py trend SPY QQQ IWM DIA
"""

import csv
import hashlib
import importlib.util
import sys
import tomllib
from datetime import date

import backtest
import stats
from backtest import PROJECT

STRATEGY_FOLDER = PROJECT / "lab" / "strategies"
LOG = PROJECT / "reports" / "trials.csv"
COLUMNS = ["date", "strategy", "version", "symbol", "stage", "yearly_return",
           "sharpe", "worst_fall", "trades", "t_stat", "bar", "verdict", "reasons"]


def load_strategy(name):
    """Return the strategy's code and a short fingerprint of its file."""
    found = list(STRATEGY_FOLDER.rglob(f"{name}.py"))
    if len(found) != 1:
        names = sorted(path.stem for path in STRATEGY_FOLDER.rglob("*.py"))
        raise SystemExit(f"No single strategy called {name}. Choose from: {names}")
    spec = importlib.util.spec_from_file_location(name, found[0])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    text = found[0].read_text(encoding="utf-8")
    return module, hashlib.sha256(text.encode()).hexdigest()[:8]


def data_reasons(symbol):
    """Return why this symbol's data can't support a pass, if it can't.

    Only ETFs can pass for now. See the rule for stock strategies in stage1.md.
    """
    with open(PROJECT / "config" / "universe.toml", "rb") as file:
        etfs = tomllib.load(file)["etfs"]
    return [] if symbol in etfs else ["stocks can't pass on this data"]


def read_log():
    if not LOG.exists():
        return []
    with open(LOG, newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def count_ideas(log, new_idea):
    """Count different ideas tried. Repeating the same test adds nothing."""
    ideas = {(row["strategy"], row["version"], row["symbol"]) for row in log}
    return len(ideas | {new_idea})


def test(name, symbol):
    """Run one test and return the row for the log."""
    strategy, version = load_strategy(name)
    prices = backtest.load_prices(symbol)
    backtest.check_no_peeking(strategy.signal, prices)
    days = backtest.run(
        prices, backtest.make_signal(strategy.signal, prices), backtest.load_costs()
    )

    returns = days["strategy"]
    trades = backtest.count_trades(days["position"])
    ideas = count_ideas(read_log(), (name, version, symbol))
    reasons = data_reasons(symbol) + stats.reasons_to_reject(days, trades, ideas)
    hold = days["market"]
    print(f"\n{name} on {symbol}        strategy   buy and hold")
    print(f"  Yearly return   {stats.yearly_return(returns):10.1%} {stats.yearly_return(hold):13.1%}")
    print(f"  Sharpe ratio    {stats.sharpe(returns):10.2f} {stats.sharpe(hold):13.2f}")
    print(f"  Worst fall      {stats.worst_fall(returns):10.1%} {stats.worst_fall(hold):13.1%}")
    print(f"  Trades          {trades:10}")
    t_stat = stats.skill(returns, hold)[1]
    return {
        "date": date.today().isoformat(),
        "strategy": name,
        "version": version,
        "symbol": symbol,
        "stage": "practice",
        "yearly_return": f"{stats.yearly_return(returns):.4f}",
        "sharpe": f"{stats.sharpe(returns):.2f}",
        "worst_fall": f"{stats.worst_fall(returns):.4f}",
        "trades": trades,
        "t_stat": f"{t_stat:.2f}",
        "bar": f"{stats.luck_bar(ideas):.2f}",
        "verdict": "REJECTED" if reasons else "READY FOR EXAM",
        "reasons": "; ".join(reasons),
    }


def write_log(row):
    is_new = not LOG.exists()
    LOG.parent.mkdir(exist_ok=True)
    with open(LOG, "a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, COLUMNS)
        if is_new:
            writer.writeheader()
        writer.writerow(row)


def main():
    if len(sys.argv) < 3:
        raise SystemExit("Usage: python lab/run_trial.py trend SPY")
    for symbol in sys.argv[2:]:
        row = test(sys.argv[1], symbol.upper())
        write_log(row)
        print(f"  {row['verdict']}: {row['reasons'] or 'passed every gate'}")
    print("\nLogged to reports/trials.csv")


if __name__ == "__main__":
    main()
