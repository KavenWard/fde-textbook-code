# hezhong_ops/evals/graders_report.py（复盘报告的要素评分，示意）
# 输出约定：{"timeline": [记录编号...], "root_cause": "...", "citations": [记录编号...]}
def grade_report(sample, out) -> dict:
    exp, recs = sample.expected, sample.inputs["records"]
    if not (isinstance(out, dict) and isinstance(out.get("timeline"), list)
            and isinstance(out.get("citations"), list)):
        return {"parse": False}
    key = [i for i in out["timeline"] if i in exp["timeline"]]          # 只看关键事件的先后
    return {"parse": True,
            "timeline": key == exp["timeline"],                           # 缺一件或次序错都不过
            "root_cause": out.get("root_cause") == exp["root_cause"],
            "evidence": set(exp["evidence"]) <= set(out["citations"]),
            "citation_exists": all(c in recs for c in out["citations"] + out["timeline"])}


def passed(g: dict) -> bool:
    """关键要素（根因与证据出处）全过，且引用都存在，才算这份报告通过。"""
    return bool(g.get("parse") and g["root_cause"] and g["evidence"] and g["citation_exists"])
