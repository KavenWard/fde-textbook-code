import hashlib, json, time
 
def action_digest(tool, args, target_version):
    # 摘要覆盖工具名、完整参数和被操作对象的当前版本；调用者身份须纳入args中的受信上下文
    body = json.dumps([tool, args, target_version], sort_keys=True,
                      ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(body.encode()).hexdigest()
 
class ApprovalStore:
    def __init__(self):
        self.items = {}                  # approval_id -> 记录
 
    def grant(self, approval_id, digest, approver, ttl_s, now=None):
        now = time.time() if now is None else now
        if approval_id in self.items: raise ValueError("批准标识已存在")
        self.items[approval_id] = dict(digest=digest, approver=approver,
                                       expires=now + ttl_s, used=False)
 
    def consume(self, approval_id, digest, now=None):
        now = time.time() if now is None else now
        a = self.items.get(approval_id)
        if a is None or a["used"] or a["expires"] <= now:
            return False                 # 不存在、已用过或已过期
        if a["digest"] != digest:
            return False                 # 参数或目标版本与批准时不一致
        a["used"] = True                 # 一次性，防重放
        return True
