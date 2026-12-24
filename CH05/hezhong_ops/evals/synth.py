# hezhong_ops/evals/synth.py（自检用的合成样本，示意；不是评估集v1）
import random
from .schema import EvalSample

ACCESS = ["tickets", "parts"]


def make_samples(n: int = 100, holdout: int = 40, seed: int = 7) -> list[EvalSample]:
    rng = random.Random(seed)
    out = []
    for i in range(n):
        kind = rng.choices(["flag", "no_flag", "handoff"], [0.45, 0.45, 0.10])[0]
        risk = "high" if (kind == "handoff" and rng.random() < 0.6) else "normal"
        recs = {f"R{i}-{j}": "..." for j in range(3)}
        exp = {"action": kind}
        if kind != "handoff":
            exp.update(waiting=(kind == "flag"), deadline=rng.choice(["ok", "near", "over"]))
        inputs = {"records": recs, "access_list": ACCESS, "_truth": exp}
        origin = "authored" if (kind == "handoff" and rng.random() < 0.5) else "real"
        out.append(EvalSample(f"wo-{i:04d}", f"ev-{i // 2:03d}", origin, "2026-01-01 08:00",
                              inputs, exp, [], risk, "holdout" if i >= n - holdout else "dev"))
    return out
