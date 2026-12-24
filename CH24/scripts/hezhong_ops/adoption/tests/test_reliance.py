"""验证：依赖度量与手算一致，规则判定符合条件表。运行：python -m unittest discover -s hezhong_ops/adoption/tests"""
import math
import unittest

from hezhong_ops.adoption import autonomy as A, reliance as R, rollout
from hezhong_ops.adoption.synth_reliance import generate_reviews


def rv(i, correct, action, kept, sec=10.0, planted=False):
    return R.Review(f"s{i}", "u1", correct, action, kept, sec, planted)


class TestReliance(unittest.TestCase):
    def test_hand_computed(self):
        rs = [rv(1, False, "accepted", True), rv(2, False, "rejected", False),
              rv(3, False, "modified", False), rv(4, False, "ignored", False),   # 错误建议4条，1条被依赖
              rv(5, True, "accepted", True), rv(6, True, "rejected", False),
              rv(7, True, "modified", True), rv(8, True, "ignored", False)]      # 正确建议4条，1条被拒绝
        r, k, n, _ = R.over_reliance(rs)
        self.assertEqual((k, n), (1, 4))
        r, k, n, _ = R.under_reliance(rs)
        self.assertEqual((k, n), (1, 4))

    def test_wilson(self):
        lo, hi = R.wilson(51, 96)
        self.assertAlmostEqual(lo, 0.4322, places=3)
        self.assertAlmostEqual(hi, 0.6279, places=3)
        self.assertTrue(math.isnan(R.wilson(0, 0)[0]))

    def test_rubber_stamp_found(self):
        d = generate_reviews()
        flags = {u: R.rubber_stamp(v)["flag"] for u, v in R.by_user(d).items()}
        self.assertEqual([u for u, f in flags.items() if f], ["r08", "r09", "r10", "r11"])

    def test_small_sample_not_judged(self):
        self.assertIsNone(R.rubber_stamp([rv(1, True, "accepted", True, 1.0)])["flag"])


class TestAutonomy(unittest.TestCase):
    ok = dict(eval_margin=0.05, n_valid=200, correction_rate=0.2, over_upper=0.3,
              rollback_drill=True, review_capacity_ok=True)

    def test_upgrade_needs_all_conditions(self):
        self.assertTrue(A.upgrade_check(1, "reversible", A.Evidence(**self.ok))[0])
        bad = A.Evidence(**{**self.ok, "over_upper": 0.5})
        self.assertIn("过度依赖率区间上限偏高", A.upgrade_check(1, "reversible", bad)[1])

    def test_irreversible_capped_at_L2(self):
        self.assertFalse(A.upgrade_check(2, "irreversible", A.Evidence(**self.ok))[0])
        self.assertTrue(A.upgrade_check(1, "irreversible", A.Evidence(**self.ok))[0])

    def test_downgrade_then_slow_recovery(self):
        s = A.State(level=3)
        s.step("reversible", A.Evidence(**{**self.ok, "hard_fail": True}))
        self.assertEqual(s.level, 2)
        for _ in range(2):                                   # 恢复观察未满3个周期，不升级
            s.step("reversible", A.Evidence(**self.ok), approved_by_owner=True)
        self.assertEqual(s.level, 2)
        s.step("reversible", A.Evidence(**self.ok), approved_by_owner=True)
        self.assertEqual(s.level, 3)

    def test_upgrade_requires_owner_confirmation(self):
        s = A.State(level=1)
        s.step("reversible", A.Evidence(**self.ok))
        self.assertEqual(s.level, 1)


class TestRollout(unittest.TestCase):
    def test_pooled_mean_hides_failing_stratum(self):
        st = {"一班": dict(users=10, adoption=0.8, correction=0.2), "二班": dict(users=10, adoption=0.7, correction=0.25),
              "三班": dict(users=9, adoption=0.75, correction=0.5), "夜班": dict(users=3, adoption=0.9, correction=0.1)}
        g = {"adoption": (">=", 0.6), "correction": ("<=", 0.35)}
        rep = rollout.gate_report(st, g)
        self.assertEqual(rep["三班"][0], "未通过")
        self.assertEqual(rep["夜班"][0], "不足以判断")
        self.assertLessEqual(rollout.pooled(st, "correction"), 0.35 + 1e-9)   # 合并值达标
        self.assertFalse(rollout.can_expand(rep))


if __name__ == "__main__":
    unittest.main()
