"""在线链路（13.9.2）：查询处理、过滤、检索、冲突组取回、上下文、生成、校验、拒答与追踪。"""
import hashlib
import re
import time

from . import citation, corpus, standin
from .hybrid import search
from .identifiers import build_map, extract
from .index_stamp import check_stamp, make_stamp
from .lexical import BM25
from .prompt_tpl import SYSTEM, build_context
from .visibility import NO_ANSWER, make_allow, notes

NO_IDENTIFIER = "在您可访问的资料中没有找到该标识，请联系值班工程师。"


class Unavailable(RuntimeError):
    """依赖服务故障。记为故障，不当作“没有依据”，也不退回无过滤检索。"""


def stamp_of(cfg):
    e = cfg["embed"]
    return make_stamp(e["model"], e["dim"], cfg["chunk"], cfg["lexical"], cfg["index"])


class Service:
    def __init__(self, data=corpus.DATA, embed=standin.embed, generate=standin.generate):
        self.registry, docs, self.cfg = corpus.load(data)
        self.embed, self.generate = embed, generate
        chunks, self.quarantine = corpus.ingest(self.registry, docs, set(self.cfg["holdout_docs"]))
        self.records = {c.chunk_id: self._record(c) for c in chunks}
        self.ids = list(self.records)
        texts = [self.records[i]["text"] for i in self.ids]
        vecs = embed(texts)
        vecs /= (vecs ** 2).sum(axis=1, keepdims=True) ** 0.5
        self.store = {"meta": [self.records[i] for i in self.ids], "vecs": vecs,
                      "bm25": BM25(texts), "texts": texts}
        self.id_map, self.id_clashes = build_map(texts)
        self.index_stamp = stamp_of(self.cfg)
        self.tombstones = set()          # 撤回清单（逻辑撤回）

    def _record(self, c):
        """登记表字段复制到块上。"""
        return {**self.registry[c.doc_id], "doc_id": c.doc_id, "text": c.text,
                "title": c.title_path, "start": c.start, "end": c.end}

    def current(self):
        """以登记表的当前状态为准，撤回清单优先。"""
        out = {}
        for cid, old in self.records.items():
            now = self.registry.get(old["doc_id"])
            if now is None or old["doc_id"] in self.tombstones:
                continue
            out[cid] = {**old, **now}
        return out

    def check_start(self, runtime_cfg=None):
        diff = check_stamp(self.index_stamp, stamp_of(runtime_cfg or self.cfg))
        if diff:
            raise Unavailable(f"索引版本戳与运行配置不一致：{diff}")

    def retrieve(self, question, perms, k=5, mode="hybrid", today=None):
        """返回（块标识列表，可见性函数，查询处理结果）。"""
        self.check_start()
        today = today or self.cfg["today"]
        query, idents, unknown = extract(question, self.id_map)
        m = re.search(r"型号([A-Z])", query)
        model = m.group(0) if m else None              # 只接受精确匹配得到的型号
        history = bool(re.search(r"旧版|历史版本", query))
        allow = make_allow(set(perms), model=model, history=history, today=today)
        live = self.current()
        meta = [live.get(i, {}) for i in self.ids]     # 已撤回的块为空记录，过滤掉
        store = {**self.store, "meta": meta}
        info = {"query": query, "identifiers": idents, "unknown": unknown,
                "model": model, "history": history, "today": today}
        try:
            if mode == "hybrid":
                idx = search(query, store, self.embed, allow, k=k)
            else:
                allowed = [i for i, mm in enumerate(meta) if allow(mm)]
                if mode == "lexical":
                    s = store["bm25"].scores(query)
                    idx = sorted((i for i in allowed if s[i] > 0), key=lambda i: -s[i])[:k]
                elif mode == "dense":
                    sims = self._sims(query)
                    idx = sorted(allowed, key=lambda i: -sims[i])[:k]
                else:
                    raise ValueError(f"未知检索方式：{mode}")
        except (ConnectionError, TimeoutError) as e:
            raise Unavailable(f"向量服务不可用：{e}") from e
        return [self.ids[i] for i in idx], allow, info

    def _sims(self, query):
        q = self.embed([query])[0]
        return self.store["vecs"] @ (q / (q ** 2).sum() ** 0.5)

    def with_conflicts(self, ids, live, allow, idents=(), model=None):
        """命中未裁定冲突组时，把争议条目的各方一并取回（13.5.3）。
        返回（块标识，是否取全，是否构成冲突）；问题明确指向其他标识时不触发。"""
        out, complete, conflict = list(ids), True, False
        for cid in ids:
            key = live[cid].get("conflict_key")
            if live[cid]["status"] != "冲突待裁定" or not key or key not in live[cid]["text"]:
                continue
            if idents and key not in idents:
                continue
            members = [c for c, r in live.items()
                       if r.get("conflict_group") == live[cid]["conflict_group"] and key in r["text"]
                       and (model is None or model in r["scope"])]   # 不适用的一方不算争议方
            if not all(allow(live[c]) for c in members):
                complete = False
            out += [c for c in members if c not in out and allow(live[c])]
            conflict = conflict or len(members) > 1
        return out, complete, conflict

    def ask(self, question, perms, today=None, on_answer=None):
        """完整链路。on_answer用于故障注入：在生成之后、校验之前改写答案或撤权。"""
        trace = {"question": question, "perms": sorted(perms), "stamp": self.index_stamp["digest"],
                 "perms_digest": hashlib.sha256("|".join(sorted(perms)).encode()).hexdigest()[:12],
                 "filter": "标签∈权限集，且状态、生效日期、风险规则、型号通过（代码块13-7）",
                 "model_config": {"prompt": "13-8", "generator": "stand-in"},
                 "started": time.perf_counter()}
        try:
            ids, allow, info = self.retrieve(question, perms, k=3, today=today)
        except Unavailable as e:
            return self._done(trace, "fault", "检索服务暂时不可用，已转人工处理。", str(e))
        trace.update(info, candidates=ids)
        live = self.current()
        idents = info["identifiers"]
        missing = [x for x in idents if not any(x in r["text"] and allow(r) for r in live.values())]
        if info["unknown"] or missing:        # 不存在与不可见使用同一句话（13.5.2）
            reason = "语料中没有该标识" if info["unknown"] else "含该标识的块对本次主体不可用"
            return self._done(trace, "no_evidence", NO_IDENTIFIER, reason)
        sims = self._sims(info["query"])
        score = {i: float(sims[self.ids.index(i)]) for i in ids}
        trace["scores"] = {i: round(v, 4) for i, v in score.items()}
        exact = [i for i in ids if any(x in live[i]["text"] for x in idents)]
        passed = exact or [i for i in ids if score[i] >= self.cfg["min_score"]][:2]
        if not passed:
            return self._done(trace, "no_evidence", NO_ANSWER, "过滤后无候选或分数低于阈值")
        ids, complete, conflict = self.with_conflicts(passed, live, allow, idents, info["model"])
        if not complete:
            return self._done(trace, "no_evidence", NO_ANSWER, "冲突组无法取全")
        chosen, used = [], 0
        for cid in ids:                                   # 按预算整块取舍，不从块中间截断
            if used + len(live[cid]["text"]) <= self.cfg["context_budget"]:
                chosen.append(cid)
                used += len(live[cid]["text"])
        blocks = [(c, live[c], live[c]["text"], notes(live[c], info["today"])) for c in chosen]
        trace.update(selected=chosen, prompt_chars=len(SYSTEM) + len(build_context(blocks)))
        answer = self.generate(info["query"], [(c, live[c]) for c in chosen], conflict)
        if on_answer:
            on_answer(answer)
        ok, bad = citation.validate(answer, set(chosen), self.current(), allow)  # 按当前状态复核
        trace.update(citation_ok=ok, failures=bad)
        text = citation.render(answer, ok)
        if ok and answer["status"] != "insufficient":
            marks = sorted({n for c in chosen for n in blocks[chosen.index(c)][3]})
            if marks:
                text += "\n标注：" + "；".join(marks)
            if answer["status"] == "conflict":
                text += "\n现有资料说法不同，不作取舍，已转人工。"
        status = "citation_failed" if not ok else answer["status"]
        return self._done(trace, status, text, "")

    @staticmethod
    def _done(trace, status, text, reason):
        ms = (time.perf_counter() - trace.pop("started")) * 1000
        trace.update(status=status, reason=reason, latency_ms=round(ms, 2))
        return {"status": status, "text": text, "handoff": status != "answered", "trace": trace}

    def reconcile(self):
        """对账（13.5.5）：登记表与索引元数据的差异。"""
        diffs = []
        for cid, rec in self.records.items():
            now = self.registry.get(rec["doc_id"])
            if now is None:
                diffs.append((cid, "登记表中已不存在"))
                continue
            for f in ("status", "label", "version"):
                if rec[f] != now[f]:
                    diffs.append((cid, f"{f}不一致：索引{rec[f]}，登记表{now[f]}"))
        return diffs
