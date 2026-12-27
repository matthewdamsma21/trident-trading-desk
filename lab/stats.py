"""Score a strategy, and work out how high the bar for luck should be."""

import math
from statistics import NormalDist

import numpy as np

TRADING_DAYS = 252
LOWEST_BAR = 3.0
MIN_TRADES = 100


def yearly_return(returns):
    return (1 + returns).prod() ** (TRADING_DAYS / len(returns)) - 1


def sharpe(returns):
    """Return for each unit of bumpiness, per year."""
    spread = returns.std()
    return 0.0 if spread == 0 else returns.mean() / spread * math.sqrt(TRADING_DAYS)


def worst_fall(returns):
    """The biggest drop from a high point, as a negative number."""
    money = (1 + returns).cumprod()
    peak = money.cummax().clip(lower=1.0)
    return (money / peak - 1).min()


def skill(strategy, market, lags=5):
    """Return (yearly gain, t-statistic) beyond simply owning the market.

    A strategy that is long half the time earns about half the market's gain
    with no skill at all. This fits a line to remove that part and tests what
    is left. `lags` allows for results on nearby days being related
    (Newey-West).
    """
    y = np.asarray(strategy, dtype=float)
    x = np.column_stack([np.ones(len(y)), np.asarray(market, dtype=float)])
    inverse = np.linalg.inv(x.T @ x)
    line = inverse @ x.T @ y
    errors = x * (y - x @ line)[:, None]

    spread = errors.T @ errors
    for lag in range(1, lags + 1):
        weight = 1 - lag / (lags + 1)
        related = errors[lag:].T @ errors[:-lag]
        spread += weight * (related + related.T)
    variance = (inverse @ spread @ inverse)[0, 0]

    if variance < 1e-20:  # it never differed from the market or cash
        return 0.0, 0.0
    return line[0] * TRADING_DAYS, line[0] / math.sqrt(variance)


def luck_bar(ideas_tried):
    """The t-statistic needed to pass. It rises as more ideas are tried.

    This is the best score you'd expect from that many worthless ideas, and
    never less than 3.
    """
    if ideas_tried < 2:
        return LOWEST_BAR
    normal = NormalDist()
    euler = 0.5772156649
    best_fake = (1 - euler) * normal.inv_cdf(1 - 1 / ideas_tried) + (
        euler * normal.inv_cdf(1 - 1 / (ideas_tried * math.e))
    )
    return max(LOWEST_BAR, best_fake)


def reasons_to_reject(days, trades, ideas_tried):
    """Return every gate the strategy failed. An empty list is a pass."""
    reasons = []
    bar = luck_bar(ideas_tried)
    gain, t_stat = skill(days["strategy"], days["market"])
    if t_stat < bar:
        reasons.append(f"t-stat {t_stat:.2f} is below {bar:.2f}")
    if trades < MIN_TRADES:
        reasons.append(f"only {trades} trades")
    if sharpe(days["strategy"]) <= sharpe(days["market"]):
        reasons.append("Sharpe is no better than buy and hold")
    middle = len(days) // 2
    for name, half in (("first", days[:middle]), ("second", days[middle:])):
        if skill(half["strategy"], half["market"])[0] <= 0:
            reasons.append(f"no gain in the {name} half")
    return reasons
