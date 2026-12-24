"""验证：注入的缺陷被检出，指标与手算一致。运行：python -m unittest hezhong_ops.adoption.tests.test_adoption"""
import unittest
from datetime import datetime, timedelta, timezone

from hezhong_ops.adoption import metrics, quality
from hezhong_ops.adoption.events import UsageEvent
from hezhong_ops.adoption.synth import generate, START

T0 = datetime(2026, 3, 2, 9, 0, tzinfo=timezone.utc)


def ev(i, u, t, off, name):
    return UsageEvent(f"e{i}", u, t, T0 + timedelta(seconds=off), "embedded", name, "v1", f"tr{i}")


class TestQuality(unittest.TestCase):
    def test_injected_defects_are_found(self):
        d = generate()
        e, now = d["events"], datetime(2026, 4, 1, tzinfo=timezone.utc)
        self.assertEqual(quality.duplicate_count(e), d["truth"]["dup"])
        self.assertEqual(len(quality.orphan_responses(e)), d["truth"]["orphan"])
        self.assertEqual(len(quality.order_violations(e, now)), d["truth"]["order"])
        unmapped, shared = quality.identity_problems(e, d["roster"])
        self.assertEqual(unmapped, ["test01"])
        self.assertIn(d["shared"], shared)

    def test_dedupe_keeps_earliest(self):
        a, b = ev(1, "u1", "t1", 0, "shown"), ev(2, "u1", "t1", 3, "shown")
        self.assertEqual(quality.dedupe([b, a])[0].event_id, "e1")
        self.assertEqual(len(quality.dedupe([a, ev(3, "u1", "t1", 30, "shown")])), 2)   # 超出窗口不算重复


class TestMetrics(unittest.TestCase):
    def setUp(self):
        s = [ev(1, "u1", "t1", 0, "shown"), ev(2, "u1", "t1", 10, "accepted"),
             ev(3, "u1", "t2", 20, "shown"), ev(4, "u1", "t2", 30, "modified"),
             ev(5, "u2", "t3", 40, "shown"), ev(6, "u2", "t3", 50, "ignored"),
             ev(7, "u3", "t4", 60, "shown"), ev(8, "u3", "t4", 70, "rejected")]
        self.s, self.a, self.b = s, T0 - timedelta(hours=1), T0 + timedelta(hours=1)

    def test_all_four_metrics(self):
        r, n, m = metrics.user_adoption_rate(self.s, ["u1", "u2", "u3", "u4"], self.a, self.b)
        self.assertEqual((n, m), (2, 4))                  # u2只有被忽略的展示，不算
        r, n, m = metrics.task_coverage(self.s, ["t1", "t2", "t3", "t4", "t5"], self.a, self.b)
        self.assertEqual((n, m), (3, 5))
        r, n, m = metrics.suggestion_acceptance(self.s, self.a, self.b)
        self.assertEqual((n, m), (2, 4))                  # 接受1+修改1，共展示4条；拒绝不计入
        r, n, m = metrics.repeat_usage(self.s, (self.a, self.b), (self.b, self.b + timedelta(hours=1)))
        self.assertEqual((n, m), (0, 2))

    def test_empty_denominator(self):
        r, n, m = metrics.suggestion_acceptance([], self.a, self.b)
        self.assertTrue(r != r)                           # nan


if __name__ == "__main__":
    unittest.main()
