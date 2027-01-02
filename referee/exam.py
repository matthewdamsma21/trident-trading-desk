"""Count every try, and let each type of rule take one final exam.

Usage: python referee/exam.py      (shows the tries used and exams taken)

Every try and exam goes into reports/referee.csv. Each entry carries a
fingerprint of the entry before it, so a changed or deleted entry shows up.
"""

import csv
import hashlib
import inspect
import json
import sys
import tomllib
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from statistics import NormalDist
from typing import Callable

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT / "lab"))
import backtest
import portfolio
import stats
import stress

LOG = PROJECT / "reports" / "referee.csv"
SEAL = PROJECT / "reports" / "referee_seal.txt"  # how many entries, and the last one
RULE_TYPES = PROJECT / "config" / "rule_types.toml"
COLUMNS = ["number", "date", "event", "rule", "settings", "sectors", "code", "source",
           "judge", "score", "trades", "verdict", "reasons", "warnings",
           "previous", "fingerprint"]

# The 12 tests made before the referee existed. They count, and can't change.
OLD_LOG = PROJECT / "reports" / "trials.csv"
OLD_LOG_FINGERPRINT = "30824ead1c5da3734a2da118296f3d7847ca5981416fe3b5e21b4e7f4949fca1"

EXAM_STARTS = backtest.EXAM_STARTS
EXAM_ENDS = "2026-10-30"  # the last trading day the AI's training could include
EXAM_MARK = NormalDist().inv_cdf(0.90)  # 1.28 lets about 10% of worthless ideas pass
WATCHLIST_FROM = 2.5  # near misses are stress tested too, for the watchlist

JUDGE = ["lab/backtest.py", "lab/portfolio.py", "lab/stats.py", "lab/stress.py",
         "config/costs.toml", "referee/exam.py"]


class Refused(Exception):
    """The referee won't run this test."""


@dataclass(frozen=True)
class Idea:
    """One rule with one group of settings, on one group of sectors."""

    rule: str  # the type, such as "trend"
    strategy: Callable  # takes returns and the settings, and gives back orders
    settings: dict
    sectors: list
    source: str  # who suggested it, such as the name of the AI model

    def identity(self):
        """What makes this idea different from others. The data isn't part of it."""
        code = Path(inspect.getsourcefile(self.strategy))
        return {
            "rule": self.rule,
            "settings": json.dumps(self.settings, sort_keys=True),
            "sectors": json.dumps(sorted(self.sectors)),
            "code": fingerprint(code.read_text(encoding="utf-8")),
        }


def fingerprint(text):
    return hashlib.sha256(text.encode()).hexdigest()


def judge_version():
    """A fingerprint of the judge, so the log shows which version gave a score."""
    return fingerprint("".join(
        (PROJECT / name).read_text(encoding="utf-8") for name in JUDGE))


# The log

def seal_entry(entry):
    """Return the fingerprint of one entry, which includes the one before it."""
    return fingerprint(json.dumps([entry[name] for name in COLUMNS[:-1]]))


def read_log():
    """Return every entry, or refuse to go on if anything was changed."""
    old_log = OLD_LOG.read_text(encoding="utf-8") if OLD_LOG.exists() else ""
    if fingerprint(old_log) != OLD_LOG_FINGERPRINT:
        raise Refused("reports/trials.csv was changed")

    entries = []
    if LOG.exists():
        with open(LOG, newline="", encoding="utf-8") as file:
            entries = list(csv.DictReader(file))
    previous = OLD_LOG_FINGERPRINT
    for number, entry in enumerate(entries, start=1):
        if (list(entry) != COLUMNS or entry["number"] != str(number)
                or entry["previous"] != previous
                or entry["fingerprint"] != seal_entry(entry)):
            raise Refused(f"entry {number} of the referee's log was changed or removed")
        previous = entry["fingerprint"]

    sealed = SEAL.read_text(encoding="utf-8").strip() if SEAL.exists() else ""
    if sealed != (f"{len(entries)} {previous}" if entries else ""):
        raise Refused("the end of the referee's log was changed or removed")
    return entries


