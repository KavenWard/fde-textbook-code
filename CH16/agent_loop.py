import json, time
 
 
def run_agent(decide, tools, budget):
    """decide返回动作或finish，并提供本次实际tokens用量"""
    history, seen, tokens, t0 = [], {}, 0, time.monotonic()
    def stop(reason):  # 统一的失败出口，交给人工
        return {"status": "stopped", "reason": reason,
                "history": history}
    for _ in range(budget["max_steps"]):
        if time.monotonic() - t0 >= budget["max_seconds"]:
            return stop("超过总时限")
        if tokens >= budget["max_tokens"]:
            return stop("超过令牌预算")
        act = decide(history)
        tokens += act.get("tokens", 0)
        if tokens > budget["max_tokens"]:
            return stop("超过令牌预算")
        if time.monotonic() - t0 >= budget["max_seconds"]:
            return stop("超过总时限")
        if "finish" in act:
            return {"status": "done", "history": history,
                    "result": act["finish"]}
        if act["tool"] not in tools:
            return stop("工具不在允许集合内")
        args = json.dumps(act["args"], sort_keys=True)
        key = (act["tool"], args)
        seen[key] = seen.get(key, 0) + 1
        if seen[key] > budget["max_repeat"]:
            return stop("重复动作")
        # 仅执行经过预算检查的动作
        out = tools[act["tool"]](**act["args"])
        history.append((act["tool"], act["args"], out))
    return stop("超过最大步数")
