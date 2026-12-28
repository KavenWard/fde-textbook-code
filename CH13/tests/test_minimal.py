"""代码块13-1的最小链路与代码块13-14的评估运行。"""
from hezhong_ops.retrieval import minimal, standin
from hezhong_ops.retrieval.run_eval import items
from hezhong_ops.retrieval.evaluate import run
from hezhong_ops.retrieval.service import Service


def test_minimal_chain():
    rows, vecs = minimal.build_index([{"id": "D", "text": "先断开负载开关。" * 3}], standin.embed)
    out, cites = minimal.answer("负载开关", rows, vecs, standin.embed, lambda p: p)
    assert "负载开关" in out and cites[0][1] == "D"


def test_no_forbidden_chunk_on_dev_set():
    svc = Service()
    data = items(svc)
    for it in data:
        ids, allow, _ = svc.retrieve(it["q"], it["perms"])
        assert all(allow(svc.current()[i]) for i in ids)
    by_q = {(i["q"], id(i["allow"])): i["perms"] for i in data}
    _, bad = run(data, lambda q, a, k: svc.retrieve(q, by_q[(q, id(a))], k=k)[0], svc.current(), 3)
    assert bad == []
