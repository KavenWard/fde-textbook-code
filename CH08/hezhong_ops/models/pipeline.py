# hezhong_ops/models/pipeline.py（示意）：一张工单的换件意图判断，连同输入检查与调用记录
import time, uuid

from . import prompts
from .adapter import Request, call_with_budget
from .judge import decide, judge
from .record import CallRecord, input_hash, validation_of
from .schema import SWAP_INTENT_SCHEMA

MAX_CHARS = 500          # 描述超过此长度不截断、不送出，直接转人工（示意值）
TAGS = ("<ticket_text>", "</ticket_text>")


def judge_ticket(ticket_id, text, client, *, has_part_rows, rule_handoff=False,
                 budget=30.0, timeout=20.0, constrain=True, model_requested=None, base=1.0):
    """返回一行运行结果：去向、结论、失败类别、耗时与CallRecord。"""
    start = time.monotonic()
    notes, seen = [], []                       # seen：每次逻辑请求的响应与尝试类别

    def call(prompt, deadline):
        use_schema = constrain and getattr(client, "supports_schema", True)
        req = Request(prompt, SWAP_INTENT_SCHEMA if use_schema else None, timeout=timeout)
        resp, why, kinds = call_with_budget(client, req, deadline, base=base)
        seen.append((resp, kinds))
        if resp is None:
            return None, why
        if resp.stop != "ok":
            return None, resp.stop             # truncated或refusal，不重试
        return resp.text, None

    if not text.strip():
        d, first, final, repairs = None, ["empty_input"], ["empty_input"], 0
    elif len(text) > MAX_CHARS:
        d, first, final, repairs = None, ["input_too_long"], ["input_too_long"], 0
    else:
        if any(t in text for t in TAGS):
            notes.append("tags_removed")
        d, first, final, repairs = judge(text, start + budget, call)
    outcome = decide(rule_handoff, d, final, has_part_rows)
    latency = int((time.monotonic() - start) * 1000)
    resps = [r for r, _ in seen if r is not None]
    last = resps[-1] if resps else None
    record = CallRecord(
        call_id=uuid.uuid4().hex, ticket_id=ticket_id, input_hash=input_hash(text),
        model_requested=model_requested or getattr(client, "model", ""),
        model_reported=last.model_reported if last else "",
        prompt_version=prompts.TEMPLATE.version,
        output=last.text if last else None,
        validation=validation_of(final) if seen else "未校验",
        failure=final[0] if final else None,
        requests_sent=sum(len(k) for _, k in seen),
        input_tokens=sum(r.input_tokens for r in resps),
        output_tokens=sum(r.output_tokens for r in resps),
        latency_ms=latency, handed_off=outcome == "handoff")
    return {"outcome": outcome, "verdict": d["verdict"] if d else None,
            "first_fails": first or [], "final_fails": final, "repairs": repairs,
            "notes": notes, "latency_ms": latency, "record": record}
