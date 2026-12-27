"""Test a strategy that spreads money across many sectors.

A strategy gives one row of orders a day, decided after that day's close:
    a filled row = the share of the account to put in each sector
    a blank row  = leave everything alone

The sectors are the 38 narrow ones in the Kenneth French library, which calls them
industries. Its data has daily returns but no opening prices. So each order trades
at the NEXT day's close, and starts earning the day after that.
"""

import numpy as np
import pandas as pd

MAX_POSITION = 0.20  # of the account in any one sector
MAX_INVESTED = 1.00  # of the account in total, so no borrowed money
ROUNDING = 1e-9


def check_orders(orders, returns):
    """Stop the test if an order is unclear or breaks a position limit."""
    if not (orders.index.equals(returns.index) and orders.columns.equals(returns.columns)):
        raise ValueError("orders need the same days and sectors as the returns")
    blank = orders.isna()
    if (blank.any(axis=1) & ~blank.all(axis=1)).any():
        raise ValueError("a row of orders must be all filled or all blank")
    if (orders < 0).any(axis=None):
        raise ValueError("orders can't sell short")
    if (orders > MAX_POSITION + ROUNDING).any(axis=None):
        raise ValueError(f"no sector can be more than {MAX_POSITION:.0%} of the account")
    if (orders.sum(axis=1) > MAX_INVESTED + ROUNDING).any():
        raise ValueError("orders can't use borrowed money")


def run(returns, orders, costs):
    """Return the account's daily returns, and what it held during each day."""
    check_orders(orders, returns)
    moves = returns.to_numpy()
    trades = orders.shift(1).to_numpy()  # each order trades at the next close
    held = np.zeros(len(returns.columns))
    daily, holdings = [], []

    for today, move in enumerate(moves):
        holdings.append(held)
        missing = (held > 0) & np.isnan(move)
        if missing.any():
            name = returns.columns[missing][0]
            raise ValueError(f"{name} has no return on {returns.index[today]}")

        # Holdings grow at different speeds, so their shares drift.
        worth = held * (1 + np.where(held > 0, move, 0.0))
        growth = 1 + (worth - held).sum()
        held = worth / growth

        cost = 0.0
        if not np.isnan(trades[today]).any():
            cost = np.abs(trades[today] - held).sum() * costs["trade"]
            held = trades[today]
        daily.append(growth * (1 - cost) - 1)

    return (
        pd.Series(daily, index=returns.index, name="strategy"),
        pd.DataFrame(holdings, index=returns.index, columns=returns.columns),
    )


def equal_mix(returns):
    """Return orders that split the account equally between all sectors.

    It is reset on the first trading day of each month. Sectors with no data
    that day are left out.
    """
    available = returns.notna()
    orders = available.div(available.sum(axis=1), axis=0)
    month = returns.index.str[:7]  # "2005-01" from "2005-01-28"
    first_day = month != np.roll(month, 1)
    first_day[0] = True
    return orders.where(pd.Series(first_day, index=returns.index), axis=0)


def compare(returns, orders, us_market, costs):
    """Run a strategy beside the two things it must beat.

    The equal mix waits a day and pays costs, just like the strategy. The US
    stock market is free to own here, which makes it slightly harder to beat.
    """
    if not us_market.index.equals(returns.index) or us_market.isna().any():
        raise ValueError("the US stock market needs a return for every day")
    strategy, holdings = run(returns, orders, costs)
    mix, _ = run(returns, equal_mix(returns), costs)
    days = pd.DataFrame({"strategy": strategy, "us_market": us_market, "equal_mix": mix})
    return days, holdings


def count_trades(holdings):
    """Count positions opened. Resizing one that is already open adds nothing."""
    owned = holdings > 0
    return int((owned & ~owned.shift(fill_value=False)).sum().sum())
