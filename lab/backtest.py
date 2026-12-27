"""Turn a strategy's signals into daily returns, with costs.

A signal is a number for each day, decided after that day's close:
    1 = fully invested, 0 = cash, -1 = fully short
The trade happens at the NEXT day's open, so a test can't use today's news to
buy at today's price.
"""

import tomllib
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT = Path(__file__).resolve().parent.parent
PRACTICE_STARTS = "2005-01-01"
EXAM_STARTS = "2016-01-01"
TRADING_DAYS = 252
PEEKING_CHECKS = 250  # dates on which later prices are hidden


def load_prices(symbol):
    """Read saved practice prices, refusing anything from the exam period."""
    prices = pd.read_csv(PROJECT / "data" / f"{symbol}.csv", index_col="Date")
    if prices.index.max() >= EXAM_STARTS:
        raise ValueError(f"{symbol} contains exam prices")
    return prices


def load_costs():
    with open(PROJECT / "config" / "costs.toml", "rb") as file:
        return tomllib.load(file)


def check_signal(signal, prices):
    """Stop the test if a signal is incomplete or uses borrowed money."""
    if not signal.index.equals(prices.index) or signal.isna().any():
        raise ValueError("the signal needs one number for every day")
    if signal.abs().max() > 1:
        raise ValueError("the signal must stay between -1 and 1")


def make_signal(strategy, prices):
    """Run a strategy on a copy, so it can't change the real prices."""
    return strategy(prices.copy())


def check_no_peeking(strategy, prices):
    """Stop the test if a signal changes once later prices are hidden.

    This tries many dates, because a strategy that only peeks now and then
    gives itself away on only some of them.
    """
    full = make_signal(strategy, prices)
    first = len(prices) // 10
    for days in np.linspace(first, len(prices) - 1, PEEKING_CHECKS).astype(int):
        hidden = make_signal(strategy, prices.iloc[:days])
        if not hidden.equals(full.iloc[:days]):
            raise ValueError("the strategy looks at future prices")


def run(prices, signal, costs):
    """Return each day's position and returns, from one open to the next."""
    check_signal(signal, prices)
    position = signal.shift(1).fillna(0.0)
    market = prices["Open"].shift(-1) / prices["Open"] - 1

    days = pd.DataFrame({"position": position, "market": market})
    days = days.loc[PRACTICE_STARTS:].iloc[:-1]  # the last day has no next open

    traded = days["position"].diff().fillna(days["position"]).abs()
    borrowed = days["position"].clip(upper=0).abs()
    days["strategy"] = (
        days["position"] * days["market"]
        - traded * costs["trade"]
        - borrowed * costs["borrow_year"] / TRADING_DAYS
    )
    return days


def count_trades(position):
    """Count positions opened, including flips between long and short."""
    side = position.apply(lambda size: (size > 0) - (size < 0))
    return int(((side != side.shift(fill_value=0)) & (side != 0)).sum())
