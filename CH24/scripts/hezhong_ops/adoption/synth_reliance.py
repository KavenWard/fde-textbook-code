"""合成的复核记录：全部为示意数据。两类用户：认真复核者与橡皮图章式使用者。"""
import random

from .reliance import Review

N_CAREFUL, N_STAMP = 8, 4


def generate_reviews(seed=11, per_user=30, wrong_rate=0.20, planted_per_user=2):
    rng = random.Random(seed)
    out, k = [], 0
    for u in range(N_CAREFUL + N_STAMP):
        stamp = u >= N_CAREFUL
        user = f"r{u:02d}"
        items = [(rng.random() >= wrong_rate, False) for _ in range(per_user)]
        items += [(False, True)] * planted_per_user
        for correct, planted in items:
            k += 1
            x = rng.random()
            if stamp:
                p_rely = 0.95 if correct else 0.80
                sec = rng.lognormvariate(0.7, 0.4)       # 中位数约2秒
            else:
                p_rely = 0.88 if correct else 0.30
                sec = rng.lognormvariate(2.4 if not correct else 2.0, 0.5)
            if x < 0.04:
                action, kept = "ignored", False
            elif x < 0.04 + p_rely * 0.96:
                action, kept = ("accepted", True) if rng.random() < 0.8 else ("modified", True)
            else:
                action = rng.choice(("rejected", "rejected", "handoff", "modified"))
                kept = False
            out.append(Review(f"s{k:04d}", user, correct, action, kept, round(sec, 1), planted))
    return out
