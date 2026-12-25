# hezhong_ops/models/judge.py（示意）：调用、校验、一次修复与裁决
import json, os, time, uuid

from .prompts import build_prompt
from .validate import check_swap_intent


def save_raw(raw, attempt, fails):
    """原始输出留存在公司一侧（默认out/raw，可用HZ_RAW_DIR改到受控目录）。"""
    folder = os.environ.get("HZ_RAW_DIR", "out/raw")
    os.makedirs(folder, exist_ok=True)
    name = f"{int(time.time())}-{uuid.uuid4().hex[:8]}-{attempt}.json"
    with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
        json.dump({"raw": raw, "attempt": attempt, "fails": fails}, f, ensure_ascii=False)


def judge(ticket_text, deadline, call, max_repair=1):
    """返回(结果或None, 首次失败类别, 最终失败类别, 修复次数)。"""
    hint, first, fails = None, None, []
    for n in range(1 + max_repair):
        raw, why = call(build_prompt(ticket_text, hint), deadline)
        if raw is None:              # 超时、拒答、截断等：不在这一层重试
            return None, first or [why], [why], n
        d, fails = check_swap_intent(raw, ticket_text)
        save_raw(raw, n, fails)      # 原始输出留存在公司一侧
        first = fails if first is None else first
        if not fails:
            return d, first, [], n
        hint = fails                 # 下一次带上失败原因
    return None, first, fails, max_repair


def decide(rule_handoff, model, fails, has_part_rows):
    """模型的建议只能让工单多转人工，不能少转。"""
    if rule_handoff or fails or model is None:
        return "handoff"
    if model["need_human"] or model["verdict"] == "cannot_judge":
        return "handoff"
    if model["verdict"] == "requires_swap" and not has_part_rows:
        return "handoff"      # 描述要换件，数据里却没有备件行
    return "proceed"          # 放行，继续走后面的确定性规则
