# Stage 1: setup

Stage 1 builds the base of the desk: the project rules, the price data and the
checks on that data. It has no backtests, strategies or trading.

## What it includes

| File | Job |
|---|---|
| `config/universe.toml` | Lists the 4 ETFs and 10 stocks |
| `lab/prices.py` | Downloads daily prices and refuses bad ones |
| `lab/check_prices.py` | Checks the saved prices without going online |
| `tests/test_prices.py` | Proves that the checks catch mistakes |

Prices run from 2004 to the end of 2015. Prices from 2016 onward are held back
for the exam that each strategy takes later.

## What gets checked

- missing values, repeated dates and dates out of order
- zero or negative prices
- a high below the low, or an open or close outside the day's range
- the same trading days as SPY
- any prices from the exam years
- one-day moves above 25%, which are listed for a person to look up

## Are the prices accurate?

All 14 symbols were compared once with a second source.

| Check | Symbols | Result |
|---|---|---|
| All 144 month-end prices | SPY, AAPL, C | Within 0.04% |
| Number of days, first open, highest, lowest and last price | The other 11 | 10 match; GE does not |

GE's low on 2009-03-04 is wrong. The saved price is about $5.87 in 2009 dollars,
but [CNBC](https://www.cnbc.com/2018/12/11/ge-shares-fall-to-6point66-a-share-lowest-close-during-financial-crisis.html)
reports $5.73. Eleven symbols were compared on only four prices each, so a
mistake on an ordinary day could still be missed.

## Where the data comes from

The project uses free data only. The saved prices come from Yahoo Finance, which
has two problems: its [terms](https://legal.yahoo.com/us/en/yahoo/terms/otos/index.html)
restrict automated downloads, and it has no failed companies.

Leaving out failed companies makes a strategy look better than it is. No fully
free source was found that includes them and lets the desk save its prices.
These were checked on 2026-12-26:

| Source | Cost | Why it isn't used |
|---|---|---|
| [QuantConnect](https://www.quantconnect.com/docs/v2/cloud-platform/organizations/tier-features) | $1, then $0.25 a test after the starting credit | Has failed companies, but tests run on its website and prices can't be exported for free |
| [Tiingo](https://www.tiingo.com/tos) | Free plan | Its terms forbid saving prices |
| [TradingView](https://www.tradingview.com/policies/) | Depends on plan | Its terms allow viewing only, not automated use |
| Zacks | Depends on plan | No daily price history in its Claude connection |
| [Sharadar](https://sharadar.com/subscribe) | $299 a year | The best paid choice found, but not free |

## The rule for stock strategies

The saved prices are only for building and checking the tools. No stock strategy
can take the exam or reach the paper account until:

1. a source without Yahoo's restrictions replaces the downloader, and
2. its prices pass every check, including known failed companies.

## When stage 1 is finished

Stage 1 ends when the files have been reviewed and published. Stage 2 is the
backtester.
