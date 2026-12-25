# hezhong_ops/models/adapter.py（示意）：一次逻辑调用的超时、重试与预算
import random, time
from dataclasses import dataclass

RETRYABLE = {"rate_limited", "overloaded", "server_error", "timeout"}


class ProviderError(Exception):
    """渠道层把厂商的错误归入表7-3的类别后抛出，业务代码只见类别。"""
    def __init__(self, kind, retry_after=None, detail=""):
        super().__init__(f"{kind} {detail}".strip())
        self.kind, self.retry_after, self.detail = kind, retry_after, detail


@dataclass(frozen=True)
class Request:
    prompt: str
    schema: dict | None = None    # None表示不使用模式约束
    max_tokens: int = 200         # 按约定结构的长度留余量
    temperature: float = 0.0
    timeout: float = 20.0         # 单次尝试的超时，单位秒


@dataclass(frozen=True)
class Response:
    text: str | None
    model_reported: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    stop: str = "ok"              # ok、truncated或refusal


def classify_http(status, body, retry_after=None):
    """按状态码与错误内容归类。支出上限与限流同码，须看错误类型。"""
    low = (body or "").lower()
    wait = None
    try:
        wait = float(retry_after) if retry_after is not None else None
    except ValueError:
        pass
    if status == 429:
        if any(k in low for k in ("insufficient_quota", "billing", "spend limit")):
            return ProviderError("quota_exhausted", None, body[:200])
        return ProviderError("rate_limited", wait, body[:200])
    if status in (401, 403):
        return ProviderError("auth", None, body[:200])
    if status in (503, 529):
        return ProviderError("overloaded", wait, body[:200])
    if status >= 500:
        return ProviderError("server_error", wait, body[:200])
    return ProviderError("bad_request", None, body[:200])


def call_with_budget(client, req, deadline, tries=3, base=1.0, cap=8.0):
    """在deadline之前完成调用；返回结果、失败原因、各次尝试的类别。"""
    kinds = []
    for n in range(tries):
        left = deadline - time.monotonic()
        if left <= 0:
            return None, "budget_exhausted", kinds
        try:
            resp = client.send(req, timeout=min(left, req.timeout))
            kinds.append("ok")
            return resp, None, kinds
        except ProviderError as e:          # 已归入表7-3的类别
            kinds.append(e.kind)
            if e.kind not in RETRYABLE:
                return None, e.kind, kinds          # 不可重试
            wait = e.retry_after or random.uniform(
                0, min(cap, base * 2 ** n))         # 退避加抖动
            if time.monotonic() + wait >= deadline:
                return None, "budget_exhausted", kinds
            time.sleep(wait)
    return None, "retries_exhausted", kinds
