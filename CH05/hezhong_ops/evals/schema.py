# hezhong_ops/evals/schema.py（评估集样本记录，示意）
from dataclasses import dataclass, field
from typing import Literal

@dataclass(frozen=True)
class EvalSample:
    sample_id: str                    # 如 "wo-0042"
    event_id: str                     # 同一事件共用，切分时整组移动
    origin: Literal["real", "reopened", "rewritten", "authored"]
    asof: str                         # 输入还原到的时点
    inputs: dict                      # 工单与关联记录（已脱敏）
    expected: dict                    # 期望行为，如 {"action": "flag"}
    basis: list[str]                  # 判定依据：记录或条款及其版本
    risk: Literal["normal", "high"]
    split: Literal["dev", "holdout"]
    labels: list[dict] = field(default_factory=list)  # 标签与理由
    adjudication: dict | None = None  # 裁定人、理由、日期
    uncertain: str = ""               # 仍含糊之处，空串表示没有
    added_in: str = "v1"              # 加入的评估集版本
