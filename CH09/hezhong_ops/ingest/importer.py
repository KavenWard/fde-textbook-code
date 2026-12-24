"""导入：三层留存、逐行分类、幂等重放、撤回与删除、对账。

目录布局（工作目录下）：
  raw/          原始留存：收到的文件原样保存，附清单；处理流程不修改，只有删除可以改写
  validated/    已校验：被接受的各个版本（追加写入）
  quarantine/   隔离记录：只存批次、行号、违反的条款，不复制整行
  conflicts/    冲突记录：同上
  published/    已发布：由已校验层和墓碑登记生成，可随时删除重建
  reports/      每个批次一份导入报告
  tombstones.csv  撤回与删除登记：只存键、时间、原因、依据编号，不存内容
"""
import csv
import hashlib
import json
from pathlib import Path

from . import contract as ctr

CONTRACT = Path(__file__).resolve().parent / "contracts" / "trouble_tickets_export.yaml"
CLASSES = ("接受", "重放", "冲突", "隔离")
PLACEHOLDER = "[已删除]"
META = ["row_digest", "batch_id", "export_time", "flags"]


def row_digest(contract, row):
    values = [row[f["name"]] for f in contract["fields"]]
    return hashlib.sha256(json.dumps(values, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def classify(contract, rows, results, latest, tombstones, export_time):
    """逐行分类的纯函数，不读写文件。

    latest：已校验层中每个键的最新版本 {键: {"row_digest":..., "export_time":...}}
    返回 (labels, reasons, flags)；每一行恰好得到一个类别。
    """
    key = next(f["name"] for f in contract["fields"] if f.get("key"))
    digest = [row_digest(contract, r) for r in rows]
    err, warn, key_bad = {}, {}, set()
    for res in results:
        if res.kind != "row":
            continue
        for i in res.rows:
            (err if res.severity == "error" else warn).setdefault(i, []).append(res.rule)
            if res.field == key:
                key_bad.add(i)
    labels, reasons = [None] * len(rows), [[] for _ in rows]

    def put(i, label, why):
        labels[i], reasons[i] = label, list(why)

    groups = {}
    for i, r in enumerate(rows):
        if r[key] and r[key] in tombstones:
            put(i, "隔离", ["已撤回（墓碑登记）"])
        elif i in key_bad:
            put(i, "隔离", err[i])
        else:
            groups.setdefault(r[key], []).append(i)
    for k, idx in groups.items():
        if len({digest[i] for i in idx}) > 1:                      # 同一批次内同一键、内容不同
            for i in idx:
                put(i, "冲突", ["同一批次内同一键的内容不同"])
            continue
        first, rest = idx[0], idx[1:]
        if first in err:                                            # 内容相同的各行，逐条款判定也相同
            for i in idx:
                put(i, "隔离", err[first])
            continue
        for i in rest:
            put(i, "重放", ["同一批次内重复，内容相同"])
        old = latest.get(k)
        if old is None:
            put(first, "接受", ["新增"])
        elif old["row_digest"] == digest[first]:
            put(first, "重放", ["与已有版本相同"])
        elif export_time > old["export_time"]:
            put(first, "接受", ["更新"])
        else:
            put(first, "冲突", ["导出时点不晚于已有版本"])
    flags = {i: warn.get(i, []) for i in range(len(rows))}
    return labels, reasons, flags


def _write_csv(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def _read_csv(path):
    if not Path(path).exists():
        return []
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


class Importer:
    def __init__(self, workdir, contract_path=CONTRACT):
        self.dir = Path(workdir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.contract = ctr.load_contract(contract_path)
        self.names = [f["name"] for f in self.contract["fields"]]
        self.key = next(f["name"] for f in self.contract["fields"] if f.get("key"))

    # ---- 读取状态 ----
    def tombstones(self):
        return {r["ticket_id"] for r in _read_csv(self.dir / "tombstones.csv")}

    def versions(self):
        return _read_csv(self.dir / "validated" / "tickets.csv")

    def latest(self):
        out = {}
        for r in self.versions():                       # 追加顺序即导入顺序；以导出时点最晚者为准
            old = out.get(r[self.key])
            if old is None or r["export_time"] >= old["export_time"]:
                out[r[self.key]] = r
        return out

    # ---- 导入 ----
    def import_file(self, path, export_time, expected_rows=None):
        data = Path(path).read_bytes()
        batch = hashlib.sha256(data).hexdigest()[:16]
        base = {"batch_id": batch, "file": Path(path).name, "export_time": export_time,
                "contract_version": self.contract["version"]}
        if (self.dir / "raw" / f"{batch}.csv").exists():
            return self._report({**base, "status": "批次已导入过，未重复处理"})
        rows = ctr.read_rows(path)
        header = list(rows[0].keys()) if rows else []
        hdr = ctr.check_header(self.contract, header)
        short = expected_rows is not None and expected_rows != len(rows)     # 导出方声明的行数与实际不符
        if not rows or hdr["missing"] or hdr["extra"] or short:   # 批次级检查：整批拒收，不进入任何一层
            return self._report({**base, "status": "整批拒收", "missing_columns": hdr["missing"],
                                 "extra_columns": hdr["extra"], "input_rows": len(rows),
                                 "expected_rows": expected_rows})
        raw = self.dir / "raw"
        raw.mkdir(exist_ok=True)
        (raw / f"{batch}.csv").write_bytes(data)
        results = ctr.check_rows(self.contract, rows)
        tomb = self.tombstones()
        labels, reasons, flags = classify(self.contract, rows, results, self.latest(), tomb, export_time)
        accepted, quar, conf = [], [], []
        for i, r in enumerate(rows):
            line = i + 2                                      # 第1行是表头
            hit = bool(r[self.key]) and r[self.key] in tomb
            if labels[i] == "接受":
                accepted.append([r[n] for n in self.names] + [row_digest(self.contract, r), batch, export_time,
                                                              ";".join(flags[i])])
            elif labels[i] == "隔离":
                quar.append([batch, line, "" if hit else r[self.key], ";".join(reasons[i])])
            elif labels[i] == "冲突":
                conf.append([batch, line, r[self.key], ";".join(reasons[i])])
        self._append(self.dir / "validated" / "tickets.csv", self.names + META, accepted)
        if quar:
            _write_csv(self.dir / "quarantine" / f"{batch}.csv", ["batch_id", "line", "ticket_id", "reasons"], quar)
        if conf:
            _write_csv(self.dir / "conflicts" / f"{batch}.csv", ["batch_id", "line", "ticket_id", "reason"], conf)
        manifest = {**base, "rows": len(rows), "sha256": hashlib.sha256(data).hexdigest()}
        (raw / f"{batch}.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
        hits = sorted({r[self.key] for r in rows if r[self.key] and r[self.key] in tomb})
        if hits:
            self._redact_raw(hits)
        count = {c: labels.count(c) for c in CLASSES}
        why_q, flag_n = {}, {}
        for i in range(len(rows)):
            if labels[i] == "隔离":
                for w in reasons[i]:
                    why_q[w] = why_q.get(w, 0) + 1
            if labels[i] == "接受":
                for w in flags[i]:
                    flag_n[w] = flag_n.get(w, 0) + 1
        report = {**base, "status": "已导入", "input_rows": len(rows), **count,
                  "reconciled": len(rows) == sum(count.values()),
                  "accepted_new": sum(1 for i in range(len(rows)) if labels[i] == "接受" and reasons[i] == ["新增"]),
                  "accepted_update": sum(1 for i in range(len(rows)) if labels[i] == "接受" and reasons[i] == ["更新"]),
                  "quarantine_reasons": why_q, "warn_flags": flag_n, "tombstone_hits": len(hits)}
        self.publish()
        return self._report(report)

    def _append(self, path, header, rows):
        if not rows:
            return
        new = not path.exists()
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(header)
            w.writerows(rows)

    def _report(self, rep):
        out = self.dir / "reports"
        out.mkdir(exist_ok=True)
        (out / f"{rep['batch_id']}_{rep['export_time'].replace(' ', 'T').replace(':', '')}.json").write_text(
            json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
        return rep

    # ---- 发布与重建 ----
    def publish(self):
        """已发布层 = 每个键的最新版本，去掉墓碑登记的键。可随时删除后重建。"""
        tomb = self.tombstones()
        rows = [r for k, r in sorted(self.latest().items()) if k not in tomb]
        _write_csv(self.dir / "published" / "tickets.csv", self.names + ["flags"],
                   [[r[n] for n in self.names] + [r["flags"]] for r in rows])
        return len(rows)

    def published_digests(self):
        return {r[self.key]: row_digest(self.contract, r) for r in _read_csv(self.dir / "published" / "tickets.csv")}

    def rebuild(self):
        """只用原始留存和墓碑登记重放全部批次，返回与已发布层同形式的 {键: 摘要}。"""
        tomb = self.tombstones()
        batches = sorted(((json.loads(p.read_text(encoding="utf-8"))["export_time"], p.stem)
                          for p in (self.dir / "raw").glob("*.json")))
        latest = {}
        for export_time, batch in batches:
            rows = ctr.read_rows(self.dir / "raw" / f"{batch}.csv")
            results = ctr.check_rows(self.contract, rows)
            labels, _, _ = classify(self.contract, rows, results, latest, tomb, export_time)
            for i, r in enumerate(rows):
                if labels[i] == "接受":
                    latest[r[self.key]] = {"row_digest": row_digest(self.contract, r), "export_time": export_time}
        return {k: v["row_digest"] for k, v in latest.items() if k not in tomb}

    # ---- 撤回与删除 ----
    def withdraw(self, ticket_id, reason, reference, when):
        """登记墓碑，并清除各层中该键的内容；之后只有墓碑登记里留有这个键。"""
        if ticket_id not in self.tombstones():
            self._append(self.dir / "tombstones.csv", ["ticket_id", "withdrawn_at", "reason", "reference"],
                         [[ticket_id, when, reason, reference]])
        self._purge(ticket_id)
        self.publish()

    def reapply_tombstones(self):
        """从备份恢复任何一层之后必须执行：把墓碑登记再作用到各层，返回处理的键数。"""
        keys = sorted(self.tombstones())
        for k in keys:
            self._purge(k)
        self.publish()
        return len(keys)

    def _purge(self, ticket_id):
        kept = [r for r in self.versions() if r[self.key] != ticket_id]
        _write_csv(self.dir / "validated" / "tickets.csv", self.names + META,
                   [[r[n] for n in self.names + META] for r in kept])
        for folder in ("quarantine", "conflicts"):
            for p in (self.dir / folder).glob("*.csv"):
                rows = [r for r in _read_csv(p) if r["ticket_id"] != ticket_id]
                if rows:
                    _write_csv(p, list(rows[0].keys()), [list(r.values()) for r in rows])
                else:
                    p.unlink()
        self._redact_raw([ticket_id])

    def _redact_raw(self, keys):
        """改写原始留存中含有这些键的行：行位置保留，内容替换为占位。这是唯一允许改写原始层的操作。"""
        keys = set(keys)
        for p in (self.dir / "raw").glob("*.csv"):
            with open(p, encoding="utf-8", newline="") as f:
                table = list(csv.reader(f))
            col = table[0].index(self.key)
            n = 0
            for row in table[1:]:
                if row[col] in keys:
                    row[:] = [PLACEHOLDER] + [""] * (len(row) - 1)
                    n += 1
            if n:
                with open(p, "w", encoding="utf-8", newline="") as f:
                    csv.writer(f).writerows(table)
                m = p.with_suffix(".json")
                info = json.loads(m.read_text(encoding="utf-8"))
                info.setdefault("redactions", []).append(
                    {"rows": n, "sha256_after": hashlib.sha256(p.read_bytes()).hexdigest()})
                m.write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")

    def find_traces(self, ticket_id):
        """在工作目录下除墓碑登记外的所有文件中查找该键，返回含有它的相对路径。"""
        out = []
        for p in sorted(self.dir.rglob("*")):
            if p.is_file() and p.name != "tombstones.csv" and ticket_id.encode("utf-8") in p.read_bytes():
                out.append(str(p.relative_to(self.dir)))
        return out



if __name__ == "__main__":
    import sys
    imp = Importer(sys.argv[1])
    print(json.dumps(imp.import_file(sys.argv[2], sys.argv[3]), ensure_ascii=False, indent=1))
