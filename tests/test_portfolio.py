"""Check the portfolio backtester against answers worked out by hand.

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

FREE = {"trade": 0.0}
COSTLY = {"trade": 0.001}
HOLD = [None, None]  # a blank row: leave everything alone


def cash_at(rate, table):
    return pd.Series(rate, index=table.index, dtype=float)


def make_table(rows):
    days = pd.date_range("2005-01-03", periods=len(rows)).strftime("%Y-%m-%d")
    return pd.DataFrame(rows, index=days, columns=["Food", "Steel"], dtype=float)


class Portfolio(unittest.TestCase):
    # Food gains 10% every day and Steel never moves.
    returns = make_table([[0.1, 0.0]] * 4)

    def results(self, orders, costs=FREE, cash=0.0):
        daily, _ = portfolio.run(
            self.returns, make_table(orders), cash_at(cash, self.returns), costs)
        return daily.tolist()

    def check(self, orders, answers, costs=FREE, cash=0.0):
        np.testing.assert_allclose(self.results(orders, costs, cash), answers, atol=1e-12)

    def test_earns_from_two_days_after_the_decision(self):
        # Decided on day 1, bought at day 2's close, so day 3 is the first gain.
        # $20 of $100 grows by $2 on day 3, then by $2.20 on day 4.
        self.check([[0.2, 0], HOLD, HOLD, HOLD], [0, 0, 2 / 100, 2.2 / 102])

    def test_buying_is_charged(self):
        self.check([[0.2, 0], HOLD, HOLD, HOLD],
                   [0, -0.0002, 2 / 100, 2.2 / 102], COSTLY)

    def test_trimming_back_to_target_is_charged(self):
        # On day 3, Food has grown to $22 of $102, so $1.60 is sold.
        self.check([[0.2, 0], [0.2, 0], HOLD, HOLD],
                   [0, -0.0002, 1.02 * (1 - 0.001 * 1.6 / 102) - 1, 0.02], COSTLY)

    def test_switching_pays_for_both_sides(self):
        # Sells $22 of Food and buys $20.40 of Steel, out of $102.
        self.check([[0.2, 0], [0, 0.2], HOLD, HOLD],
                   [0, -0.0002, 1.02 * (1 - 0.001 * 42.4 / 102) - 1, 0], COSTLY)

    def test_spare_cash_earns_interest(self):
        # Cash pays 1% a day. After buying $20 of Food at day 2's close, $80 of
        # every $100 is still in cash.
        daily = self.results([[0.2, 0], HOLD, HOLD, HOLD], cash=0.01)
        np.testing.assert_allclose(daily[:3], [0.01, 0.01, 0.02 + 0.008], atol=1e-12)

    def test_missing_cash_rate_is_refused(self):
        cash = cash_at(0.01, self.returns)
        cash.iloc[1] = None
        with self.assertRaisesRegex(ValueError, "cash rate"):
            portfolio.run(self.returns, self.returns * 0, cash, FREE)

    def test_missing_price_while_holding_is_refused(self):
        returns = self.returns.copy()
        returns.iloc[3, 0] = None
        orders = make_table([[0.2, 0], HOLD, HOLD, HOLD])
        with self.assertRaisesRegex(ValueError, "Food has no return"):
            portfolio.run(returns, orders, cash_at(0, returns), FREE)

    def test_missing_price_is_fine_when_not_held(self):
        returns = self.returns.copy()
        returns["Steel"] = None
        orders = make_table([[0.2, 0], HOLD, HOLD, HOLD])
        daily, _ = portfolio.run(
            returns.astype(float), orders, cash_at(0, returns), FREE)
        self.assertAlmostEqual(daily.iloc[2], 0.02)

    def test_bad_orders_are_refused(self):
        for bad, words in (([0.21, 0], "20%"), ([-0.1, 0], "short"),
                           ([0.1, None], "blank")):
            with self.subTest(bad), self.assertRaisesRegex(ValueError, words):
                self.results([bad, HOLD, HOLD, HOLD])

    def test_borrowing_is_refused(self):
        wide = pd.DataFrame(0.0, index=self.returns.index, columns=list("ABCDEF"))
        with self.assertRaisesRegex(ValueError, "borrow"):
            portfolio.run(wide, wide + 0.18, cash_at(0, wide), FREE)  # six at 18% is 108%

    def test_trade_count(self):
        # Buys Food, trims it, then switches to Steel: two positions opened.
        _, holdings = portfolio.run(
            self.returns, make_table([[0.2, 0], [0, 0.2], HOLD, HOLD]),
            cash_at(0, self.returns), FREE)
        self.assertEqual(portfolio.count_trades(holdings), 2)

    def test_peeking_is_caught(self):
        rng = np.random.default_rng(1)
        returns = make_table(rng.normal(0, 0.01, (300, 2)))
        backtest.check_no_peeking(lambda r: (r > 0) * 0.2, returns)
        with self.assertRaises(ValueError):
            backtest.check_no_peeking(lambda r: (r.shift(-1) > 0) * 0.2, returns)


class Yardsticks(unittest.TestCase):
    def setUp(self):
        days = pd.date_range("2005-01-28", periods=6).strftime("%Y-%m-%d")
        self.returns = pd.DataFrame(0.01, index=days, columns=list("ABCDE"))
        self.market = pd.Series(0.02, index=days)
        self.cash = pd.Series(0.0, index=days)

    def test_equal_mix_is_ordered_once_a_month(self):
        # January 28 is the first day, and February 1 is the fifth.
        orders = portfolio.equal_mix(self.returns)
        self.assertEqual(orders.dropna().index.tolist(), ["2005-01-28", "2005-02-01"])
        self.assertEqual(orders.iloc[0].tolist(), [0.2] * 5)

    def test_equal_mix_skips_sectors_with_no_data(self):
        returns = self.returns.assign(F=0.01, G=np.nan)
        orders = portfolio.equal_mix(returns)
        self.assertAlmostEqual(orders.loc["2005-01-28", "F"], 1 / 6)
        self.assertEqual(orders.loc["2005-01-28", "G"], 0)

    def test_equal_mix_pays_costs_too(self):
        orders = self.returns * 0  # a strategy that stays in cash
        days, _ = portfolio.compare(
            self.returns, orders, self.market, self.cash, COSTLY)
        self.assertEqual(days["strategy"].tolist(), [0] * 6)
        self.assertEqual(days["us_market"].tolist(), [0.02] * 6)
        np.testing.assert_allclose(days["equal_mix"], [0, -0.001] + [0.01] * 4)

    def test_only_gains_above_cash_are_scored(self):
        # Staying in cash earns exactly the cash rate, so it scores zero.
        cash = self.cash + 0.005
        days, _ = portfolio.compare(
            self.returns, self.returns * 0, self.market, cash, FREE)
        np.testing.assert_allclose(days["strategy"], 0, atol=1e-12)
        np.testing.assert_allclose(days["us_market"], 0.015)
        np.testing.assert_allclose(days["equal_mix"], [0, 0] + [0.005] * 4, atol=1e-12)

    def test_calm_sectors_get_no_free_credit(self):
        # Sectors that move 70% as much as the market, with no skill at all.
        rng = np.random.default_rng(4)
        days = pd.date_range("1950-01-01", periods=20000).strftime("%Y-%m-%d")
        cash = pd.Series(0.0002, index=days)
        extra = pd.Series(rng.normal(0.0003, 0.01, 20000), index=days)
        sectors = pd.DataFrame({name: cash + 0.7 * extra for name in "ABCDE"})
        table, _ = portfolio.compare(
            sectors, portfolio.equal_mix(sectors), extra + cash, cash, FREE)
        gain, _ = stats.skill(table["strategy"], table["us_market"])
        self.assertAlmostEqual(gain, 0, places=3)

    def test_market_must_cover_the_same_days(self):
        for bad in (self.market.iloc[1:], self.market.where(self.market.index > "2005-01-29")):
            with self.subTest(len(bad)), self.assertRaisesRegex(ValueError, "US stock market"):
                portfolio.compare(
                    self.returns, self.returns * 0, bad, self.cash, FREE)

    def test_owning_every_sector_equally_is_rejected(self):
        rng = np.random.default_rng(3)
        days = pd.date_range("1990-01-01", periods=5000).strftime("%Y-%m-%d")
        market = pd.Series(rng.normal(0.0003, 0.01, 5000), index=days)
        # Every sector beats the market, so the mix looks brilliant against it.
        sectors = pd.DataFrame({name: market + rng.normal(0.0005, 0.005, 5000)
                                for name in "ABCDEFGH"})
        table, holdings = portfolio.compare(
            sectors, portfolio.equal_mix(sectors), market, cash_at(0, sectors), COSTLY)
        reasons = " ".join(stats.reasons_to_reject(table, 100, 1))
        self.assertIn("against an equal mix of all sectors", reasons)
        self.assertNotIn("the US stock market", reasons)


if __name__ == "__main__":
    unittest.main()
