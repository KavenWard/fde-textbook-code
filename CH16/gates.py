from dataclasses import dataclass


@dataclass
class GateResult:
    ok: bool
    reason: str = ""


def schema_gate(required):
    def gate(out):
        miss = [k for k in required if k not in out]
        return GateResult(not miss, f"缺少字段{miss}")
    return gate


def reference_gate(key, known_ids):
    def gate(out):
        ok = out.get(key) in known_ids
        return GateResult(ok, f"{key}不在已检索范围内")
    return gate


def run_chain(steps, gates, x):
    for step, gate in zip(steps, gates):
        x = step(x)
        r = gate(x)
        if not r.ok:
            return {"status": "exit", "reason": r.reason, "partial": x}
    return {"status": "done", "result": x}
