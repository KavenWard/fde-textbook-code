"""正文中可复算的数值：表13-16、13.4.3的RRF性质、指标定义与13.8.6的符号检验。"""
from math import comb

from hezhong_ops.retrieval.chunk_record import ChunkRecord
from hezhong_ops.retrieval.hybrid import rrf
from hezhong_ops.retrieval.identifiers import build_map, extract
from hezhong_ops.retrieval.metrics import all_evidence, ndcg, recall, rr
from hezhong_ops.retrieval.refusal import curve, pick, should_answer
from hezhong_ops.retrieval.wiki_lint import lint


def calibration_items():
    """按表13-16构造的20题：（阈值，作答数，错误数）。"""
    rows = [(0.80, 5, 0), (0.75, 7, 1), (0.72, 8, 1), (0.70, 9, 2),
            (0.66, 10, 2), (0.50, 14, 5), (0.20, 20, 10)]
    items, n0, e0 = [], 0, 0
    for t, n, e in rows:
        items += [(t, i >= e - e0) for i in range(n - n0)]
        n0, e0 = n, e
    return rows, items


def test_refusal_table():
    rows, items = calibration_items()
    got = {t: (c, e) for t, c, e in curve(items)}
    for t, n, e in rows:
        assert got[t] == (n / 20, 1 - (n - e) / n)
    assert pick(items, 0.15, 0.30) == 0.72
    assert pick(items, 0.10, 0.30) is None
    assert should_answer(0.92, 5, 60) and not should_answer(0.91, 5, 60)


def test_rrf_and_metrics():
    fused = [d for d, _ in rrf([["d2", "d5", "d1"], ["d1", "d2", "d9"]])]
    assert fused[:2] == ["d2", "d1"]
    gold = {"d1", "d3"}
    assert recall(fused, gold, 3) == 0.5 and rr(fused, gold) == 0.5
    assert all_evidence(fused, gold, 5) == 0 and 0 < ndcg(fused, gold, 5) < 1


def sign_test(a, b):
    n = a + b
    return min(1.0, 2 * sum(comb(n, i) for i in range(min(a, b) + 1)) / 2 ** n)


def test_sign_test():
    assert round(sign_test(5, 2), 2) == 0.45
    assert round(sign_test(9, 2), 3) == 0.065


def test_identifier_normalization():
    mapping, clashes = build_map(["告警ALM-0417"])
    assert clashes == []
    assert extract("alm0417怎么办", mapping)[0] == "ALM-0417怎么办"


def test_chunk_id_is_stable():
    make = lambda: ChunkRecord("D", "V1", ["型号A"], "有效", "内部", 0, 10, "t", "正文")
    assert make().chunk_id == make().chunk_id


def test_wiki_lint():
    reg = {"D": {"version": "V2", "status": "有效", "level": "受限"}}
    pages = {"index": {"sources": [("D", "V2")], "level": "受限", "links": ["a"]},
             "a": {"sources": [("D", "V1")], "level": "内部", "links": ["b"]}}
    issues = " ".join(m for _, m in lint(pages, reg))
    assert "升版" in issues and "密级" in issues and "断链" in issues
