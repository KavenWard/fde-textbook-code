# hezhong_ops/service/feedback.py（示意）：操作日志与更正记录（8.4）。只追加，不回写源系统。
import json, os
from datetime import datetime

ACTIONS = ("打开", "确认", "更正", "跳过")


def record(log_path, role, verdict, action, *, correction=None, snapshot=None):
    if action not in ACTIONS:
        raise ValueError("动作不合法")
    if action == "更正" and (not correction or snapshot is None):
        raise ValueError("更正须附更正内容与当时的输入快照")
    line = {"time": datetime.now().isoformat(timespec="seconds"), "role": role,
            "ticket_id": verdict.ticket_id, "action": action, "versions": verdict.versions}
    if action == "更正":
        line.update(correction=correction, snapshot=snapshot, status="候选样本，待裁定")
    os.makedirs(os.path.dirname(log_path) or ".", exist_ok=True)
    with open(log_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")
    return line
