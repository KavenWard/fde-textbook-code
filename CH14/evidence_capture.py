import hashlib
from datetime import datetime, timezone

def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def capture(store, source_id, start, end, claim_id, role="direct", proc="p1"):
    """生成断言的同时记录证据：来源版本、位置与内容哈希在此刻固定。"""
    src = store[source_id]
    span = src["text"][start:end]
    if not span:
        raise ValueError("定位为空，不记录证据")
    return {"claim": claim_id, "source_id": source_id,
            "version": src["version"], "start": start, "end": end,
            "sha256": digest(span), "label": src["label"], "role": role,
            "proc": proc,
            "captured_at": datetime.now(timezone.utc).isoformat()}
