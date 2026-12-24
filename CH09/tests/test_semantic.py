import copy
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from hezhong_ops.docs import synth_export as se
from hezhong_ops.semantic import check_semantic as cs


def _load():
    return cs.load_yaml(cs.HERE / "semantic_layer.yaml"), cs.load_yaml(cs.HERE / "sensitivity.yaml")


def test_layer_passes_structure_check():
    layer, sens = _load()
    rep = cs.check(layer, sens)
    assert rep.ok, rep.errors


def test_sensitive_column_must_be_hidden():
    layer, sens = _load()
    bad = copy.deepcopy(layer)
    eng = next(e for e in bad["entities"] if e["name"] == "engineer")
    eng["hidden_columns"] = ["phone"]          # 漏掉绩效评分
    rep = cs.check(bad, sens)
    assert any("performance_score" in m for m in rep.errors)
    eng["dimensions"].append({"name": "score", "column": "performance_score", "label": "评分", "kind": "categorical"})
    rep = cs.check(bad, sens)
    assert any("不得登记为维度" in m or "不得出现在可查询字段中" in m for m in rep.errors)


def test_pending_metric_cannot_be_approved():
    layer, sens = _load()
    bad = copy.deepcopy(layer)
    m = next(x for x in bad["metrics"] if x["name"] == "resolved_ticket_count")
    m["status"] = "已认定"
    assert any("口径待认定" in e for e in cs.check(bad, sens).errors)


def test_unknown_relation_target():
    layer, sens = _load()
    bad = copy.deepcopy(layer)
    bad["entities"][2]["relations"].append({"to": "alarm", "column": "x", "cardinality": "many_to_one"})
    assert any("alarm" in e for e in cs.check(bad, sens).errors)


def test_coverage_on_synthetic_export(tmp_path):
    se.build_all(tmp_path)
    layer, sens = _load()
    rep = cs.check(layer, sens, tmp_path)
    assert rep.ok, rep.errors
    cov = {name: (hit, n) for name, hit, n in rep.coverage}
    assert cov["工单.site_ref→站点"] == (2085, 3000)       # 与9.2的表9-5一致
    assert len(rep.unchecked) == 2                        # 备件、工程师不在合成导出中
