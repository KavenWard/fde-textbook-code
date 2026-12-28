# 正文代码块13-9　引用校验与失败关闭
from .visibility import NO_ANSWER

def validate(answer, context_ids, registry, allow):
    """answer = {"claims": [{"text", "cites": [块标识], "quote": 原文片段或None}]}
    registry：块标识到当前登记记录；以当前状态为准，不以入库时的状态为准。"""
    bad = [] if answer["claims"] else [(-1, "没有可核验的断言")]
    for cid in context_ids:
        if cid not in registry or not allow(registry[cid]):
            bad.append((-1, "上下文包含当前不可使用的块"))
    for i, c in enumerate(answer["claims"]):
        if not c["cites"]:
            bad.append((i, "断言没有引用"))
        for cid in c["cites"]:
            m = registry.get(cid)
            if cid not in context_ids:
                bad.append((i, f"引用的块不在本次上下文：{cid}"))
            elif m is None or not allow(m):
                bad.append((i, f"块当前不可见或已撤回：{cid}"))
        if c.get("quote") and not any(
            c["quote"] in registry.get(cid, {}).get("text", "") for cid in c["cites"]):
            bad.append((i, "引用片段不在所引原文中"))
        if any(registry.get(cid, {}).get("requires_quote") for cid in c["cites"]) and not c.get("quote"):
            bad.append((i, "本类内容须提供原文摘录"))
    return not bad, bad

FAILED = "回答未通过引用校验，未予展示，已转人工处理。"

def render(answer, ok):
    """校验失败时关闭：不展示未通过的引用，也不展示依赖它们的断言。"""
    if answer.get("status") == "insufficient":
        return NO_ANSWER
    if not ok:
        return FAILED
    cite = lambda c: "，".join(c["cites"])
    return "\n".join(f'{c["text"]}［{cite(c)}］' for c in answer["claims"])
