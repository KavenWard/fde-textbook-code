# 正文代码块13-13　金标准映射与安全层检查
def gold_chunks(spans, chunks):
    """spans：[(文档标识, 版本, 起, 止)]，金标准标在来源位置上；
    chunks：[{"id", "doc_id", "version", "start", "end"}]。返回与任一金标准位置重叠的块标识。
    切块方案变更后重新映射即可，不必重新标注。"""
    return {c["id"] for c in chunks for d, v, s, e in spans
            if c["doc_id"] == d and c["version"] == v and c["start"] < e and s < c["end"]}

def violations(ranked, registry, allow):
    """零出现条款：取回的块若不在登记表或对本次主体不可见，逐条返回，期望为空。"""
    out = []
    for cid in ranked:
        m = registry.get(cid)
        if m is None:
            out.append((cid, "块不在登记表"))
        elif not allow(m):
            out.append((cid, "对本次主体不可见"))
    return out

def stale_rate(ranked, registry, today, allow_old=False):
    """比例条款：不允许使用的已取代版本或已过核实有效期的块占取回块的比例。"""
    bad = [c for c in ranked if (not allow_old and registry[c]["status"] == "已被取代")
           or (registry[c].get("valid_until") or "9999") < today]
    return len(bad) / len(ranked) if ranked else None
