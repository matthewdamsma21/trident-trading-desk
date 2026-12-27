"""Check that each stress test catches the flaw it was built for.

Usage: python -m unittest discover tests
"""

import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lab"))
import backtest
import portfolio
import stats
import stress

DAYS = pd.bdate_range("1960-01-04", periods=5000).strftime("%Y-%m-%d")
NAMES = [f"S{number}" for number in range(10)]
COSTS = {"trade": 0.001, "trade_history": [{"until": "1975-12-31", "trade": 0.01}]}


def hold(returns, names, every=21):
    """Orders that split the account between the named sectors once a month."""
    row = [0.2 if name in names else 0.0 for name in returns.columns]
    orders = pd.DataFrame(np.nan, index=returns.index, columns=returns.columns)
    orders.iloc[::every] = row
    return orders


class StressTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(8)
        self.cash = pd.Series(0.0001, index=DAYS)
        self.market = self.cash + pd.Series(rng.normal(0.0002, 0.01, 5000), index=DAYS)
        noise = rng.normal(0, 0.005, (5000, 10))
        self.returns = pd.DataFrame(noise, DAYS, NAMES).add(self.market, axis=0)

    def failures(self, strategy, returns=None, **settings):
        returns = self.returns if returns is None else returns
        # Every example must pass the judge first, or it proves nothing here.
        days, _ = portfolio.compare(returns, strategy(returns, **settings),
                                    self.market, self.cash, COSTS)
        self.assertGreater(stats.weakest_score(days), stats.pass_mark())
        scores = stress.run_all(
            strategy, settings, returns, self.market, self.cash, COSTS)
        self.warnings = stress.warnings(scores)
        return stress.reasons_to_reject(scores)

    def test_steady_edge_survives(self):
        returns = self.returns.copy()
        returns[NAMES[:6]] += 0.0005
        self.assertEqual(self.failures(
            lambda r: hold(r, [n for n in NAMES[:6] if n in r][:5]), returns), [])
        self.assertEqual(self.warnings, [])

    def test_edge_that_lasts_one_day_is_caught(self):
        # Five sectors jump once a month, on the first day that an order can earn.
        returns = self.returns.copy()
        returns.iloc[2::21, :5] += 0.02

        def quick(r):
            orders = hold(r, NAMES[:5])
            orders.iloc[1::21] = 0.0  # sells again one day later
            return orders
        failed = self.failures(quick, returns)
        self.assertIn("one more day of delay", failed[0])

    def test_edge_from_one_sector_is_caught(self):
        returns = self.returns.copy()
        returns["S3"] += 0.002
        failed = self.failures(lambda r: hold(r, NAMES[:5]), returns)
        self.assertEqual(len(failed), 1)
        self.assertIn("without S3", failed[0])

    def test_edge_eaten_by_costs_is_caught(self):
        # Swaps the whole account every day, for a gain close to what that costs.
        returns = self.returns.copy()
        returns.iloc[0::2, :5] += 0.005
        returns.iloc[1::2, 5:] += 0.005

        def swap(r):
            orders = hold(r, NAMES[:5], every=2)
            orders.iloc[1::2] = [0.2 if n in NAMES[5:] else 0.0 for n in r.columns]
            return orders
        failed = " ".join(self.failures(swap, returns))
        self.assertIn("double costs", failed)
        self.assertNotIn("old trading costs", failed)
        self.assertIn("old trading costs", self.warnings[0])

    def test_lucky_setting_is_caught(self):
        returns = self.returns.copy()
        returns[NAMES[:5]] += 0.0007

        def fussy(r, days):  # only works at exactly 50
            return hold(r, NAMES[:5] if days == 50 else NAMES[5:])
        failed = self.failures(fussy, returns, days=50)
        self.assertEqual(len(failed), 2)
        self.assertIn("days=40", failed[0])
        self.assertIn("days=60", failed[1])


class Pieces(unittest.TestCase):
    def test_nearby_settings_are_chosen_by_code(self):
        self.assertEqual(stress.nearby({"days": 200, "top": 2}), [
            {"days": 160, "top": 2}, {"days": 240, "top": 2},
            {"days": 200, "top": 1}, {"days": 200, "top": 3}])
        self.assertEqual(stress.nearby({"share": 0.5}), [{"share": 0.4}, {"share": 0.6}])
        self.assertEqual(stress.nearby({"on": True, "kind": "trend"}), [])

    def test_best_sector_is_judged_against_the_market(self):
        # A gains the most, but only because the market did. B beat the market.
        returns = pd.DataFrame({"A": [0.10, 0.0], "B": [0.0, 0.05]})
        holdings = pd.DataFrame({"A": [0.2, 0.0], "B": [0.0, 0.2]})
        self.assertEqual(
            stress.best_sector(returns, holdings, pd.Series([0.10, 0.0])), "B")

    def test_old_costs_apply_only_to_old_years(self):
        days = pd.Index(["1975-12-31", "1976-01-02", "1990-12-31", "2001-01-02"])
        history = [{"until": "1975-12-31", "trade": 0.01},
                   {"until": "1990-12-31", "trade": 0.006}]
        costs = stress.old_costs(days, {"trade": 0.001, "trade_history": history})
        self.assertEqual(costs.tolist(), [0.01, 0.006, 0.006, 0.001])

    def test_saved_costs_only_fall_over_time(self):
        costs = backtest.load_costs()
        history = [step["trade"] for step in costs["trade_history"]] + [costs["trade"]]
        ends = [step["until"] for step in costs["trade_history"]]
        self.assertEqual(history, sorted(history, reverse=True))
        self.assertEqual(ends, sorted(ends))

    def test_costs_can_change_by_day(self):
        returns = pd.DataFrame(0.0, index=DAYS[:4], columns=["A"])
        orders = pd.DataFrame([[0.2], [0.0], [0.2], [0.2]], DAYS[:4], ["A"])
        cash = pd.Series(0.0, index=DAYS[:4])
        costs = {"trade": pd.Series([0, 0.01, 0.001, 0], index=DAYS[:4])}
        daily, _ = portfolio.run(returns, orders, cash, costs)
        np.testing.assert_allclose(daily, [0, -0.002, -0.0002, 0], atol=1e-12)


if __name__ == "__main__":
    unittest.main()
