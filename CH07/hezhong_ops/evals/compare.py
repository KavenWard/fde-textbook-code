# hezhong_ops/evals/compare.py（示意）：两次运行的配对比较
# 用法：python -m hezhong_ops.evals.compare out/R1_v1_records.jsonl out/R3_v2_records.jsonl
import json, sys

from .run_swap import compare


def main_rows(path):
    with open(path, encoding="utf-8") as f:
        return [r for r in map(json.loads, f) if r["group"] == "main"]


if __name__ == "__main__":
    print(json.dumps(compare(main_rows(sys.argv[1]), main_rows(sys.argv[2])),
                     ensure_ascii=False, indent=2))
