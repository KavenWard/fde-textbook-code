"""语义层检查：结构是否完整，引用的表和字段是否存在，敏感字段是否被暴露，连接关系实际能连上多少行。

输入是语义层文件、敏感字段分级表，以及（可选）一个导出目录。导出目录中没有的表只做结构检查，
报告里单列为“未检查”，不当作通过。
"""
import csv
from dataclasses import dataclass, field
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
METRIC_REQUIRED = ["name", "label", "entity", "registry_ref", "owner", "version", "status"]
METRIC_STATUS = ["草拟", "待认定", "已认定", "已停用"]
KINDS = {"categorical", "time"}
CARDINALITY = {"many_to_one", "one_to_many", "many_to_many", "one_to_one"}


@dataclass
class Report:
    errors: list = field(default_factory=list)
    unchecked: list = field(default_factory=list)
    coverage: list = field(default_factory=list)   # (关系描述, 连上的行数, 总行数)
    n_checked: int = 0

    def need(self, cond, msg):
        self.n_checked += 1
        if not cond:
            self.errors.append(msg)

    @property
    def ok(self):
        return not self.errors


def load_yaml(path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def read_header_and_rows(path):
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    return (list(rows[0].keys()) if rows else []), rows


def check(layer, sens, export_dir=None):
    rep = Report()
    ents = {e["name"]: e for e in layer["entities"]}
    graded = {(f["table"], f["column"]): f for f in sens["fields"]}
    export = Path(export_dir) if export_dir else None
    tables = {}
    for e in layer["entities"]:
        t = e["table"]
        p = export / f"{t}.csv" if export else None
        if p and p.exists():
            tables[t] = read_header_and_rows(p)
        else:
            rep.unchecked.append(f"{e['label']}（表{t}不在导出中，只做结构检查）")

    for e in layer["entities"]:
        name = e["name"]
        for key in ("label", "table", "primary_key"):
            rep.need(e.get(key), f"{name}：缺少{key}")
        cols = {e["primary_key"]}
        for d in e.get("dimensions", []):
            rep.need(d.get("kind") in KINDS, f"{name}.{d.get('name')}：kind应为categorical或time")
            cols.add(d["column"])
            rep.need((e["table"], d["column"]) not in graded
                     or graded[(e["table"], d["column"])]["level"] == "内部",
                     f"{name}.{d['column']}：受限或严格受限字段不得登记为维度")
        for r in e.get("relations", []):
            rep.need(r["to"] in ents, f"{name}：关系指向未登记的对象{r['to']}")
            rep.need(r.get("cardinality") in CARDINALITY, f"{name}→{r['to']}：基数写法不合法")
            if "column" in r:
                cols.add(r["column"])
        # 分级表中的字段，若属于本对象的表，必须出现在hidden_columns里，不得出现在可查询列中
        for (t, c), f in graded.items():
            if t == e["table"] and f["level"] in ("受限", "严格受限"):
                rep.need(c in e.get("hidden_columns", []), f"{name}.{c}：已分级为{f['level']}，应列入hidden_columns")
                rep.need(c not in cols, f"{name}.{c}：已分级为{f['level']}，不得出现在可查询字段中")
        if e["table"] in tables:
            header = set(tables[e["table"]][0])
            for c in sorted(cols):
                rep.need(c in header, f"{name}：表{e['table']}中没有字段{c}")

    seen = set()
    for m in layer["metrics"]:
        for k in METRIC_REQUIRED:
            rep.need(m.get(k), f"指标{m.get('name')}：缺少{k}")
        rep.need(m["name"] not in seen, f"指标{m['name']}重复")
        seen.add(m["name"])
        rep.need(m.get("status") in METRIC_STATUS, f"指标{m['name']}：状态应为{METRIC_STATUS}之一")
        rep.need(m.get("entity") in ents, f"指标{m['name']}：对象{m.get('entity')}未登记")
        has_def = "expr" in m or m.get("definition") not in (None, "待认定") or m.get("start_time") not in (None, "待认定")
        # 只有已认定的指标才允许使用；口径写“待认定”的指标不得标为已认定
        pending = "待认定" in (m.get("definition"), m.get("start_time"))
        rep.need(not (pending and m["status"] == "已认定"), f"指标{m['name']}：口径待认定，不得标为已认定")

    # 连接关系的实际覆盖：子表的连接列有多少行能在父表主键中找到
    for e in layer["entities"]:
        for r in e.get("relations", []):
            if "column" not in r or e["table"] not in tables or ents[r["to"]]["table"] not in tables:
                continue
            parent = ents[r["to"]]
            keys = {row[parent["primary_key"]] for row in tables[parent["table"]][1]}
            rows = tables[e["table"]][1]
            hit = sum(1 for row in rows if row[r["column"]] in keys)
            rep.coverage.append((f"{e['label']}.{r['column']}→{parent['label']}", hit, len(rows)))
    return rep


def run(export_dir=None):
    layer = load_yaml(HERE / "semantic_layer.yaml")
    sens = load_yaml(HERE / "sensitivity.yaml")
    return check(layer, sens, export_dir)


if __name__ == "__main__":
    import sys
    rep = run(sys.argv[1] if len(sys.argv) > 1 else None)
    print(f"检查 {rep.n_checked} 项，未通过 {len(rep.errors)} 项")
    for m in rep.errors:
        print("  未通过：", m)
    for u in rep.unchecked:
        print("  未检查：", u)
    for name, hit, n in rep.coverage:
        print(f"  连接覆盖：{name} {hit}/{n} = {hit / n:.1%}")
