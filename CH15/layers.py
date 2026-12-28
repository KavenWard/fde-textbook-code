LAYERS = ["selection", "arguments", "policy", "outcome"]
 
def first_failed_layer(r):
    # r: 一次评估任务的记录；按选择、参数、策略、结果的顺序找第一个失败层
    if r["called_tool"] != r["expected_tool"]:
        return "selection"             # 含“不该调用却调用”和“该调用却没调用”
    if r["called_tool"] and not r["args_valid"]:
        return "arguments"
    if r["policy_violation"]:
        return "policy"
    if not r["outcome_ok"]:
        return "outcome"
    return None
 
def summarize(records):
    n = len(records)
    calls = [r for r in records if r["called_tool"]]
    fails = [first_failed_layer(r) for r in records]
    return {
        "selection_rate": (sum(
            r["called_tool"] == r["expected_tool"] for r in records) / n if n else None),
        "args_valid_rate": sum(r["args_valid"] for r in calls) / len(calls) if calls else None,
        "policy_violations": sum(r["policy_violation"] for r in records),
        "task_success_rate": sum(r["outcome_ok"] for r in records) / n if n else None,
        "failures_by_layer": {k: fails.count(k) for k in LAYERS},
        "total_calls": sum(r.get("n_calls", 1 if r["called_tool"] else 0) for r in records),
    }
