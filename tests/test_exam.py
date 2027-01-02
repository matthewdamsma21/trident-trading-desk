"""Try to cheat the referee, and check that it notices.

Usage: python -m unittest discover tests
"""

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "referee"))
import exam

DAYS = pd.bdate_range("2008-01-01", "2026-12-01").strftime("%Y-%m-%d")
NAMES = [f"S{number}" for number in range(10)]
RULE = '''
import numpy as np
import pandas as pd

def orders(returns, first, days):
    """Hold five sectors from `first` onward, swapping one in and out."""
    table = pd.DataFrame(np.nan, index=returns.index, columns=returns.columns)
    table.iloc[::days] = 0.0
    held = [name for name in returns.columns if name >= first][:5]
    for name in held:
        table.loc[table.index[::days], name] = 0.2
    table.loc[table.index[::2 * days], held[0]] = 0.0
    return table
'''


class RefereeTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        types = self.folder / "types.toml"
        types.write_text('types = ["trend", "momentum"]', encoding="utf-8")
        for name, value in {"LOG": self.folder / "referee.csv",
                            "SEAL": self.folder / "seal.txt", "RULE_TYPES": types}.items():
            patch = mock.patch.object(exam, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        fewer = mock.patch.object(exam.backtest, "PEEKING_CHECKS", 25)  # to save time
        fewer.start()
        self.addCleanup(fewer.stop)

        rng = np.random.default_rng(4)
        self.cash = pd.Series(0.0001, index=DAYS)
        self.market = self.cash + pd.Series(rng.normal(0.0002, 0.01, len(DAYS)), DAYS)
        noise = pd.DataFrame(rng.normal(0, 0.004, (len(DAYS), 10)), DAYS, NAMES)
        self.returns = noise.add(self.market, axis=0)
        self.returns[NAMES[:7]] += 0.0008  # these seven are truly better
        self.loads = 0

    def load(self, start, end):
        self.loads += 1
        return (self.returns.loc[start:end], self.market.loc[start:end],
                self.cash.loc[start:end])

    def practice(self):
        return self.load("2008", "2015-12-31")

    def everything(self):
        return self.load("2008", "2027")

    def idea(self, rule="trend", code=RULE, first="S0", days=6, name="rule.py"):
        path = self.folder / name
        path.write_text(code, encoding="utf-8")
        spec = importlib.util.spec_from_file_location("rule", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        settings = {"first": first, "days": days}
        return exam.Idea(rule, module.orders, settings, NAMES, "test")

    def used(self):
        return exam.tries_used(exam.read_log())

    def refused(self, words, function, *inputs):
        with self.assertRaisesRegex(exam.Refused, words):
            function(*inputs)


class Tries(RefereeTests):
    def test_the_old_twelve_count(self):
        self.assertEqual(self.used(), 12)

    def test_good_idea_passes_and_bad_idea_is_rejected(self):
        self.assertEqual(
            exam.try_idea(self.idea(), self.practice)["verdict"], "READY FOR EXAM")
        bad = exam.try_idea(self.idea(first="S5"), self.practice)
        self.assertEqual(bad["verdict"], "REJECTED")
        self.assertTrue(bad["reasons"])
        self.assertEqual(self.used(), 14)

    def test_same_idea_is_judged_once_even_on_new_data(self):
        first = exam.try_idea(self.idea(first="S5"), self.practice)
        self.returns += 0.01
        again = exam.try_idea(self.idea(first="S5"), self.practice)
        self.assertEqual(first["score"], again["score"])
        self.assertEqual((self.used(), self.loads), (13, 1))

    def test_new_setting_or_new_code_is_a_new_try(self):
        exam.try_idea(self.idea(first="S5"), self.practice)
        exam.try_idea(self.idea(first="S5", days=7), self.practice)
        exam.try_idea(self.idea(first="S5", code=RULE + "# changed"), self.practice)
        self.assertEqual(self.used(), 15)

    def test_no_try_after_the_last_one(self):
        with mock.patch.object(exam.stats, "LIFETIME_TRIES", 13):
            exam.try_idea(self.idea(first="S5"), self.practice)
            self.refused("used up", exam.try_idea, self.idea(first="S4"), self.practice)

    def test_crashed_try_still_counts_once(self):
        with mock.patch.object(exam, "judge", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                exam.try_idea(self.idea(), self.practice)
        self.assertEqual(self.used(), 13)
        exam.try_idea(self.idea(), self.practice)
        self.assertEqual(self.used(), 13)

    def test_bad_data_and_unknown_rules_use_no_try(self):
        self.refused("exam years", exam.try_idea, self.idea(), self.everything)
        self.refused("approved type", exam.try_idea, self.idea("new"), self.practice)
        self.returns = self.returns.drop(columns="S9")
        self.refused("different sectors", exam.try_idea, self.idea(), self.practice)
        self.assertEqual(self.used(), 12)

    def test_rule_that_sees_the_future_is_stopped(self):
        peek = RULE.replace("return table", "return table * (returns.iloc[-1, 0] > 0)")
        self.market.iloc[:] = self.cash
        with self.assertRaisesRegex(ValueError, "future"):
            exam.try_idea(self.idea(code=peek), self.practice)

    def test_score_that_cannot_be_calculated_is_rejected(self):
        with mock.patch.object(exam, "judge", return_value=(float("nan"), 200, [], [])):
            result = exam.try_idea(self.idea(), self.practice)
        self.assertEqual(result["verdict"], "REJECTED")

    def test_near_miss_is_stress_tested(self):
        for score, expected in ((2.4, 0), (2.6, 1)):
            with (mock.patch.object(exam.stats, "weakest_score", return_value=score),
                  mock.patch.object(exam.stress, "run_all", return_value={}) as run,
                  mock.patch.object(exam.stress, "warnings", return_value=["note"])):
                warnings = exam.judge(self.idea(), *self.practice())[3]
            self.assertEqual(run.call_count, expected)
            self.assertEqual(warnings, ["note"] * expected)


class Exams(RefereeTests):
    def test_one_exam_for_each_type_of_rule(self):
        exam.try_idea(self.idea(), self.practice)
        exam.try_idea(self.idea("momentum", RULE + "# other", name="m.py"), self.practice)
        self.assertEqual(
            exam.take_exam(self.idea(), self.everything)["verdict"], "PASSED")
        loads = self.loads
        self.refused("been used", exam.take_exam, self.idea(), self.everything)
        self.assertEqual(self.loads, loads)  # refused before opening the sealed years
        other = self.idea("momentum", RULE + "# other", name="m.py")
        exam.take_exam(other, self.everything)

    def test_second_exam_is_refused_for_a_new_setting_or_name(self):
        exam.try_idea(self.idea(), self.practice)
        exam.try_idea(self.idea("momentum"), self.practice)  # same code, other name
        exam.take_exam(self.idea(), self.everything)
        exam.try_idea(self.idea(days=5), self.practice)
        self.refused("been used", exam.take_exam, self.idea(days=5), self.everything)
        self.refused("been used", exam.take_exam, self.idea("momentum"), self.everything)

    def test_no_exam_without_a_pass(self):
        self.refused("hasn't passed", exam.take_exam, self.idea(), self.everything)
        exam.try_idea(self.idea(first="S5"), self.practice)
        bad = self.idea(first="S5")
        self.refused("hasn't passed", exam.take_exam, bad, self.everything)
        self.assertEqual(self.loads, 1)

    def test_only_the_best_of_a_type_may_go(self):
        scores = {days: float(exam.try_idea(self.idea(days=days), self.practice)["score"])
                  for days in (6, 5)}
        worst, best = sorted(scores, key=scores.get)
        weaker = self.idea(days=worst)
        self.refused("scored higher", exam.take_exam, weaker, self.everything)
        exam.take_exam(self.idea(days=best), self.everything)

    def test_two_exams_at_once_leave_only_one(self):
        exam.try_idea(self.idea(), self.practice)

        def slow_load():  # another exam runs while this one is loading
            exam.take_exam(self.idea(), self.everything)
            return self.everything()
        self.refused("been used", exam.take_exam, self.idea(), slow_load)

    def test_crashed_exam_is_used_up(self):
        exam.try_idea(self.idea(), self.practice)
        with mock.patch.object(exam.portfolio, "compare", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                exam.take_exam(self.idea(), self.everything)
        self.refused("been used", exam.take_exam, self.idea(), self.everything)

    def test_bad_exam_data_uses_nothing(self):
        exam.try_idea(self.idea(), self.practice)
        self.refused("whole exam", exam.take_exam, self.idea(), self.practice)
        self.returns.loc["2020-01-02", "S1"] = np.nan
        self.refused("missing", exam.take_exam, self.idea(), self.everything)
        self.assertEqual(exam.find(exam.read_log(), "EXAM STARTED"), [])

    def test_only_the_sealed_years_are_scored(self):
        # The edge stops when the exam starts, so practice gains can't help.
        exam.try_idea(self.idea(), self.practice)
        self.returns.loc["2016":"2026-10-30", NAMES[:7]] -= 0.0008
        with mock.patch.object(exam.stats, "weakest_score",
                               wraps=exam.stats.weakest_score) as score:
            result = exam.take_exam(self.idea(), self.everything)
        self.assertEqual(result["verdict"], "FAILED")
        scored = score.call_args.args[0].index
        self.assertEqual((scored.min(), scored.max()), ("2016-01-01", "2026-10-30"))


class Log(RefereeTests):
    def setUp(self):
        super().setUp()
        for first in ("S5", "S4"):
            exam.try_idea(self.idea(first=first), self.practice)

    def rewrite(self, change):
        lines = exam.LOG.read_text(encoding="utf-8").splitlines()
        exam.LOG.write_text("\n".join(change(lines)) + "\n", encoding="utf-8")

    def test_untouched_log_is_accepted(self):
        self.rewrite(lambda lines: lines)  # new line endings change nothing
        self.assertEqual(len(exam.read_log()), 4)

    def test_every_kind_of_tampering_is_caught(self):
        original = exam.LOG.read_text(encoding="utf-8")
        for change in (
            lambda lines: [line.replace("REJECTED", "READY FOR EXAM") for line in lines],
            lambda lines: lines[:2] + lines[3:],        # one removed from the middle
            lambda lines: lines[:-1],                   # the last one removed
            lambda lines: lines[:1],                    # all of them removed
            lambda lines: lines[:3] + [lines[4], lines[3]],  # two swapped
            lambda lines: lines + [lines[-1]],          # one copied
        ):
            self.rewrite(change)
            self.refused("changed or removed", exam.read_log)
            exam.LOG.write_text(original, encoding="utf-8")
        exam.LOG.unlink()
        self.refused("changed or removed", exam.read_log)

    def test_changed_old_log_is_caught(self):
        fake = self.folder / "trials.csv"
        text = exam.OLD_LOG.read_text(encoding="utf-8")
        fake.write_text(text.replace("REJECTED", "PASSED", 1), encoding="utf-8")
        with mock.patch.object(exam, "OLD_LOG", fake):
            self.refused("trials.csv", exam.read_log)

    def test_every_entry_says_who_and_which_judge(self):
        for entry in exam.read_log():
            self.assertEqual(entry["source"], "test")
            self.assertEqual(entry["judge"], exam.judge_version())


if __name__ == "__main__":
    unittest.main()
