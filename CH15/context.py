"""受信调用者上下文与句柄签名。调用者身份来自部署配置，不来自模型参数。"""
import base64, hashlib, hmac, json, os, secrets

from mcp.server.mcpserver.exceptions import ToolError
from validate import Caller

_KEY = secrets.token_bytes(32)  # 进程级密钥；多实例部署须改用共享密钥管理


def current_caller():
    """本机模式示意：从环境变量读取身份，默认只读。"""
    caller = Caller(
        set(os.environ.get("CALLER_SCOPES", "tickets:read docs:read").split()),
        set(os.environ.get("CALLER_SITES", "HZ-S-E-0001").split()))
    return os.environ.get("CALLER_ID", "alice"), caller


def fail(kind, message):
    raise ToolError(json.dumps({"type": kind, "message": message}, ensure_ascii=False))


def require(scope):
    name, caller = current_caller()
    if scope not in caller.scopes:
        fail("forbidden", "调用者缺少所需范围")
    return name, caller


def seal(payload):
    body = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode()
    mac = hmac.new(_KEY, body.encode(), hashlib.sha256).hexdigest()
    return f"{body}.{mac}"


def unseal(token):
    body, _, mac = token.partition(".")
    good = hmac.new(_KEY, body.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(mac.encode(), good.encode()):
        fail("invalid_params", "句柄或游标无效")
    return json.loads(base64.urlsafe_b64decode(body))
