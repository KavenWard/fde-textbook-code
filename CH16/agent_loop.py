import json, time


def run_agent(decide, tools, budget):
    """decide(history)返回{"tool":,"args":,"tokens":}或{"finish":}"""
    history, seen, tokens, t0 = [], {}, 0, time.monotonic()
    def stop(reason):  # 统一的失败出口，交给人工
        return {"status": "stopped", "reason": reason,
                "history": history}
    for _ in range(budget["max_steps"]):
        if time.monotonic() - t0 > budget["max_seconds"]:
            return stop("超过总时限")
        if tokens > budget["max_tokens"]:
            return stop("超过令牌预算")
        act = decide(history)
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
        tokens += act.get("tokens", 0)
        out = tools[act["tool"]](**act["args"])
        history.append((act["tool"], act["args"], out))
    return stop("超过最大步数")
