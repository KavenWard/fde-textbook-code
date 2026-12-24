import sys, datetime as dt; sys.path.insert(0, "/home/claude/ch10")
from hezhong_ops.evals.compare import compare
from hezhong_ops.evals.stats import wilson
t = dt.datetime(2026, 11, 1)
cases = [
 ("行序不同，不要求次序", compare(["a", "b"], [(1, 2), (3, 4)], ["a", "b"], [(3, 4), (1, 2)]), True),
 ("行序不同，要求次序", compare(["a", "b"], [(1, 2), (3, 4)], ["a", "b"], [(3, 4), (1, 2)], True), False),
 ("列序不同", compare(["b", "a"], [(2, 1)], ["a", "b"], [(1, 2)]), True),
 ("重复行数不同", compare(["a"], [(1,), (1,)], ["a"], [(1,)]), False),
 ("浮点两位", compare(["a"], [(0.333,)], ["a"], [(0.331,)]), True),
 ("浮点不同", compare(["a"], [(0.34,)], ["a"], [(0.33,)]), False),
 ("空值与0", compare(["a"], [(None,)], ["a"], [(0,)]), False),
 ("空值与空串", compare(["a"], [(None,)], ["a"], [("",)]), False),
 ("多余的列", compare(["a", "b"], [(1, 2)], ["a"], [(1,)]), False),
 ("缺少的列", compare(["a"], [(1,)], ["a", "b"], [(1, 2)]), False),
 ("时间戳相同", compare(["a"], [(t,)], ["a"], [(t,)]), True),
]
bad = 0
for name, (ok, why), want in cases:
    flag = "通过" if ok == want else "失败"; bad += ok != want
    print(f"{flag}  {name}  实际={ok} {why}")
print("比对函数用例", len(cases), "条，失败", bad)
for k, n in [(30, 30), (29, 30), (73, 73), (0, 48), (47, 49)]:
    lo, hi = wilson(k, n); print(f"Wilson {k}/{n}: [{lo:.3f}, {hi:.3f}]")