def write_entry(event, idea, **result):
    """Add one entry to the end of the log, then update the seal."""
    entries = read_log()
    entry = dict.fromkeys(COLUMNS, "") | idea.identity() | {
        "number": str(len(entries) + 1),
        "date": date.today().isoformat(),
        "event": event,
        "source": idea.source,
        "judge": judge_version(),
        "previous": entries[-1]["fingerprint"] if entries else OLD_LOG_FINGERPRINT,
    } | {name: str(value) for name, value in result.items()}
    entry["fingerprint"] = seal_entry(entry)

    is_new = not LOG.exists()
    with open(LOG, "a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, COLUMNS)
        if is_new:
            writer.writeheader()
        writer.writerow(entry)
    SEAL.write_text(f"{entry['number']} {entry['fingerprint']}\n", encoding="utf-8")
    return entry


def find(entries, event, **wanted):
    """Return the entries for one kind of event that match everything wanted."""
    return [entry for entry in entries if entry["event"] == event
            and all(entry[name] == value for name, value in wanted.items())]


def tries_used(entries):
    with open(OLD_LOG, newline="", encoding="utf-8") as file:
        old = len(list(csv.DictReader(file)))
    return old + len(find(entries, "TRY STARTED"))


# Tries

def check_rule(idea):
    with open(RULE_TYPES, "rb") as file:
        allowed = tomllib.load(file)["types"]
    if idea.rule not in allowed:
        raise Refused(f"{idea.rule} is not an approved type of rule")


def check_data(idea, returns, us_market, cash):
    """Find problems with the data before a try or an exam is used up."""
    if sorted(returns.columns) != sorted(idea.sectors):
        raise Refused("the data and the idea have different sectors")
    portfolio.check_daily(us_market, returns, "the US stock market")
    portfolio.check_daily(cash, returns, "the cash rate")


def try_idea(idea, load_practice):
    """Judge an idea on the practice years and log it, pass or fail.

    An idea is judged once. Asking again gives back the first result.
    """
    entries = read_log()
    check_rule(idea)
    past = find(entries, "TRY RESULT", **idea.identity())
    if past:
        return past[0]
    started = find(entries, "TRY STARTED", **idea.identity())
    if not started and tries_used(entries) >= stats.LIFETIME_TRIES:
        raise Refused(f"all {stats.LIFETIME_TRIES} tries are used up")

    returns, us_market, cash = load_practice()
    if returns.index.max() >= EXAM_STARTS:
        raise Refused("the practice data contains exam years")
    check_data(idea, returns, us_market, cash)
    backtest.check_no_peeking(lambda r: idea.strategy(r, **idea.settings), returns)

    if not started:  # a test that crashed carries on with the same try
        write_entry("TRY STARTED", idea)
    score, trades, reasons, warnings = judge(idea, returns, us_market, cash)
    passed = not reasons and score >= stats.pass_mark()
    return write_entry(
        "TRY RESULT", idea, score=f"{score:.4f}", trades=trades,
        verdict="READY FOR EXAM" if passed else "REJECTED", reasons="; ".join(reasons),
        warnings="; ".join(warnings))


def judge(idea, returns, us_market, cash):
    """Return the weakest score, the trades, reasons to reject and warnings."""
    costs = backtest.load_costs()
    orders = idea.strategy(returns.copy(), **idea.settings)
    days, holdings = portfolio.compare(returns, orders, us_market, cash, costs)
    trades = portfolio.count_trades(holdings)
    score = stats.weakest_score(days)
    reasons = stats.reasons_to_reject(days, trades, tries_used(read_log()))
    warnings = []
    if score >= WATCHLIST_FROM:
        scores = stress.run_all(
            idea.strategy, idea.settings, returns, us_market, cash, costs)
        reasons += stress.reasons_to_reject(scores)
        warnings = stress.warnings(scores)
    return score, trades, reasons, warnings


# Exams

def check_exam(idea, entries):
    """Refuse the exam unless this idea has earned it and nobody has used it."""
    check_rule(idea)
    me = idea.identity()
    results = find(entries, "TRY RESULT", rule=idea.rule, verdict="READY FOR EXAM")
    mine = [entry for entry in results if me.items() <= entry.items()]
    if not mine:
        raise Refused("this idea hasn't passed the judge")
    if find(entries, "EXAM STARTED", rule=idea.rule) or find(
            entries, "EXAM STARTED", code=me["code"]):
        raise Refused(f"the one exam for {idea.rule} has been used")
    if float(mine[0]["score"]) < max(float(entry["score"]) for entry in results):
        raise Refused(f"another {idea.rule} idea scored higher, and only the best may go")


def take_exam(idea, load_everything):
    """Score an idea once on the sealed years.

    The exam is logged before it is scored, so a crash or a second thought
    can't earn another look. The rule sees earlier years too, because it may
    need them to warm up, but only the sealed years are scored.
    """
    check_exam(idea, read_log())
    returns, us_market, cash = load_everything()
    if not returns.index.min() < EXAM_STARTS or not returns.index.max() >= EXAM_ENDS:
        raise Refused("the data doesn't cover the whole exam")
    if returns.loc[EXAM_STARTS:EXAM_ENDS].isna().any(axis=None):
        raise Refused("a sector has missing returns in the exam years")
    check_data(idea, returns, us_market, cash)

    check_exam(idea, read_log())  # again, in case another exam started meanwhile
    write_entry("EXAM STARTED", idea)
    orders = idea.strategy(returns.copy(), **idea.settings)
    days, holdings = portfolio.compare(
        returns, orders, us_market, cash, backtest.load_costs())
    score = stats.weakest_score(days.loc[EXAM_STARTS:EXAM_ENDS])
    trades = portfolio.count_trades(holdings.loc[EXAM_STARTS:EXAM_ENDS])
    return write_entry(
        "EXAM RESULT", idea, score=f"{score:.4f}", trades=trades,
        verdict="PASSED" if score >= EXAM_MARK else "FAILED")


def main():
    entries = read_log()
    print(f"Tries used: {tries_used(entries)} of {stats.LIFETIME_TRIES}")
    for exam in find(entries, "EXAM STARTED"):
        print(f"Exam used: {exam['rule']} on {exam['date']}")
    print("The log is intact.")
    if entries:
        print(f"Last entry: {entries[-1]['number']} {entries[-1]['fingerprint'][:16]}")


if __name__ == "__main__":
    try:
        main()
    except Refused as reason:
        raise SystemExit(f"REFUSED: {reason}")
