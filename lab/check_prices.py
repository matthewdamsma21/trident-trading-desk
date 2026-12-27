"""Check the saved prices for mistakes. This never goes online.

Usage: python lab/check_prices.py

1. Every file should pass the same checks as a new download, and have the same
   trading days as SPY.
2. Key prices should match data/reference/overview.csv, which has one row per
   symbol: Symbol, Days, FirstOpen, High, Low and LastClose.
3. Month-end prices should match the other files in data/reference/. Each has
   two columns, Month (like 2008-10) and Close.

The reference figures come from a second source and aren't adjusted for
dividends. Without them, steps 2 and 3 are skipped and the last line says so.
"""

import pandas as pd

from prices import DATA_FOLDER, find_problems, read_universe

REFERENCE_FOLDER = DATA_FOLDER / "reference"
OVERVIEW_FILE = REFERENCE_FOLDER / "overview.csv"
ALLOWED_GAP = 0.005  # sources may differ by up to 0.5%

# Differences we have looked into. They are still printed, but don't fail.
KNOWN_GAPS = {
    ("GE", "Low"): "Yahoo's low for 2009-03-04 is wrong, see stage1.md",
}


def compare_days(prices, spy):
    """Return the dates found in only one of the two tables."""
    return sorted(set(prices.index) ^ set(spy.index))


def check_saved(symbol, spy, folder=DATA_FOLDER):
    """Return the problems in one saved file. An empty list means none."""
    path = folder / f"{symbol}.csv"
    if not path.exists():
        return ["no saved file"]
    prices = pd.read_csv(path, index_col="Date")
    problems = find_problems(prices)
    different = compare_days(prices, spy)
    if different:
        problems.append(f"{len(different)} days differ from SPY, "
                        f"starting with {different[0]}")
    return problems


def compare_months(prices, reference):
    """Return how far apart the two sources are at each month end."""
    month = prices.index.str[:7]
    month_end = prices["RawClose"].groupby(month).last()
    gaps = (month_end / reference["Close"] - 1).abs()
    if gaps.isna().any():
        raise ValueError("the two sources cover different months")
    return gaps


def compare_overview(prices, expected):
    """Return how far apart the two sources are on four key prices."""
    if len(prices) != expected["Days"]:
        raise ValueError("the two sources have a different number of days")
    undo_dividends = prices["RawClose"] / prices["Close"]
    found = {
        "FirstOpen": (prices["Open"] * undo_dividends).iloc[0],
        "High": (prices["High"] * undo_dividends).max(),
        "Low": (prices["Low"] * undo_dividends).min(),
        "LastClose": prices["RawClose"].iloc[-1],
    }
    return {name: abs(value / expected[name] - 1) for name, value in found.items()}


def check_overview():
    """Print the key-price check and return whether it passed."""
    passed = True
    for symbol, expected in pd.read_csv(OVERVIEW_FILE, index_col="Symbol").iterrows():
        prices = pd.read_csv(DATA_FOLDER / f"{symbol}.csv", index_col="Date")
        gaps = compare_overview(prices, expected)
        too_big = {name: gap for name, gap in gaps.items() if gap > ALLOWED_GAP}
        if not too_big:
            print(f"  {symbol:5} ok: biggest gap {max(gaps.values()):.3%}")
        for name, gap in too_big.items():
            reason = KNOWN_GAPS.get((symbol, name))
            passed = passed and reason is not None
            print(f"  {symbol:5} {'KNOWN' if reason else 'FAIL'}: "
                  f"{name} differs by {gap:.2%}. {reason or ''}")
    return passed


def main():
    passed = True
    skipped = False
    spy_file = DATA_FOLDER / "SPY.csv"
    if not spy_file.exists():
        raise SystemExit("There is no data/SPY.csv, so nothing can be checked.")
    spy = pd.read_csv(spy_file, index_col="Date")

    print("Saved files")
    for symbol in read_universe():
        problems = check_saved(symbol, spy)
        passed = passed and not problems
        print(f"  {symbol:5} {'FAIL: ' + '; '.join(problems) if problems else 'ok'}")

    if not passed:
        print("\nSOME CHECKS FAILED. Fix these files before comparing sources.")
        raise SystemExit(1)

    print("\nKey prices compared with a second source")
    if OVERVIEW_FILE.exists():
        passed = check_overview() and passed
    else:
        print("  SKIPPED: no data/reference/overview.csv")
        skipped = True

    print("\nMonth-end prices compared with a second source")
    references = sorted(set(REFERENCE_FOLDER.glob("*.csv")) - {OVERVIEW_FILE})
    if not references:
        print("  SKIPPED: no month-end files in data/reference/")
        skipped = True
    for path in references:
        prices = pd.read_csv(DATA_FOLDER / path.name, index_col="Date")
        reference = pd.read_csv(path, index_col="Month")
        gaps = compare_months(prices, reference)
        good = gaps.max() <= ALLOWED_GAP
        passed = passed and good
        print(f"  {path.stem:5} {'ok' if good else 'FAIL'}: {len(gaps)} months, "
              f"biggest gap {gaps.max():.3%} in {gaps.idxmax()}")

    if not passed:
        print("\nSOME CHECKS FAILED")
        raise SystemExit(1)
    if skipped:
        print("\nNO PROBLEMS FOUND, but some second-source checks were skipped")
    else:
        print("\nALL CHECKS PASSED")


if __name__ == "__main__":
    main()
