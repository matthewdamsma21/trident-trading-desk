"""Score a strategy, and set the mark it must reach to rule out luck."""

import math
from statistics import NormalDist

import numpy as np

TRADING_DAYS = 252
LIFETIME_TRIES = 500  # every idea and setting ever tested uses one
FALSE_PASS_CHANCE = 0.05  # across the whole lifetime, not for each try
MIN_TRADES = 100

# What a strategy must beat. It has to beat every one it is given.
YARDSTICKS = {
    "market": "buy and hold",  # for tests on a single ETF
    "us_market": "the US stock market",
    "equal_mix": "an equal mix of all sectors",
}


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
    is left. `market` can also be a table, to remove several yardsticks at once.
    `lags` allows for results on nearby days being related (Newey-West).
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


def pass_mark():
    """The t-statistic an idea needs to pass, the same for every idea.

    The chance of being fooled is shared equally across a lifetime of tries,
    so even after the last one, the chance that luck has passed any worthless
    idea stays near 5%.
    """
    return NormalDist().inv_cdf(1 - FALSE_PASS_CHANCE / LIFETIME_TRIES)


def reasons_to_reject(days, trades, ideas_tried):
    """Return every gate the strategy failed. An empty list is a pass."""
    reasons = []
    if ideas_tried > LIFETIME_TRIES:
        reasons.append(f"all {LIFETIME_TRIES} tries are used up")
    if trades < MIN_TRADES:
        reasons.append(f"only {trades} trades")

    yardsticks = [name for name in YARDSTICKS if name in days]
    if not yardsticks:
        raise ValueError("there is nothing to compare the strategy with")
    for name in yardsticks:
        reasons += reasons_against(days["strategy"], days[name], YARDSTICKS[name])
    if len(yardsticks) > 1:  # a blend of them isn't skill either
        t_stat = skill(days["strategy"], days[yardsticks])[1]
        if t_stat < pass_mark():
            reasons.append(f"t-stat {t_stat:.2f} against all yardsticks together "
                           f"is below {pass_mark():.2f}")
    return reasons


def weakest_score(days):
    """Return the lowest t-statistic against any yardstick, or all together."""
    yardsticks = [name for name in YARDSTICKS if name in days]
    return min(skill(days["strategy"], days[names])[1]
               for names in [*yardsticks, yardsticks])


def reasons_against(strategy, yardstick, label):
    """Return every way the strategy failed to beat one yardstick."""
    reasons = []
    bar = pass_mark()
    t_stat = skill(strategy, yardstick)[1]
    if t_stat < bar:
        reasons.append(f"t-stat {t_stat:.2f} against {label} is below {bar:.2f}")
    if sharpe(strategy) <= sharpe(yardstick):
        reasons.append(f"Sharpe is no better than {label}")
    middle = len(strategy) // 2
    for name, half in (("first", slice(None, middle)), ("second", slice(middle, None))):
        if skill(strategy[half], yardstick[half])[0] <= 0:
            reasons.append(f"no gain over {label} in the {name} half")
    return reasons
