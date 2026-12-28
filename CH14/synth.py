"""14.9实验的合成数据。固定随机种子，有意加入重复、乱序、迟到和缺时区声明的记录。
运行：python synth.py　生成data/。全部内容为虚构。"""
import csv
import json
import random
from datetime import datetime, timedelta
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
SEED = 20261109


def build(data=DATA):
    rnd = random.Random(SEED)
    data = Path(data)
    data.mkdir(exist_ok=True)

    def table(name, head, rows):
        with open(data / name, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(head)
            w.writerows(rows)

    table("register.csv", ["site_id"], [["HZ-S-E-0173"], ["HZ-S-E-0052"]])
    t0 = datetime(2026, 11, 3, 8, 0, 0)
    fmt = lambda t: t.strftime("%Y-%m-%d %H:%M:%S")
    rows = []
    for k, (m, act) in enumerate([(0, "raise"), (1, "raise"), (20, "clear"), (22, "raise"),
                                  (540, "clear")], 1):
        rows.append(["noc", f"A-{k:03d}", "E173", "链路中断", act,
                     fmt(t0 + timedelta(minutes=m, seconds=rnd.randrange(50)))])
    rows.append(list(rows[2]))                          # 重复导入
    rows.append(["legacy", "L-001", "东区173站", "温度高", "raise", fmt(t0)])   # 无时区声明
    rnd.shuffle(rows)                                   # 乱序
    table("alarms.csv", ["source", "source_key", "site_raw", "type", "action", "local_time"], rows)
    table("spares.csv", ["ticket_id", "part", "wait_from", "wait_to"],
          [["TT-2026000601", "P-30218", "2026-11-03 10:00:00", "2026-11-03 12:30:00"],
           ["TT-2026000601", "现场授权", "2026-11-03 12:00:00", "2026-11-03 13:00:00"]])
    table("tickets.csv", ["ticket_id", "site_raw", "note"],
          [["TT-2026000601", "东区173站", "数据库显示备件已到库，工单文字写尚未收到。"]])
    (data / "timezones.json").write_text(          # legacy故意不登记
        json.dumps({"noc": "Asia/Shanghai", "tickets": "Asia/Shanghai"}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    build()
    print(f"已写入{DATA}")
