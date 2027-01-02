# Trident Trading Desk

**A systematic research and paper-trading platform for stocks and exchange-traded funds (ETFs), developed in collaboration with [Claude Code](https://claude.com/claude-code), Anthropic's AI coding tool.**

> **Note:** This README describes the complete design. Development is in progress.

Trident Trading Desk evaluates investment strategies against market history and rejects those whose performance can be explained by chance. AI contributes research, deterministic code handles testing and execution, and a person holds final approval. The platform operates exclusively with paper money.

## Overview

Testing many strategies on historical prices will always produce some that appear profitable by luck alone. AI amplifies this risk by generating ideas faster than they can be properly examined.

Trident is built around that problem. Every idea must reach the same strict mark, set to keep the chance of any lucky pass near 5% across 500 tests. Each type of trading rule receives a single attempt at a final exam, and every strategy test is recorded.

## Architecture

```mermaid
flowchart LR
    A[AI research] --> B[AI review]
    B --> C[Strategy testing]
    C --> D[Final exam]
    D --> E{Human approval}
    E --> F[Risk controls]
    F --> G[Paper account]
```

| Component | Operated by | Function |
|---|---|---|
| **Research** | AI | Selects ideas from a fixed menu of established trading rules and documents the reasoning behind each |
| **Review** | AI | Challenges each idea before testing, with authority to reject but not approve |
| **Strategy testing** | Code | Measures performance after trading costs and compares it with holding the US stock market |
| **Final exam** | Code | Evaluates the best idea of each type once, on data withheld from earlier testing |
| **Approval** | Person | Reviews the evidence and decides whether a strategy proceeds |
| **Risk controls** | Code | Enforce position, loss and drawdown limits on every order |
| **Paper account** | Code | Executes approved strategies with paper money and reports daily |

## Evaluation process

1. **Historical testing.** Strategies are tested on data from 1926 to 2015, covering 38 US sectors as defined by the [Kenneth French data library](https://mba.tuck.dartmouth.edu/pages/faculty/Ken.French/Data_Library/det_38_ind_port.html). A strategy must outperform both the US stock market and an equal mix of all 38 sectors, after costs, by more than chance would explain.
2. **Stress testing.** Successful strategies are retested with delayed trades, doubled costs and altered settings.
3. **Final exam.** Data from 2016 onward is withheld, and only the best strategy of each type is evaluated on it, once.
4. **Paper trading.** Approved strategies trade on new prices for at least six months, and their results are compared with the original tests.

## Risk management

| Control | Limit |
|---|---|
| Planned loss per trade | 0.5% of the account |
| ETF position | 20% of the account |
| Stock position | 5% of the account when bought, 2% when sold short |
| Total investment | 100% of the account, with no borrowing |
| Daily loss | No new positions after a 2% loss |
| Drawdown | Reduced position sizes from 5% below the peak, and a full stop at 15% |
| Emergency stop | A single file halts all orders |

## Governance

- **Paper money only.** The platform contains no code that can place a real order.
- **Separation of duties.** AI has no role between a trading signal and an order.
- **Protected controls.** AI is not permitted to modify the risk limits, the testing standard or the results log.
- **Complete records.** Every strategy test is logged, whether it passes or fails.
- **Human oversight.** A person sets the objectives and approves every strategy.

## File structure

```text
trading-desk/
├── .claude/
│   ├── agents/
│   │   ├── researcher.md      AI that selects ideas from the menu
│   │   └── reviewer.md        AI that challenges each idea and can only reject
│   └── settings.json          Limits on what Claude Code can access
├── config/
│   ├── costs.toml             Trading costs used in every test
│   ├── rule_types.toml        Types of trading rule the platform may test
│   └── universe.toml          Stocks and ETFs the platform covers
├── ideas/                     Proposed ideas and the reasoning behind them
├── lab/
│   ├── prices.py              Downloads daily prices
│   ├── check_prices.py        Checks saved prices for errors
│   ├── backtest.py            Tests a strategy on one ETF or stock
│   ├── portfolio.py           Tests a strategy across many sectors at once
│   ├── stats.py               Scores the result and decides if it passes
│   ├── stress.py              Retests with delays, higher costs and new settings
│   ├── run_trial.py           First test runner, closed since the referee took over
│   ├── check_luck.py          Confirms that random strategies are rejected
│   └── strategies/            Menu of approved trading rules
│       ├── long/
│       └── short/
├── referee/
│   └── exam.py                Counts every try and runs each final exam once
├── risk/
│   ├── limits.toml            Position, loss and drawdown limits
│   └── gate.py                Checks every order against the limits
├── paper/
│   ├── account.py             Runs approved strategies with paper money
│   └── report.py              Writes the daily report
├── reports/
│   ├── trials.csv             Log of the first 12 strategy tests
│   ├── referee.csv            Log of every later test and every final exam
│   ├── referee_seal.txt       Shows if the end of that log was changed
│   └── daily/                 Daily paper trading reports
├── tests/                     Automated checks for each component
├── CLAUDE.md                  Working instructions for Claude Code
├── README.md                  Project overview
└── requirements.txt           Python packages the platform needs
```

## Getting started

Python 3.11 or newer is required. In Windows PowerShell, from the project folder:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m unittest discover tests
```

The automated checks run on generated prices. Market data is not included because it belongs to its providers. `lab/prices.py` retrieves prices from Yahoo Finance, whose terms restrict automated access. Review those terms before using it.

## Disclaimer

This project is intended for research and education and does not constitute financial advice. Past or simulated performance does not guarantee future results, and trading involves the risk of loss.
