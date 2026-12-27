"""Download daily prices, check them, and save one CSV file per symbol.

Everything in config/universe.toml:  python lab/prices.py
Only the symbols you name:           python lab/prices.py SPY AAPL

Symbols that already have a file are skipped, so saved prices are never replaced
by accident. Delete a symbol's file first if you really want a new copy.

Only the practice period is downloaded. Prices from 2016 onward are the exam,
so they stay off this computer until a strategy is ready to take it.
"""

import sys
import tomllib
from pathlib import Path

import yfinance as yf

FIRST_DAY = "2004-01-01"  # one extra year, so long averages are ready by 2005
EXAM_STARTS = "2016-01-01"  # the download stops the day before this
ROUNDING = 0.000001  # ignore differences this small, computers round decimals
BIG_MOVE = 0.25  # one-day moves above 25% are listed for a person to look at

PROJECT = Path(__file__).resolve().parent.parent
UNIVERSE_FILE = PROJECT / "config" / "universe.toml"
DATA_FOLDER = PROJECT / "data"


def read_universe():
    """Return every symbol listed in config/universe.toml."""
    with open(UNIVERSE_FILE, "rb") as file:
        universe = tomllib.load(file)
    return universe["etfs"] + universe["learning_stocks"]


def not_saved_yet(symbols, folder=DATA_FOLDER):
    """Return the symbols that don't have a price file."""
    return [symbol for symbol in symbols if not (folder / f"{symbol}.csv").exists()]


def adjust_for_dividends(raw):
    """Scale prices so dividends count as part of the return.

    RawClose keeps the price before this, so we can compare it with other
    websites. Splits are already handled in both.
    """
    scale = raw["Adj Close"] / raw["Close"]
    prices = raw[["Open", "High", "Low", "Close"]].mul(scale, axis=0)
    prices["Volume"] = raw["Volume"]
    prices["RawClose"] = raw["Close"]
    return prices


def download(symbol):
    """Get daily prices for one symbol."""
    raw = yf.Ticker(symbol).history(
        start=FIRST_DAY, end=EXAM_STARTS, auto_adjust=False, actions=False
    )
    if raw.empty:
        raise ValueError("no prices came back")
    raw.index = raw.index.strftime("%Y-%m-%d")
    raw.index.name = "Date"
    return adjust_for_dividends(raw)


def find_problems(prices):
    """Return reasons not to save these prices. An empty list means none."""
    if prices.empty:
        return ["there are no prices"]
    problems = []
    if prices.isna().any().any():
        problems.append("some values are missing")
    if prices.index.has_duplicates:
        problems.append("some dates appear twice")
    if not prices.index.is_monotonic_increasing:
        problems.append("dates are out of order")
    if (prices[["Open", "High", "Low", "Close"]] <= 0).any().any():
        problems.append("some prices are zero or negative")
    if (prices["High"] < prices["Low"]).any():
        problems.append("a day's high is below its low")
    open_close = prices[["Open", "Close"]]
    too_high = open_close.max(axis=1) > prices["High"] * (1 + ROUNDING)
    too_low = open_close.min(axis=1) < prices["Low"] * (1 - ROUNDING)
    if (too_high | too_low).any():
        problems.append("an open or close is outside the day's range")
    if prices.index.max() >= EXAM_STARTS:
        problems.append("exam prices are included")
    return problems


def find_big_moves(prices):
    """Return the date and size of unusually large one-day moves."""
    moves = prices["Close"].pct_change().dropna()
    return moves[moves.abs() > BIG_MOVE]


def main():
    wanted = [name.upper() for name in sys.argv[1:]] or read_universe()
    symbols = not_saved_yet(wanted)
    if len(symbols) < len(wanted):
        print(f"{len(wanted) - len(symbols)} already saved, so not downloaded again")
    if not symbols:
        return
    DATA_FOLDER.mkdir(exist_ok=True)
    failed = []

    for symbol in symbols:
        try:
            prices = download(symbol)
            problems = find_problems(prices)
        except Exception as error:  # one bad symbol shouldn't stop the rest
            problems = [str(error)]
        if problems:
            failed.append(symbol)
            print(f"{symbol:5} NOT SAVED: {'; '.join(problems)}")
            continue

        prices.to_csv(DATA_FOLDER / f"{symbol}.csv")
        print(f"{symbol:5} saved {len(prices)} days, "
              f"{prices.index[0]} to {prices.index[-1]}")
        for date, move in find_big_moves(prices).items():
            print(f"      look up: {move:+.0%} on {date}")

    print(f"\n{len(symbols) - len(failed)} of {len(symbols)} symbols saved")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
