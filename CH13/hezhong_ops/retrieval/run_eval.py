"""评估与逐级消融（13.8、13.9.3）。运行：python -m hezhong_ops.retrieval.run_eval
替身嵌入下的数值只说明脚本能跑通，表13-27仍记为待测。"""
import yaml

from .corpus import DATA
from .evalset import gold_chunks, stale_rate
from .evaluate import ablate
from .service import Service


def items(svc):
    chunks = [{"id": c, "doc_id": r["doc_id"], "version": r["version"], "start": r["start"],
               "end": r["end"]} for c, r in svc.records.items()]
    rows = yaml.safe_load((DATA / "eval_dev.yaml").read_text(encoding="utf-8"))
    out = []
    for it in rows:
        spans = []
        for doc, title in it["gold"]:
            r = next(r for r in svc.records.values() if r["doc_id"] == doc and r["title"] == title)
            spans.append((doc, r["version"], r["start"], r["end"]))
        perms = it.get("perms", ["内部"])
        _, allow, _ = svc.retrieve(it["q"], perms)
        out.append({**it, "perms": perms, "gold": gold_chunks(spans, chunks), "allow": allow})
    return out


def main():
    svc = Service()
    data = items(svc)
    by_q = {(i["q"], id(i["allow"])): i for i in data}

    def fn(mode):
        def retrieve(q, allow, k):
            perms = by_q[(q, id(allow))]["perms"]
            return svc.retrieve(q, perms, k=k, mode=mode)[0]
        return retrieve

    live = svc.current()
    for name, (layers, bad) in ablate(data, {m: fn(m) for m in ("lexical", "dense", "hybrid")},
                                      live, k=3).items():
        print(f"== {name}　零出现违规{len(bad)}条")
        for t, m in layers.items():
            print(f"  {t}：" + "，".join(f"{k}={v:.2f}" for k, v in m.items()))
        rates = [stale_rate(fn(name)(i["q"], i["allow"], 3), live, svc.cfg["today"]) for i in data]
        rates = [r for r in rates if r is not None]
        print(f"  过期或已取代版本占比（按题平均）={sum(rates) / len(rates):.2f}")
    print("== 回答状态")
    for it in data:
        r = svc.ask(it["q"], it["perms"])
        print(f'  {it["id"]} {it["type"]}：{r["status"]}')


if __name__ == "__main__":
    main()
