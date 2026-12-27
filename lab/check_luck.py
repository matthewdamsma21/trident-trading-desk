"""Prove that the gates reject luck and still let a real edge through.

Usage: python lab/check_luck.py

It tests 1,000 random strategies on SPY, then one that is allowed to cheat by
peeking at some of tomorrow's moves. The random ones should all be rejected,
and the cheat should pass.
"""

import numpy as np
import pandas as pd

import backtest
import stats

IDEAS = 1000


def score(prices, signal, costs):
    days = backtest.run(prices, signal, costs)
    trades = backtest.count_trades(days["position"])
    t_stat = stats.skill(days["strategy"], days["market"])[1]
    return t_stat, stats.reasons_to_reject(days, trades, ideas_tried=1)


def main():
    rng = np.random.default_rng(2026)
    prices = backtest.load_prices("SPY")
    free = {"trade": 0.0, "borrow_year": 0.0}  # no costs, to give luck its best chance

    scores, passed = [], 0
    for _ in range(IDEAS):
        switch = rng.random(len(prices)) < 0.1  # change position every ~10 days
        signal = pd.Series(np.cumsum(switch) % 2, index=prices.index, dtype=float)
        t_stat, reasons = score(prices, signal, free)
        scores.append(t_stat)
        passed += not reasons
    print(f"Random strategies tested:        {IDEAS}")
    print(f"Looked good (t-stat above 2):    {sum(t > 2 for t in scores)}")
    print(f"Best random t-stat:              {max(scores):.2f}")
    print(f"Pass mark:                       {stats.pass_mark():.2f}")
    print(f"Passed every gate:               {passed}")

    # A signal on day t earns the move from open t+1 to open t+2.
    future = prices["Open"].shift(-2) / prices["Open"].shift(-1) - 1
    guess = rng.random(len(prices)) < 0.5
    told = rng.random(len(prices)) < 0.2  # sees the answer 1 day in 5
    cheat = pd.Series(np.where(told, future > 0, guess), index=prices.index, dtype=float)
    t_stat, reasons = score(prices, cheat, free)
    print(f"Cheating strategy:               t-stat {t_stat:.2f}, "
          f"{'rejected' if reasons else 'passed'}")

    if passed or reasons:
        raise SystemExit("\nCHECK FAILED")
    print("\nCHECK PASSED")


if __name__ == "__main__":
    main()
