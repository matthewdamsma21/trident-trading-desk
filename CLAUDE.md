# How Claude Code works in this project

This project builds a paper-trading desk for stocks, ETFs and options. The full
design is in `README.md`.

## Current stage: 2, backtester

Work only on this stage. `stage2.md` says what it covers, and `stage1.md` covers
the price data. Start the next stage only when the maintainer agrees that this
one is finished. Before that, say plainly what is still missing.

## How to work

- Getting it right matters more than finishing quickly. The desk is meant to be
  used for years.
- Research before building. Prefer official pages and original studies, and
  check important claims in more than one place.
- Record findings that affect the project in the current stage's file, with the
  date, sources and what is uncertain.
- Test every change and report the real result. Never state a result that wasn't
  measured.
- Keep code easy to read and explain it in plain words.
- Write documents for any reader of the repository.
- List every new or changed file when work is finished.
- Use free data only, unless a paid source is approved.
- Ask before anything that can't be undone or that costs money.
- Don't write or edit files in `python/` unless asked. It holds hand-written
  code.

## Hard rules

1. Never place a real order or add code that could.
2. Never put API keys, passwords or account details in code, chat or Git.
3. Practice data ends on 2015-12-31. Don't download, open or test on later
   prices until a strategy is approved for its one exam.
4. No stock strategy can pass until the data rule in `stage1.md` is met. Results
   on `learning_stocks` never count, because those companies all survived.
5. Don't upload `data/`. Those prices belong to the companies that supply them.
6. Don't download from Yahoo again without approval. Its terms restrict
   automated access.
7. Don't save TradingView prices or feed them to the desk's code. Its terms
   restrict both.
8. A decision may only use information available before the trade.
9. Every strategy test includes trading costs and is logged, pass or fail.

For later stages:

10. No AI calls between a signal and an order.
11. Once `risk/` is approved, no agent edits it.

## Commands (Windows, from the project folder)

- See the tries used and exams taken: `.venv\Scripts\python referee\exam.py`
- Every test goes through `referee/exam.py`, which logs it. Never edit or delete
  anything in `reports/trials.csv`, `reports/referee.csv` or
  `reports/referee_seal.txt`, and never add a name to `config/rule_types.toml`.
- Check that luck is rejected: `.venv\Scripts\python lab\check_luck.py`
- Check the saved prices: `.venv\Scripts\python lab\check_prices.py`
- Run tests: `.venv\Scripts\python -m unittest discover tests`
- Download missing prices (needs approval): `.venv\Scripts\python lab\prices.py`
