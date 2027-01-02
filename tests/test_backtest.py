"""Check the backtester against answers worked out by hand.

Usage: python -m unittest discover tests
"""

import sys
import unittest
from pathlib import Path
from statistics import NormalDist

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lab"))
import backtest
import run_trial
import stats

FREE = {"trade": 0.0, "borrow_year": 0.0}


def make_prices(opens):
    days = pd.date_range("2005-01-03", periods=len(opens)).strftime("%Y-%m-%d")
    return pd.DataFrame({"Open": opens, "Close": opens}, index=days, dtype=float)


def make_signal(prices, values):
    return pd.Series(values, index=prices.index, dtype=float)


class Backtesting(unittest.TestCase):
    def setUp(self):
        self.prices = make_prices([100, 110, 121, 121])  # up 10%, up 10%, flat

    def returns(self, values, costs=FREE):
        days = backtest.run(self.prices, make_signal(self.prices, values), costs)
        return days["strategy"].round(10).tolist()

    def test_trades_on_the_next_open(self):
        # Decided on day 1, bought on day 2, so day 1's gain is missed.
        self.assertEqual(self.returns([1, 1, 1, 1]), [0, 0.1, 0])

    def test_short_loses_when_price_rises(self):
        self.assertEqual(self.returns([-1, 0, 0, 0]), [0, -0.1, 0])

    def test_costs_are_charged_going_in_and_out(self):
        costs = {"trade": 0.001, "borrow_year": 0.0}
        self.assertEqual(self.returns([1, 0, 0, 0], costs), [0, 0.099, -0.001])

    def test_borrowing_is_charged_only_when_short(self):
        costs = {"trade": 0.0, "borrow_year": 0.252}  # 0.1% a day
        self.assertEqual(self.returns([-1, 1, 0, 0], costs), [0, -0.101, 0])

    def test_borrowed_money_is_refused(self):
        with self.assertRaises(ValueError):
            self.returns([2, 0, 0, 0])

    def test_blank_signal_is_refused(self):
        with self.assertRaises(ValueError):
            self.returns([1, None, 0, 0])

    def test_trade_count_includes_flips(self):
        position = pd.Series([0, 1, 1, -1, 0, 1])
        self.assertEqual(backtest.count_trades(position), 3)


class Peeking(unittest.TestCase):
    prices = make_prices(100 + np.sin(np.arange(300)))

    def test_honest_signal_is_allowed(self):
        backtest.check_no_peeking(
            lambda p: (p["Close"] > p["Close"].shift(1)).astype(float), self.prices)

    def test_tomorrows_price_is_caught(self):
        with self.assertRaises(ValueError):
            backtest.check_no_peeking(
                lambda p: (p["Close"].shift(-1) > p["Close"]).astype(float), self.prices)

    def test_rare_peeking_is_caught(self):
        # This one cheats on only a few days, so it is easy to miss.
        with self.assertRaises(ValueError):
            backtest.check_no_peeking(
                lambda p: (p["Close"].shift(-1) / p["Close"] > 1.009).astype(float),
                self.prices)

    def test_strategy_cannot_change_the_prices(self):
        prices = self.prices.copy()

        def tamper(p):
            p["Open"] = 1.0
            return p["Close"] * 0.0

        backtest.make_signal(tamper, prices)
        self.assertTrue(prices.equals(self.prices))

    def test_whole_history_average_is_caught(self):
        with self.assertRaises(ValueError):
            backtest.check_no_peeking(
                lambda p: p["Close"] / p["Close"].sum(), self.prices)


class Scoring(unittest.TestCase):
    def test_worst_fall(self):
        self.assertAlmostEqual(stats.worst_fall(pd.Series([0.1, -0.5, 0.2])), -0.5)
        self.assertAlmostEqual(stats.worst_fall(pd.Series([-0.2, 0.1])), -0.2)

    def test_pass_mark(self):
        self.assertAlmostEqual(stats.pass_mark(), 3.72, places=2)

    def test_luck_rarely_wins_over_a_lifetime(self):
        one_try = 1 - NormalDist().cdf(stats.pass_mark())
        any_try = 1 - (1 - one_try) ** stats.LIFETIME_TRIES
        self.assertLessEqual(any_try, 0.05)
        self.assertGreater(any_try, 0.045)  # and no stricter than intended

    def test_owning_half_the_market_is_not_skill(self):
        market = np.random.default_rng(1).normal(0.001, 0.01, 1000)
        gain, t_stat = stats.skill(market / 2, market)
        self.assertAlmostEqual(gain, 0)
        self.assertEqual(t_stat, 0)

    def test_known_gain_is_measured(self):
        rng = np.random.default_rng(1)
        market = rng.normal(0, 0.01, 5000)
        gain, t_stat = stats.skill(market + 0.001 + rng.normal(0, 0.005, 5000), market)
        self.assertAlmostEqual(gain, 0.252, delta=0.05)
        self.assertGreater(t_stat, 10)


