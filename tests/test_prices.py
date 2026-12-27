"""Break the price checks on purpose, to prove that they catch mistakes.

Usage: python -m unittest discover tests
"""

import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lab"))
from check_prices import check_saved, compare_days, compare_months, compare_overview
from prices import adjust_for_dividends, find_big_moves, find_problems, not_saved_yet


def good_prices():
    """Three ordinary days of made-up prices."""
    return pd.DataFrame(
        {
            "Open": [10.0, 11.0, 12.0],
            "High": [11.0, 12.0, 13.0],
            "Low": [9.0, 10.0, 11.0],
            "Close": [10.0, 11.0, 12.0],
            "Volume": [100, 100, 100],
            "RawClose": [20.0, 22.0, 24.0],
        },
        index=pd.Index(["2015-01-29", "2015-01-30", "2015-02-27"], name="Date"),
    )


class PriceProblems(unittest.TestCase):
    def assert_caught(self, prices, message):
        self.assertIn(message, find_problems(prices))

    def test_good_prices_pass(self):
        self.assertEqual(find_problems(good_prices()), [])

    def test_missing_value(self):
        prices = good_prices()
        prices.loc["2015-01-30", "Close"] = None
        self.assert_caught(prices, "some values are missing")

    def test_repeated_date(self):
        prices = good_prices()
        prices = pd.concat([prices, prices.tail(1)])
        self.assert_caught(prices, "some dates appear twice")

    def test_dates_out_of_order(self):
        self.assert_caught(good_prices().iloc[::-1], "dates are out of order")

    def test_negative_price(self):
        prices = good_prices()
        prices.loc["2015-01-30", "Open"] = -1.0
        self.assert_caught(prices, "some prices are zero or negative")

    def test_high_below_low(self):
        prices = good_prices()
        prices.loc["2015-01-30", "High"] = 5.0
        self.assert_caught(prices, "a day's high is below its low")

    def test_close_outside_the_days_range(self):
        prices = good_prices()
        prices.loc["2015-01-30", "Close"] = 12.5
        self.assert_caught(prices, "an open or close is outside the day's range")

    def test_empty_table(self):
        self.assert_caught(good_prices().iloc[:0], "there are no prices")

    def test_exam_prices_are_refused(self):
        prices = good_prices().rename(index={"2015-02-27": "2016-01-04"})
        self.assert_caught(prices, "exam prices are included")

    def test_big_move_is_listed(self):
        prices = good_prices()
        self.assertEqual(len(find_big_moves(prices)), 0)
        prices.loc["2015-02-27", "Close"] = 20.0
        self.assertEqual(list(find_big_moves(prices).index), ["2015-02-27"])


class SavedFiles(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        good_prices().to_csv(self.folder / "SPY.csv")

    def test_saved_symbols_are_not_downloaded_again(self):
        self.assertEqual(not_saved_yet(["SPY", "QQQ"], self.folder), ["QQQ"])

    def test_good_file_passes(self):
        self.assertEqual(check_saved("SPY", good_prices(), self.folder), [])

    def test_missing_file_is_found(self):
        self.assertEqual(
            check_saved("QQQ", good_prices(), self.folder), ["no saved file"]
        )

    def test_damaged_file_is_found(self):
        prices = good_prices()
        prices.loc["2015-01-30", "Low"] = -1.0
        prices.to_csv(self.folder / "SPY.csv")
        self.assertEqual(
            check_saved("SPY", good_prices(), self.folder),
            ["some prices are zero or negative"],
        )

    def test_missing_day_is_found(self):
        good_prices().drop("2015-01-30").to_csv(self.folder / "SPY.csv")
        self.assertEqual(
            check_saved("SPY", good_prices(), self.folder),
            ["1 days differ from SPY, starting with 2015-01-30"],
        )


class Adjusting(unittest.TestCase):
    def test_dividend_scale_applies_to_every_price(self):
        raw = pd.DataFrame(
            {"Open": [10.0], "High": [12.0], "Low": [8.0], "Close": [10.0],
             "Adj Close": [5.0], "Volume": [100]}
        )
        day = adjust_for_dividends(raw).iloc[0]
        self.assertEqual([day.Open, day.High, day.Low, day.Close], [5, 6, 4, 5])
        self.assertEqual(day.RawClose, 10)


class Comparing(unittest.TestCase):
    def test_missing_day_is_found(self):
        spy = good_prices()
        self.assertEqual(compare_days(spy, spy), [])
        self.assertEqual(compare_days(spy.drop("2015-01-30"), spy), ["2015-01-30"])

    def test_month_end_gap(self):
        reference = pd.DataFrame({"Close": [22.0, 25.0]}, index=["2015-01", "2015-02"])
        gaps = compare_months(good_prices(), reference)
        self.assertAlmostEqual(gaps["2015-01"], 0)
        self.assertAlmostEqual(gaps["2015-02"], 0.04)

    def test_missing_month_is_refused(self):
        reference = pd.DataFrame({"Close": [22.0]}, index=["2015-01"])
        with self.assertRaises(ValueError):
            compare_months(good_prices(), reference)

    def test_key_prices(self):
        # The made-up raw prices are exactly double the adjusted ones.
        expected = {"Days": 3, "FirstOpen": 20, "High": 26, "Low": 20, "LastClose": 24}
        gaps = compare_overview(good_prices(), expected)
        self.assertAlmostEqual(gaps["FirstOpen"], 0)
        self.assertAlmostEqual(gaps["High"], 0)
        self.assertAlmostEqual(gaps["Low"], 0.1)  # the real low is 18
        self.assertAlmostEqual(gaps["LastClose"], 0)

    def test_wrong_number_of_days_is_refused(self):
        with self.assertRaises(ValueError):
            compare_overview(good_prices(), {"Days": 4})


if __name__ == "__main__":
    unittest.main()
