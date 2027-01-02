# Stage 2: backtester

Stage 2 tests strategies on past prices and rejects the weak ones. It has no
paper trading, risk controls or AI agents.

## What it includes

| File | Job |
|---|---|
| `lab/backtest.py` | Turns a strategy's signals into daily returns, with costs |
| `lab/stats.py` | Scores the result and decides whether it passes |
| `lab/run_trial.py` | Tests one strategy and logs the result, pass or fail |
| `lab/check_luck.py` | Proves that random strategies are rejected |
| `lab/strategies/` | Three simple example strategies |
| `config/costs.toml` | Trading and borrowing costs |
| `reports/trials.csv` | The log of every test |
| `tests/test_backtest.py` | Checks the backtester against answers worked out by hand |

## How a test works

1. A strategy gives a number for each day: 1 is fully invested, 0 is cash and -1
   is fully short.
2. The decision uses prices up to that day's close. The trade happens at the
   next day's open.
3. Each trade costs 0.1% of its value. Borrowing shares to short costs 1% a
   year. Both are estimates.
4. Later prices are hidden on 250 different dates. If a signal changes, the
   strategy was looking at the future and the test stops.

## What a strategy needs to pass

- A gain beyond buy-and-hold, adjusted for market exposure, with a t-statistic
  of at least 3.72. The mark is the same for every idea.
- At least 100 trades.
- A better Sharpe ratio than buy-and-hold.
- A gain in both halves of the practice period.
- An ETF from `config/universe.toml`. Single stocks can't pass yet, for the
  reason given in [stage 1](stage1.md).

Passing makes a strategy ready for its one exam on later prices. It doesn't mean
that it works.

The mark of 3.72 limits luck across the whole project. It allows 500 tries in
total and shares a 5% chance of any false pass equally among them, which is
known as a [Bonferroni correction](https://en.wikipedia.org/wiki/Bonferroni_correction).
Every idea and setting counts as a try, and nothing can pass once all 500 are
used. [Harvey, Liu and Zhu](https://www.nber.org/papers/w20592) explain why the
usual mark of 2 is too low after so many ideas have been tested.

## Results so far

Measured on 2026-12-26, on prices from 2005 to 2015.

**All 12 tests were rejected:** three strategies on SPY, QQQ, IWM and DIA. The
best t-statistic was 0.67. These are well-known simple rules, included to
exercise the backtester. [An earlier study](https://link.springer.com/article/10.1057/jam.2014.25)
also found the results of this kind of market timing to be highly overstated.

**The checks work:**

| Check | Result |
|---|---|
| 1,000 random strategies | None passed; the best t-statistic was 2.80 against a mark of 3.72 |
| A strategy given some of tomorrow's moves | Passed the gates, so a strong edge can get through |
| All 12 results recalculated with separate code | Every one matched |

## Known limits

- It tests one symbol at a time, not a portfolio, and it can't test options.
- Cash earns no interest. This understates strategies that often hold cash.
- Every order is filled at the opening price, less the cost above.
- A short or part-sized position is reset to its size each day without a charge.
- Past prices are adjusted for later dividends, so rules based on an exact dollar
  price aren't reliable. Rules that compare prices with each other are fine.
- Hiding later prices catches most mistakes, but it isn't proof that a strategy
  never looks ahead.

## Commands (Windows, from the project folder)

```powershell
.venv\Scripts\python lab\run_trial.py trend SPY
```

```powershell
.venv\Scripts\python lab\check_luck.py
```

## When stage 2 is finished

Stage 2 ends when the backtester has been reviewed and its limits accepted. It
doesn't need a strategy that passes. Stage 3 is the risk wall and paper engine.
