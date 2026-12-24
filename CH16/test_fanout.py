from fanout import run_subtasks


def finisher(value):
    return lambda history: {"finish": value}


def writer(history):  # 子智能体试图调用写入工具
    return {"tool": "reserve_part", "args": {}}


def test_failed_subtask_is_reported_not_hidden():
    deciders = {"甲": finisher("甲的结论"), "乙": writer}
    r = run_subtasks(["甲", "乙"], deciders, {"read_ticket": lambda: 1}, 1000)
    assert r["results"] == {"甲": "甲的结论"}
    assert r["failed"] == {"乙": "工具不在允许集合内"} and not r["complete"]


def test_all_done():
    deciders = {"甲": finisher(1), "乙": finisher(2)}
    r = run_subtasks(["甲", "乙"], deciders, {}, 1000)
    assert r["complete"] and r["results"] == {"甲": 1, "乙": 2}
