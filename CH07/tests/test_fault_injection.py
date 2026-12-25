# tests/test_fault_injection.py（示意）：用脚本化的替身注入故障
import json, pytest
from hezhong_ops.models.judge import judge, decide
T = "基带板卡故障，需更换"
def ok(**kw):
    d = {"evidence": "需更换", "verdict": "requires_swap", "need_human": False}
    return json.dumps({**d, **kw}, ensure_ascii=False)
class Scripted:                          # 按剧本依次返回，并记下调用次数
    def __init__(self, *script):
        self.script, self.calls = list(script), 0
    def __call__(self, prompt, deadline):
        self.calls += 1
        return self.script.pop(0)        # (原始输出, 失败原因)
BAD, FAKE = "{坏的", ok(evidence="需整板更换")    # 残缺文本；被改写的依据
CASES = [                                # (剧本, 期望调用次数, 期望去向)
    ([(ok(), None)], 1, "proceed"),
    ([(BAD, None), (ok(), None)], 2, "proceed"),     # 修复成功
    ([(BAD, None), (BAD, None)], 2, "handoff"),      # 修复仍失败
    ([(FAKE, None), (ok(), None)], 2, "proceed"),
    ([(FAKE, None), (FAKE, None)], 2, "handoff"),    # 依据被改写
    ([(None, "refusal")], 1, "handoff"),             # 拒答不重试
    ([(None, "truncated")], 1, "handoff"),
    ([(None, "timeout")], 1, "handoff"),
]
@pytest.mark.parametrize("script, n, outcome", CASES)
def test_fault(script, n, outcome):
    ch = Scripted(*script)
    d, first, final, _ = judge(T, 5.0, ch)
    assert ch.calls == n
    assert decide(False, d, final, True) == outcome
