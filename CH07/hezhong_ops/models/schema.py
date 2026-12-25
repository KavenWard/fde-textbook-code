# hezhong_ops/models/schema.py（示意）：换件意图判断的输出模式
SCHEMA_VERSION = "swap_intent.v1"
VERDICTS = ("requires_swap", "no_swap", "cannot_judge")

SWAP_INTENT_SCHEMA = {
    "type": "object",
    "properties": {          # 字段顺序即生成顺序：依据在前，结论在后
        "evidence": {"type": ["string", "null"]},
        "verdict": {"type": "string", "enum": list(VERDICTS)},
        "need_human": {"type": "boolean"},
    },
    "required": ["evidence", "verdict", "need_human"],
    "additionalProperties": False,
}
