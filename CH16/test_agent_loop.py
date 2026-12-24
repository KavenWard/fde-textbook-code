from agent_loop import run_agent

B = {"max_steps": 5, "max_seconds": 10, "max_tokens": 1000, "max_repeat": 2}
TOOLS = {"lookup": lambda q: f"result:{q}"}


def test_finish():
    steps = iter([{"tool": "lookup", "args": {"q": "a"}}, {"finish": "ok"}])
    r = run_agent(lambda h: next(steps), TOOLS, B)
    assert r["status"] == "done" and len(r["history"]) == 1


def test_repeat_detected():
    r = run_agent(lambda h: {"tool": "lookup", "args": {"q": "a"}}, TOOLS, B)
    assert r["status"] == "stopped" and r["reason"] == "重复动作"


def test_step_cap_when_args_vary():
    n = iter(range(100))  # 每次参数不同，重复检测不触发，由步数上限兜底
    r = run_agent(lambda h: {"tool": "lookup", "args": {"q": str(next(n))}}, TOOLS, B)
    assert r["reason"] == "超过最大步数" and len(r["history"]) == 5


def test_unknown_tool_and_token_budget():
    assert run_agent(lambda h: {"tool": "shell", "args": {}}, TOOLS, B)["reason"] == "工具不在允许集合内"
    n = iter(range(100))
    r = run_agent(lambda h: {"tool": "lookup", "args": {"q": str(next(n))}, "tokens": 600}, TOOLS, B)
    assert r["reason"] == "超过令牌预算"
