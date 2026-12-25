# hezhong_ops/models/validate.py（示意）：三道校验，返回失败类别
import json, unicodedata

from .schema import SWAP_INTENT_SCHEMA, VERDICTS

def _norm(s):        # 两边做同样的规范化，不做模糊匹配
    return "".join(unicodedata.normalize("NFKC", s).split())

def check_swap_intent(raw, ticket_text):
    """返回(结果, 失败类别列表)；列表为空表示通过。"""
    try:
        d = json.loads(raw)
    except ValueError:
        return None, ["parse"]
    if not isinstance(d, dict) or set(d) != set(SWAP_INTENT_SCHEMA["properties"]):
        return None, ["schema"]
    ev, vd, nh = d["evidence"], d["verdict"], d["need_human"]
    if (vd not in VERDICTS or not isinstance(nh, bool)
            or not (ev is None or isinstance(ev, str))):
        return None, ["schema"]
    fails = []
    if vd != "cannot_judge" and not ev:       # 有结论必须有依据
        fails.append("rule_no_evidence")
    if vd == "cannot_judge" and not nh:       # 无法判断必须转人工
        fails.append("rule_inconsistent")
    if ev and _norm(ev) not in _norm(ticket_text):
        fails.append("evidence_not_in_input")
    return d, fails
