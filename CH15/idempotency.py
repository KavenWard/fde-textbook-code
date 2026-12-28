import hashlib, json, time
 
 
def err(kind, message):
    return {"ok": False, "error": {"type": kind, "message": message}}
 
 
class IdempotencyStore:
    """单进程串行示意；实际部署须用带唯一约束的持久化存储。"""
    def __init__(self, window_seconds=86400):
        self.window, self.records = window_seconds, {}
    def run(self, key, payload, action, now=None):
        now = time.time() if now is None else now
        text = json.dumps(payload, sort_keys=True, ensure_ascii=False)
        digest = hashlib.sha256(text.encode()).hexdigest()
        old = self.records.get(key)
        if old and (old["state"] != "done" or now - old["t"] < self.window):
            if old["digest"] != digest:
                return err("invalid_params", "同一幂等键对应了不同的请求内容")
            if old["state"] != "done":
                return err("conflict", "原请求尚未确认完成，请查询后再决定")
            return old["result"]
        self.records[key] = {"digest": digest, "state": "running", "t": now}
        try:
            result = action(payload)
        except Exception:
            self.records[key]["state"] = "unknown"  # 副作用是否发生不确定
            raise
        self.records[key].update(state="done", result=result)
        return result
