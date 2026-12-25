# hezhong_ops/service/pipeline.py（示意）：取数→规则→换件意图→裁决
# 每个环节都完整执行，收集全部转交原因，再按固定优先级取主要原因。
from datetime import datetime

from ..models.pipeline import judge_ticket
from ..rules import core
from .fetch import FieldError, ReadError, fetch
from .response import REASONS, Handoff, Verdict

NEXT_STEP = {
    "read_failed": "信息技术部：检查取数账号对该工单的读取权限与接口状态",
    "field_invalid": "外场班组：补正所列字段后重新核对",
    "no_contract": "采购部：确认该设备是否纳入维保合同并补录合同记录",
    "deadline_param": "采购部：书面认定时限起点口径",
    "part_status_diverge": "库管：确认同一备件两行的实际状态并更正",
    "records_conflict": "库管：核对所列备件行与预留记录，确认备件归属",
    "swap_without_parts": "外场班组：确认是否需要换件，需要则补录备件申请",
    "model_failed": "值班主管：人工阅读工单描述，判断是否需要换件",
    "rule_error": "FDE小组：按异常信息排查；值班主管按原核对表处理该单",
}


def _handoff(ticket_id, seen, found, preliminary=None, basis=()):
    """found：{原因: 说明}。主要原因按优先级取，其余保留在初步判断中。"""
    main = min(found, key=REASONS.index)
    notes = [preliminary] if preliminary else []
    notes += [f"{r}：{found[r]}" for r in sorted(found, key=REASONS.index) if found[r]]
    return Verdict(ticket_id, "handoff", tuple(seen), basis=tuple(basis),
                   handoff=Handoff("；".join(notes) or None, main, NEXT_STEP[main]))


def check_ticket(ticket_id, source, now, *, params=None, words=None, hint_words=None,
                 model=None):
    """返回(Verdict, 运行记录)。now由调用方给出，规则不读系统时钟。"""
    trace = {"ticket_id": ticket_id, "temp_items": [], "model_record": None, "error": None}
    seen = ()
    try:
        params = params or core.load_params()
        words = core.load_words() if words is None else words
        hint_words = core.load_yaml("hint_words.yaml") if hint_words is None else hint_words
        try:
            snap = fetch(ticket_id, source)
        except ReadError as e:
            return _handoff(ticket_id, (), {"read_failed": str(e)}), trace
        except FieldError as e:
            return _handoff(ticket_id, (), {"field_invalid": f"字段{e.record_id}.{e.field}"}), trace
        seen = snap.seen
        return _decide(ticket_id, snap, now, params, words, hint_words, model, trace), trace
    except Exception as e:                  # 包括响应不变量不通过
        trace["error"] = f"{type(e).__name__}: {e}"
        return _handoff(ticket_id, seen, {"rule_error": type(e).__name__}), trace


def _decide(ticket_id, snap, now, params, words, hint_words, model, trace):
    found, cited, known = {}, set(), []
    text = snap.ticket["desc"]
    if params.clock_start == "opened_at":
        # TEMP:时限起点的暂用取值
        trace["temp_items"].append("时限起点的暂用取值")

    waiting = core.is_waiting(snap.parts.values())
    known.append(f"在等备件：{'是' if waiting else '否'}")

    deadline = None
    start = snap.ticket.get(params.clock_start) if params.clock_start in core.CLOCK_STARTS else None
    if not snap.contracts:
        found["no_contract"] = "无合同记录"
    if start is None:
        found["deadline_param"] = f"起点口径{params.clock_start!r}不可用"
    if snap.contracts and start:
        contract_id, contract = next(iter(snap.contracts.items()))
        cited.add(contract_id)
        deadline = core.deadline_status(start, now, contract["response_minutes"],
                                        params.near_minutes, snap.ticket.get("arrived_at"))
        known.append(f"时限：{deadline}")

    split = core.diverged(snap.parts)
    if split:
        found["part_status_diverge"] = "备件行" + "、".join(split)
        cited.update(split)
    pairs = core.conflicts(snap.parts, snap.reservations)
    if pairs:
        found["records_conflict"] = "、".join(f"{a}与{b}" for a, b in pairs)
        cited.update(x for pair in pairs for x in pair)

    no_parts = not snap.parts and not snap.reservations
    if params.model_enabled:
        _model_step(ticket_id, text, bool(snap.parts), model, trace, found, known)
    else:
        intent, hits = core.swap_intent(text, words)
        if any(w.get("temp") for w in hits):
            # TEMP:换件说法清单的补充
            trace["temp_items"].append("换件说法清单的补充")
        if intent != "no_swap" and no_parts:
            found["swap_without_parts"] = f"描述判为{intent}，无备件行与预留记录"
    if params.conservative_rule and no_parts and core.hints_parts(text, hint_words):
        # TEMP:保守转交规则
        trace["temp_items"].append("保守转交规则")
        found.setdefault("swap_without_parts", "描述暗示需要备件，无备件行与预留记录")

    cited.add(ticket_id)
    if found:
        return _handoff(ticket_id, snap.seen, found, "；".join(known), sorted(cited))
    if waiting:
        cited.update(k for k, p in snap.parts.items() if p["state"] == "未到库")
    else:
        cited.update(snap.parts)
    return Verdict(ticket_id, "flag" if waiting else "no_flag", snap.seen, waiting, deadline,
                   tuple(sorted(cited)))


def _model_step(ticket_id, text, has_parts, model, trace, found, known):
    """模型只能增加转交。调用或校验失败时，规则结果一并转交。"""
    if model is None:
        found["model_failed"] = "模型环节开启但没有可用渠道"
        return
    r = judge_ticket(ticket_id, text, model, has_part_rows=has_parts)
    trace["model_record"] = r["record"]
    if r["final_fails"]:
        found["model_failed"] = "、".join(r["final_fails"])
    elif r["verdict"] == "requires_swap" and not has_parts:
        found["swap_without_parts"] = "模型判为要求换件，无备件行"
    elif r["outcome"] == "handoff":
        # 表8-3：模型判为无法判断、建议转人工，归入模型环节失败
        found["model_failed"] = "模型判为无法判断或建议转人工"
    known.append(f"换件意图（模型）：{r['verdict']}")


def clock(fmt=core.FMT):
    """线上运行时以读取记录的时刻作为now。"""
    return datetime.now().strftime(fmt)