class PassingRules(unittest.TestCase):
    def test_single_stocks_cannot_pass(self):
        self.assertEqual(run_trial.data_reasons("SPY"), [])
        self.assertEqual(len(run_trial.data_reasons("AAPL")), 1)
        self.assertEqual(len(run_trial.data_reasons("UNKNOWN")), 1)

    def test_each_gate_can_reject(self):
        market = pd.Series(np.random.default_rng(1).normal(0.0003, 0.01, 2000))
        noise = pd.Series(np.random.default_rng(2).normal(0, 0.002, 2000))

        def reasons(strategy, trades=100, ideas=1):
            days = pd.DataFrame({"strategy": strategy, "market": market})
            return " ".join(stats.reasons_to_reject(days, trades, ideas))

        good = market + 0.001 + noise
        self.assertEqual(reasons(good), "")
        self.assertIn("only 99 trades", reasons(good, trades=99))
        self.assertIn("t-stat", reasons(market + noise))
        self.assertIn("Sharpe", reasons(market - 0.001 + noise))
        early_only = market + noise + np.where(np.arange(2000) < 1000, 0.003, -0.001)
        self.assertEqual(reasons(early_only), "no gain over buy and hold in the second half")

    def test_every_yardstick_must_be_beaten(self):
        # The equal mix beats the market here, and the strategy only copies it.
        market = pd.Series(np.random.default_rng(1).normal(0.0003, 0.01, 2000))
        noise = np.random.default_rng(2).normal(0, 0.002, (2, 2000))
        equal_mix = market + 0.001 + noise[0]
        days = pd.DataFrame({"strategy": equal_mix + noise[1], "us_market": market})
        self.assertEqual(stats.reasons_to_reject(days, 100, 1), [])
        days["equal_mix"] = equal_mix
        reasons = " ".join(stats.reasons_to_reject(days, 100, 1))
        self.assertIn("against an equal mix of all sectors", reasons)
        self.assertNotIn("the US stock market", reasons)

    def test_a_blend_of_the_yardsticks_is_rejected(self):
        # Mixing two bumpy yardsticks is smoother than either, but isn't skill.
        rng = np.random.default_rng(5)
        market = pd.Series(rng.normal(0.0005, 0.01, 20000))
        equal_mix = pd.Series(rng.normal(0.0005, 0.01, 20000))
        blend = (market + equal_mix) / 2 + rng.normal(0, 0.0005, 20000)
        days = pd.DataFrame(
            {"strategy": blend, "us_market": market, "equal_mix": equal_mix})
        reasons = stats.reasons_to_reject(days, 100, 1)
        self.assertEqual(len(reasons), 1)
        self.assertIn("against all yardsticks together", reasons[0])

    def test_scoring_without_a_yardstick_is_refused(self):
        with self.assertRaisesRegex(ValueError, "nothing to compare"):
            stats.reasons_to_reject(pd.DataFrame({"strategy": [0.1, 0.2]}), 100, 1)

    def test_nothing_passes_after_the_last_try(self):
        market = pd.Series(np.random.default_rng(1).normal(0.0003, 0.01, 2000))
        noise = np.random.default_rng(2).normal(0, 0.002, 2000)
        days = pd.DataFrame({"strategy": market + 0.001 + noise, "market": market})
        self.assertEqual(stats.reasons_to_reject(days, 100, 500), [])
        self.assertEqual(stats.reasons_to_reject(days, 100, 501),
                         ["all 500 tries are used up"])


class Logging(unittest.TestCase):
    def test_repeats_do_not_count_as_new_ideas(self):
        log = [{"strategy": "trend", "version": "a", "symbol": "SPY"}] * 2
        self.assertEqual(run_trial.count_ideas(log, ("trend", "a", "SPY")), 1)
        self.assertEqual(run_trial.count_ideas(log, ("trend", "b", "SPY")), 2)


if __name__ == "__main__":
    unittest.main()
