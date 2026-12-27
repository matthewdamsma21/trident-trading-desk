"""Try to break a strategy that has already passed the judge.

Each test changes one thing and scores the strategy again. A real edge should
get weaker, not vanish. These tests can only reject. They never pick a better
version of a strategy, so they don't count as new tries.
"""

import pandas as pd

import portfolio
import stats

STRESS_MARK = stats.pass_mark() / 2  # an edge may lose half its strength
NUDGE = 0.20  # how far each setting is moved, up and down
OLD_COSTS = "old trading costs"  # a warning only, since the desk pays today's costs


def nearby(settings):
    """Return copies of the settings with one number moved up or down in each.

    The code picks these, so nobody can choose neighbours that look good.
    """
    changed = []
    for name, value in settings.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        step = abs(value) * NUDGE
        if isinstance(value, int):
            step = max(1, round(step))
        changed += [{**settings, name: value - step}, {**settings, name: value + step}]
    return changed


def best_sector(returns, holdings, us_market):
    """Return the sector that added the most beyond the US stock market."""
    return (returns.sub(us_market, axis=0) * holdings).sum().idxmax()


def old_costs(days, costs):
    """Return the cost of a trade on each day, using older, higher costs."""
    trade = pd.Series(costs["trade"], index=days, dtype=float)
    for step in reversed(costs["trade_history"]):
        trade[days <= step["until"]] = step["trade"]
    return trade


def run_all(strategy, settings, returns, us_market, cash, costs):
    """Return the weakest score from each stress test."""

    def order(sectors, chosen):
        return strategy(sectors.copy(), **chosen)

    def score(orders, sectors=returns, trade=costs["trade"]):
        days, _ = portfolio.compare(sectors, orders, us_market, cash, {"trade": trade})
        return stats.weakest_score(days)

    orders = order(returns, settings)
    _, holdings = portfolio.run(returns, orders, cash, costs)
    best = best_sector(returns, holdings, us_market)
    others = returns.drop(columns=best)

    scores = {
        "one more day of delay": score(orders.shift(1)),
        "double costs": score(orders, trade=2 * costs["trade"]),
        f"without {best}": score(order(others, settings), sectors=others),
        OLD_COSTS: score(orders, trade=old_costs(returns.index, costs)),
    }
    for chosen in nearby(settings):
        name = ", ".join(f"{key}={value}" for key, value in chosen.items())
        scores[f"settings {name}"] = score(order(returns, chosen))
    return scores


def reasons_to_reject(scores):
    """Return every stress test the strategy failed. An empty list is a pass."""
    return [f"{name}: score {score:.2f} is below {STRESS_MARK:.2f}"
            for name, score in scores.items()
            if name != OLD_COSTS and not score >= STRESS_MARK]


def warnings(scores):
    """Return a note for the person approving, if old costs erase the gain."""
    if scores[OLD_COSTS] > 0:
        return []
    return [f"no gain left at {OLD_COSTS}: score {scores[OLD_COSTS]:.2f}"]
