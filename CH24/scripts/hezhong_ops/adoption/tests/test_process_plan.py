"""验证：流程指标与手算一致，采纳计划检查能发现缺陷。"""
import copy
import unittest

import yaml

from hezhong_ops.adoption import plan_check as P, process as Q, synth_process as S


def st(i, name, actor, kind, a, b):
    return Q.Step(i, name, actor, kind, a, b)


class TestProcess(unittest.TestCase):
    def test_hand_computed(self):
        steps = [st("t", "甲", "人", "work", 100, 160), st("t", "乙", "系统", "work", 160, 170),
                 st("t", "丙", "人", "rework", 400, 460)]
        m = Q.task_metrics(steps)
        self.assertEqual(m["cycle"], 460)
        self.assertEqual(m["touch"], 120)
        self.assertEqual(m["wait"], 460 - (70 + 60))        # 忙碌130秒，其余为等待
        self.assertEqual(m["handoff"], 2)
        self.assertEqual(m["rework"], 1)

    def test_parallel_steps_not_double_counted(self):
        steps = [st("t", "甲", "系统", "work", 0, 10), st("t", "乙", "系统", "work", 0, 6)]
        self.assertEqual(Q.task_metrics(steps)["wait"], 0)

    def test_synthetic_before_after_direction(self):
        b, a = Q.summarize(S.before()), Q.summarize(S.after())
        self.assertGreater(b["touch_median"], a["touch_median"])
        self.assertEqual(b["handoff_mean"], 0)
        self.assertGreater(a["handoff_mean"], 0)             # 人机交接增加，是设计的代价
        self.assertAlmostEqual(a["exception_share"], 0.15, delta=0.1)


class TestPlan(unittest.TestCase):
    def setUp(self):
        self.plan = yaml.safe_load(open("adoption_plan.yaml", encoding="utf8"))

    def test_shipped_plan_has_no_errors_but_warns_small_sample(self):
        err, warn = P.check_plan(self.plan)
        self.assertEqual(err, [])
        self.assertEqual(len(warn), 1)

    def test_defects_found(self):
        p = copy.deepcopy(self.plan)
        del p["rollback"]
        self.assertTrue(any("rollback" in e for e in P.check_plan(p)[0]))
        p = copy.deepcopy(self.plan)
        p["autonomy"]["level"] = "L2"
        p["autonomy"]["action_class"] = "irreversible"
        p["autonomy"]["target_level"] = "L3"
        e = P.check_plan(p)[0]
        self.assertTrue(any("首次上线" in x for x in e) and any("上限" in x for x in e))
        p = copy.deepcopy(self.plan)
        p["data_use"]["individual_assessment"] = True
        p["review"]["decisions"] = ["expand"]
        e = P.check_plan(p)[0]
        self.assertTrue(any("个人考核" in x for x in e) and any("降级" in x for x in e))
        p = copy.deepcopy(self.plan)
        p["success"] = [c for c in p["success"] if c["metric"] != "over_reliance_upper"]
        self.assertTrue(any("over_reliance_upper" in x for x in P.check_plan(p)[0]))

    def test_interval_numbers(self):
        w, lo, hi = P.expected_over_reliance_interval(120, 0.10, 0.40)
        self.assertEqual(w, 12)
        self.assertAlmostEqual(lo, 0.193, places=3)
        self.assertAlmostEqual(hi, 0.680, places=3)

    def test_enough_wrong_samples_no_warning(self):
        p = copy.deepcopy(self.plan)
        p["pilot"]["annotated_sample"] = 400
        self.assertEqual(P.check_plan(p)[1], [])


if __name__ == "__main__":
    unittest.main()
