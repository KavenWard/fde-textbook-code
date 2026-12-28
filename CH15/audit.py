import hashlib
import json
 
 
def audit_record(call_id, tool, caller, contract_version, args,
                 started, ended, status, error_type=None, downstream_id=None):
    """started、ended为同一时钟的秒值；参数只记摘要，不记原文。"""
    raw = json.dumps(args, sort_keys=True, ensure_ascii=False).encode()
    return {
        "call_id": call_id, "tool": tool, "caller": caller,
        "contract_version": contract_version,
        "args_digest": hashlib.sha256(raw).hexdigest()[:16],
        "started_at": started, "duration_ms": int((ended - started) * 1000),
        "status": status, "error_type": error_type,
        "downstream_id": downstream_id,
    }
