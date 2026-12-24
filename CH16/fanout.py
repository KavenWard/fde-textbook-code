from concurrent.futures import ThreadPoolExecutor
from agent_loop import run_agent


def run_subtasks(subtasks, deciders, read_tools, total_tokens):
    """并行运行只读子任务；预算均分，失败记录并保留"""
    share = {"max_steps": 8, "max_seconds": 30, "max_repeat": 2,
             "max_tokens": total_tokens // len(subtasks)}
    def one(name):
        return name, run_agent(deciders[name], read_tools, share)
    with ThreadPoolExecutor(max_workers=len(subtasks)) as pool:
        results = dict(pool.map(one, subtasks))
    ok = {k: v["result"] for k, v in results.items()
          if v["status"] == "done"}
    failed = {k: v["reason"] for k, v in results.items()
              if v["status"] != "done"}
    return {"results": ok, "failed": failed,   # 失败不被汇总掩盖
            "complete": not failed}
