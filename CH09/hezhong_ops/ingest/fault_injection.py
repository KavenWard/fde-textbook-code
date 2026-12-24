"""在合成导出上注入八类故障，检查导入器的行为是否符合预期。

每个情形都在新的工作目录中先导入基准批次（2026-11-09 02:00），再导入注入后的文件。
结果由 run_all() 返回，供测试断言和书中表格使用。
"""
import csv
import shutil
import tempfile
from pathlib import Path

from .importer import Importer, CLASSES

EXPORT = Path(__file__).resolve().parents[2] / "data" / "synth_export" / "trouble_tickets.csv"
T0, T1 = "2026-11-09 02:00", "2026-11-10 02:00"


def _rows():
    with open(EXPORT, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _write(path, rows, head=None):
    head = head or list(rows[0].keys())
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=head)
        w.writeheader()
        w.writerows(rows)
    return path


def _base(tmp):
    imp = Importer(Path(tmp) / "w")
    imp.import_file(EXPORT, T0)
    return imp


def _clean_rows(imp):
    """基准批次中被接受的行（以已发布层为准），用于构造注入。"""
    pub = set(imp.published_digests())
    return [r for r in _rows() if r["ticket_id"] in pub]


def run_all():
    out = []

    def add(name, inject, expect, observed, ok):
        out.append({"name": name, "inject": inject, "expect": expect, "observed": observed, "ok": bool(ok)})

    with tempfile.TemporaryDirectory() as t:                                   # F1
        imp = _base(t)
        before = (imp.published_digests(), len(imp.versions()))
        rep = imp.import_file(EXPORT, T0)
        add("F1", "同一文件导入两次", "第二次不改变任何一层",
            rep["status"], rep["status"].startswith("批次已导入过") and before == (imp.published_digests(), len(imp.versions())))

    with tempfile.TemporaryDirectory() as t:                                   # F2
        imp = _base(t)
        n = len(imp.versions())
        rep = imp.import_file(_write(Path(t) / "f2.csv", list(reversed(_rows()))), T1)
        add("F2", "内容相同、行序不同的新文件", "全部按重放计，不产生第二份记录",
            f"重放{rep['重放']}，接受{rep['接受']}", rep["接受"] == 0 and len(imp.versions()) == n)

    with tempfile.TemporaryDirectory() as t:                                   # F3
        imp = _base(t)
        rows = _clean_rows(imp)
        for r in rows[:10]:
            r["status"], r["closed_at"] = "已关闭", "2026-12-31 23:59"
        before = imp.published_digests()
        rep = imp.import_file(_write(Path(t) / "f3.csv", rows), "2026-11-08 12:00")
        add("F3", "导出时点早于已有版本、10行内容不同的旧文件", "10行记为冲突，较新状态不被覆盖",
            f"冲突{rep['冲突']}", rep["冲突"] == 10 and imp.published_digests() == before)

    with tempfile.TemporaryDirectory() as t:                                   # F4
        imp = _base(t)
        rows = _clean_rows(imp)
        keys = []
        for r in [r for r in rows if r["status"] != "处理中"][:10]:
            r["status"], r["closed_at"] = "处理中", ""
            keys.append(r["ticket_id"])
        rep = imp.import_file(_write(Path(t) / "f4.csv", rows), T1)
        lat = imp.latest()
        add("F4", "导出时点较晚、10行内容不同的文件", "10行作为新版本接受，其余按重放",
            f"更新{rep['accepted_update']}，重放{rep['重放']}",
            rep["accepted_update"] == 10 and all(lat[k]["status"] == "处理中" for k in keys))

    with tempfile.TemporaryDirectory() as t:                                   # F5
        imp = _base(t)
        rows = _rows()
        for r in rows:
            r["customer_phone"] = "00000000"
        before = len(imp.versions())
        rep = imp.import_file(_write(Path(t) / "f5.csv", rows), T1)
        add("F5", "导出多出契约未登记的敏感列", "整批拒收，不进入任何一层",
            rep["status"], rep["status"] == "整批拒收" and len(imp.versions()) == before
            and not any(imp.find_traces("00000000")))

    with tempfile.TemporaryDirectory() as t:                                   # F6
        imp = _base(t)
        rows = _rows()
        short = rows[:2500]
        rep_a = imp.import_file(_write(Path(t) / "f6a.csv", short), T1)
        imp2 = Importer(Path(t) / "w2")
        imp2.import_file(EXPORT, T0)
        rep_b = imp2.import_file(_write(Path(t) / "f6b.csv", short), T1, expected_rows=3000)
        add("F6", "文件被截断，只剩2,500行", "有行数声明时整批拒收；没有声明则无法发现",
            f"无声明：{rep_a['status']}；有声明：{rep_b['status']}",
            rep_a["status"] == "已导入" and rep_b["status"] == "整批拒收")

    with tempfile.TemporaryDirectory() as t:                                   # F7
        imp = _base(t)
        rows = _clean_rows(imp)
        key = rows[0]["ticket_id"]
        imp.withdraw(key, "误开工单", "撤回-0001（示意）", "2026-11-09 15:00")
        rep = imp.import_file(_write(Path(t) / "f7.csv", rows), T1)
        add("F7", "已撤回的记录随旧文件再次出现", "按隔离处理，各层不再出现该键",
            f"墓碑命中{rep['tombstone_hits']}，隔离{rep['隔离']}",
            rep["tombstone_hits"] == 1 and key not in imp.published_digests() and imp.find_traces(key) == [])

    with tempfile.TemporaryDirectory() as t:                                   # F8
        imp = _base(t)
        qfile = next((Path(t) / "w" / "quarantine").glob("*.csv"))
        with open(qfile, encoding="utf-8", newline="") as f:
            lines = [int(r["line"]) for r in csv.DictReader(f) if "status不为空" in r["reasons"]]
        raw_rows = _rows()
        fixed = []
        for ln in lines:
            r = dict(raw_rows[ln - 2])
            r["status"] = "处理中"                                              # 假设经解释方确认后补全（示意）
            if r["closed_at"]:
                r["closed_at"] = ""
            fixed.append(r)
        rep = imp.import_file(_write(Path(t) / "f8.csv", fixed), T1)
        keys = [r["ticket_id"] for r in imp.versions()]
        add("F8", "修复后的隔离行重新导入", "作为新记录接受，不产生重复工单",
            f"接受{rep['接受']}，隔离{rep['隔离']}", rep["接受"] > 0 and len(keys) == len(set(keys)))
    return out


if __name__ == "__main__":
    for r in run_all():
        print(r["name"], "通过" if r["ok"] else "未通过", r["inject"], "->", r["observed"])
