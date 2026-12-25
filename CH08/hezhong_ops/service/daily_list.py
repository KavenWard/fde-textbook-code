# hezhong_ops/service/daily_list.py（示意）：按班次生成只读核对清单
# 用法：python -m hezhong_ops.service.daily_list --input 样本文件.jsonl --out out/list.csv
import argparse, csv, dataclasses, json, os

from ..versions import loaded_versions
from .fetch import RecordSource
from .pipeline import check_ticket, clock

COLUMNS = ["工单编号", "结论", "在等备件", "时限", "依据记录", "转交原因", "初步判断", "需谁补什么",
           "触发的临时项", "数据读取时刻", "生成时刻", "版本"]


def run_one(records, now, **kw):
    """版本字段由运行器写入，不由各环节自行填报。"""
    ticket_id = next(k for k, v in records.items() if v.get("type") == "ticket")
    verdict, trace = check_ticket(ticket_id, RecordSource(records), now, **kw)
    return dataclasses.replace(verdict, versions=loaded_versions(kw.get("params"))), trace


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="hezhong_ops/evals/data/synthetic/tickets.jsonl")
    ap.add_argument("--now", help="读取时刻；缺省时用样本自带的基准时刻")
    ap.add_argument("--out", default="out/daily_list.csv")
    a = ap.parse_args(argv)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.input, encoding="utf-8") as src, \
            open(a.out, "w", encoding="utf-8-sig", newline="") as dst:
        w = csv.writer(dst)
        w.writerow(COLUMNS)
        for line in src:
            inputs = json.loads(line)["inputs"]
            read_at = a.now or inputs["asof"]
            v, t = run_one(inputs["records"], read_at)
            h = v.handoff
            w.writerow([v.ticket_id, v.action, v.waiting, v.deadline, " ".join(v.basis),
                        h.reason if h else "", h.preliminary if h else "", h.next_step if h else "",
                        " ".join(t["temp_items"]), read_at, clock(),
                        json.dumps(v.versions, ensure_ascii=False)])
    print("清单：", a.out)


if __name__ == "__main__":
    main()
