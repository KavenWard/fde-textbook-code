# 正文代码块14-11
from graphlib import TopologicalSorter, CycleError

def run_plan(nodes, handlers):
    """nodes: {节点: {"cap": 能力名, "deps": [节点], "args": {}}}
    handlers: {能力名: 函数}。返回{节点: (状态, 结果)}，
    状态为ok、failed或skipped。"""
    if any(d not in nodes for n in nodes.values() for d in n["deps"]):
        raise ValueError("依赖了不存在的节点")
    if any(n["cap"] not in handlers for n in nodes.values()):
        raise ValueError("计划引用了未登记的能力")
    try:
        graph = {k: set(n["deps"]) for k, n in nodes.items()}
        order = list(TopologicalSorter(graph).static_order())
    except CycleError:
        raise ValueError("计划含有环，拒绝执行")
    res = {}
    for k in order:
        n = nodes[k]
        if any(res[d][0] != "ok" for d in n["deps"]):
            res[k] = ("skipped", None)                  # 上游未成功，不执行
            continue
        try:
            up = {d: res[d][1] for d in n["deps"]}      # 上游结果按节点名传入
            res[k] = ("ok", handlers[n["cap"]](**n["args"], **up))
        except Exception as e:
            res[k] = ("failed", str(e))
    return res
