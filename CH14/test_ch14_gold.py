import csv
import json
from collections import Counter

from eval_gold import evaluate
from gold import OUT, build, read_jsonl


def test_sizes_and_splits(tmp_path):
    build(tmp_path)
    reps = read_jsonl(tmp_path / "reports.jsonl")
    assert Counter(r["split"] for r in reps) == {"dev": 20, "holdout": 10}
    routes = read_jsonl(tmp_path / "routes.jsonl")
    assert Counter(r["split"] for r in routes) == {"dev": 70, "holdout": 30}
    assert Counter(r["route"] for r in routes) == {"sql": 40, "docs": 25, "multi": 15,
                                                   "timeline": 10, "refuse": 10}
    extra = read_jsonl(tmp_path / "refuse_acceptance.jsonl")
    assert len(extra) == 40
    assert len({r["question"] for r in routes + extra}) == 140


def test_mention_spans_and_timeline_order(tmp_path):
    build(tmp_path)
    for d in read_jsonl(tmp_path / "mentions.jsonl"):
        assert all(d["text"][slice(*m["span"])] == m["raw"] for m in d["mentions"])
    for r in read_jsonl(tmp_path / "reports.jsonl"):
        ts = [r["records"][i]["ts"] for i in r["timeline"]]
        assert ts == sorted(ts) and set(r["evidence"]) <= set(r["records"])


def test_committed_files_match_generator(tmp_path):
    build(tmp_path)
    for f in tmp_path.iterdir():
        assert f.read_bytes() == (OUT / f.name).read_bytes(), f.name


def test_unmeasured_is_not_pass():
    rows = {r[1]: r[4] for r in evaluate("dev")["rows"]}
    assert rows["支持率"].startswith("未测") and rows["范围外漏拦率"].startswith("未测")


def test_route_predictions(tmp_path):
    items = read_jsonl(OUT / "routes.jsonl") + read_jsonl(OUT / "refuse_acceptance.jsonl")
    p = tmp_path / "p.jsonl"
    for wrong, verdict in [(None, "通过"), ("sql", "不通过")]:
        p.write_text("".join(json.dumps({"id": r["id"], "route": wrong or r["route"]}) + "\n"
                             for r in items), encoding="utf-8")
        row = [r for r in evaluate("holdout", routes_pred=p)["rows"] if r[0] == "路由"][0]
        assert row[4] == verdict
