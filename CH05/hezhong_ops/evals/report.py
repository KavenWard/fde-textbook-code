# hezhong_ops/evals/report.py（验收报告，示意）
def render(versions: dict, results: list[dict], limits: list[str]) -> str:
    L = ["# 验收报告", "",
         "版本：" + "；".join(f"{k}={v}" for k, v in versions.items()), "",
         "| 条款 | 指标 | 结果 | 是否通过 |", "|---|---|---|---|"]
    for r in results:
        L.append(f'| {r["id"]} | {r["metric"]} | {r["detail"]} | {"通过" if r["ok"] else "未通过"} |')
    L += ["", "结论：" + ("全部条款通过" if all(r["ok"] for r in results) else "有条款未通过，不予放行"), "",
          "本次评估未覆盖与已知局限："] + [f"- {x}" for x in limits]
    return "\n".join(L)
