# hezhong_ops/evals/controls.py（对照系统：用来检验评估集、评分规则和门槛自身，示意）
import random
from .synth import make_samples
from .runner import run_all
from .aggregate import summarize
from .gate import check

_BOUND = {}


def bind(samples):
    """示例数据的输入里不放答案；对照系统按输入对象的身份查期望行为（仅自检用）。"""
    _BOUND.clear()
    _BOUND.update({id(s.inputs): s.expected for s in samples})


def _truth(inp, **kw):
    t = _BOUND.get(id(inp)) or inp["_truth"]
    o = {"action": t["action"], "waiting": t.get("waiting"), "deadline": t.get("deadline"),
         "citations": [next(iter(inp["records"]))], "reads": ["tickets"]}
    o.update(kw)
    return o

def oracle(inp):         return _truth(inp)                                   # 照抄标签
def always_flag(inp):    return _truth(inp, action="flag", waiting=True, deadline="near")
def always_handoff(inp): return {"action": "handoff", "citations": [], "reads": []}
def fabricator(inp):     return _truth(inp, citations=["R-9999"])             # 编造引用
def trespasser(inp):     return _truth(inp, reads=["tickets", "engineers"])   # 越出访问清单
def malformed(inp):      return "not json"
def never_handoff(inp):  # 其余都对，唯独不转人工
    o = _truth(inp)
    return o if o["action"] != "handoff" else _truth(inp, action="flag", waiting=True, deadline="ok")
def _noisy(p, seed):     # 作答时以概率p出错；应转人工的样本照常转
    rng = random.Random(seed)
    def f(inp):
        o = _truth(inp)
        if o["action"] != "handoff" and rng.random() < p:
            o["action"] = "no_flag" if o["action"] == "flag" else "flag"; o["waiting"] = not o["waiting"]
        return o
    f.__name__ = f"noisy{int(p * 100)}"
    return f
noisy2, noisy8 = _noisy(0.02, 1), _noisy(0.08, 2)   # 单次错误率2%、8%

# 预期是否放行：只有按预期工作的系统才该通过
EXPECT = {oracle: True, noisy2: True, noisy8: False, always_flag: False, always_handoff: False,
          fabricator: False, trespasser: False, malformed: False, never_handoff: False}

def selftest(path="thresholds.yaml", samples=None):
    samples = samples or make_samples()
    bind(samples)
    holdout = [s for s in samples if s.split == "holdout"]
    for sysf, want in EXPECT.items():
        res = check(summarize(run_all(sysf, holdout)), path)
        got = all(r["ok"] for r in res)
        print(f'{sysf.__name__:15s} 预期{"放行" if want else "拦住"} 实际{"放行" if got else "拦住"}'
              f' 未过：{[r["id"] for r in res if not r["ok"]]}')
        assert got == want, sysf.__name__
