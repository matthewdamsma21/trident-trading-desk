# Trading Desk

**A paper-trading desk for ETFs, built by one person and Claude Code working together. AI suggests ideas, plain code tests and trades them, and a person makes the decisions.**

Most trading ideas that look good on past prices are luck. This desk is designed to find that out before any money is involved, so its most important part is the one that says no.

> [!NOTE]
> **Status:** the backtester and the first version of the judge work. The rest of the design is agreed but not built yet. No strategy has passed, and nothing trades.

## Who does what

This project is a collaboration between me and [Claude Code](https://claude.com/claude-code), Anthropic's coding agent.

| | Role |
|---|---|
| **Me** | Set the goal and the safety rules, choose between designs, and approve each stage before the next one starts |
| **Claude Code** | Researches the options, checks claims against their sources, writes code and tests, and reports what was measured, including failures |

Claude Code helps build the desk, but it doesn't run the trading. Once a strategy is approved, only fixed code decides when to buy or sell.

## How it will work

```mermaid
flowchart LR
    R[AI researcher] --> V[AI reviewer]
    V --> J[Judge]
    J --> F[Referee]
    F --> H{My approval}
    H --> S[Daily signal]
    S --> G[Risk gate]
    G --> P[Paper account]
```

| Part | Type | Job | Status |
|---|---|---|---|
| **Researcher** | AI | Picks at most three ideas a week from a fixed menu of rules | Planned |
| **Reviewer** | AI | Reads each idea first and can only reject it | Planned |
| **Judge** | Plain code | Tests the idea on past data, with trading costs | First version works |
| **Referee** | Plain code | Counts every try and allows one exam on hidden years | Planned |
| **Risk gate** | Plain code | Blocks any paper trade that breaks a limit | Planned |
| **Paper account** | Plain code | Trades with pretend money and writes a morning report | Planned |

## How ideas are judged

An idea has to survive three steps:

1. **Practice.** It is tested on 1926 to 2015. It must beat simply owning the market, after costs, by more than luck would explain.
2. **Exam.** It gets one attempt on 2016 onward, which stays hidden until then.
3. **Paper trading.** It runs on new prices for at least six months, to check that trades, costs and returns match the backtest.

Practice will use the industry returns in the [Kenneth French data library](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html). They go back to 1926 and are built from data that includes companies that later failed. Leaving those out makes strategies look better than they are.

AI models may remember past markets from their training, so results since November 2026 will also be reported separately.

## What has been measured so far

- **All 12 strategy tests were rejected.** Three simple strategies were tried on SPY, QQQ, IWM and DIA, using prices from 2005 to 2015. The best t-statistic was 0.67, and passing needs at least 3.
- **The judge can say no.** It rejected all 1,000 random strategies in its built-in check.
- **It can also say yes.** A strategy that was secretly shown some of tomorrow's moves passed.
- **It isn't strict enough yet.** In a larger simulation, 34 of 60,000 worthless ideas passed. That is about a 43% chance of at least one false pass for every 1,000 ideas. Making the judge stricter is the next step.

Every test is recorded in [`reports/trials.csv`](reports/trials.csv), pass or fail.

## Safety rules

- **Paper money only.** The project has no code that can place a real order, and none may be added.
- **No AI between a signal and an order.**
- **AI can't change the risk rules, the judge or the test log.** This is a design rule today, and technical locks are planned.
- **No passwords or keys** in the code or on GitHub.
- **Every test is logged,** including the failures.

## Try the tests

You need Python 3.11 or newer. These commands are for Windows PowerShell, run from the project folder.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m unittest discover tests
```

The tests use made-up prices, so they don't need a download. Market prices aren't included here, because they belong to the companies that supply them.

## What's in this repository

| Path | Contents |
|---|---|
| `lab/` | Backtester, judge and price checks |
| `lab/strategies/` | Three simple example strategies |
| `config/` | Markets and trading costs |
| `reports/` | The log of every test |
| `tests/` | Checks for the code |
| `CLAUDE.md` | Instructions that Claude Code follows |
| `stage1.md`, `stage2.md` | Notes from the first version |

`CLAUDE.md` and the stage notes still describe the first version and will be updated as the new one is built. The downloader in `lab/prices.py` is also from the first version and will be replaced, because Yahoo's terms restrict automated downloads.

## Disclaimer

This is a personal project, not financial advice. Backtests and paper trading don't predict real returns, and trading can lose money.
