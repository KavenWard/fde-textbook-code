def run_saga(steps, state):
    if state.get("status") in {"completed", "已补偿"}:
        return state
    if "failed_at" in state:
        return compensate(steps, state)
    done = state.setdefault("done", [])
    for name, forward, _ in steps:
        if name in done:
            continue
        try:
            forward()
            done.append(name)
        except Exception:
            state["failed_at"] = name
            return compensate(steps, state)
    state["status"] = "completed"
    return state
 
def compensate(steps, state, retries=2):
    undone = state.setdefault("compensated", [])
    todo = [s for s in reversed(steps)
            if s[0] in state["done"] and s[0] not in undone]
    for name, _, comp in todo:
        for _ in range(retries + 1):  # 补偿也有界重试
            try:
                comp()
                undone.append(name)
                break
            except Exception:
                pass
        else:  # 补偿失败，不掩盖
            state.update(status="补偿失败", stuck_at=name)
            return state
    state["status"] = "已补偿"
    return state
