# hezhong_ops/models/channels.py（示意）：三条渠道——脚本化替身、云端接口、本地引擎
# 只用标准库发请求，没有客户端库内部的自动重试，适配层的尝试次数即请求数。
# 接口写法截至写作时；换厂商时只改本文件。
import json, os, socket, time, urllib.error, urllib.request

from .adapter import ProviderError, Response, classify_http


def _post(url, payload, headers, timeout):
    req = urllib.request.Request(url, json.dumps(payload).encode("utf-8"),
                                 {"Content-Type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise classify_http(e.code, e.read().decode("utf-8", "replace"),
                            e.headers.get("Retry-After")) from None
    except (socket.timeout, TimeoutError):
        raise ProviderError("timeout") from None
    except urllib.error.URLError as e:
        kind = "timeout" if isinstance(e.reason, (socket.timeout, TimeoutError)) else "server_error"
        raise ProviderError(kind, detail=str(e.reason)) from None


class CloudChannel:
    """兼容Chat Completions写法的云端接口。只可送入合成数据。"""
    supports_schema = True

    def __init__(self, base_url, api_key, model, temperature="0"):
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.key, self.model, self.temperature = api_key, model, temperature

    @classmethod
    def from_env(cls):
        names = ("HZ_CLOUD_BASE_URL", "HZ_CLOUD_API_KEY", "HZ_CLOUD_MODEL")
        if not all(os.environ.get(n) for n in names):
            return None
        return cls(*(os.environ[n] for n in names),
                   temperature=os.environ.get("HZ_CLOUD_TEMPERATURE", "0"))

    def send(self, req, timeout):
        body = {"model": self.model, "messages": [{"role": "user", "content": req.prompt}],
                "max_completion_tokens": req.max_tokens}
        if self.temperature != "":            # 有的模型不接受温度参数，置空即不发送
            body["temperature"] = float(self.temperature)
        if req.schema:
            body["response_format"] = {"type": "json_schema", "json_schema": {
                "name": "swap_intent", "strict": True, "schema": req.schema}}
        data = _post(self.url, body, {"Authorization": f"Bearer {self.key}"}, timeout)
        choice, usage = data["choices"][0], data.get("usage") or {}
        msg = choice.get("message") or {}
        stop = "ok"
        if msg.get("refusal") or choice.get("finish_reason") == "content_filter":
            stop = "refusal"
        elif choice.get("finish_reason") == "length":
            stop = "truncated"
        return Response(msg.get("content") or "", data.get("model", ""),
                        usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0), stop)


class LocalChannel:
    """本地Ollama服务。模式经format字段传给引擎，字段含义仍须写在提示里。"""
    supports_schema = True

    def __init__(self, model, base_url="http://127.0.0.1:11434"):
        self.model, self.url = model, base_url.rstrip("/") + "/api/chat"

    @classmethod
    def from_env(cls):
        if not os.environ.get("HZ_LOCAL_MODEL"):
            return None
        return cls(os.environ["HZ_LOCAL_MODEL"],
                   os.environ.get("HZ_LOCAL_BASE_URL", "http://127.0.0.1:11434"))

    def send(self, req, timeout):
        body = {"model": self.model, "messages": [{"role": "user", "content": req.prompt}],
                "stream": False,
                "options": {"temperature": req.temperature, "num_predict": req.max_tokens}}
        if req.schema:
            body["format"] = req.schema
        data = _post(self.url, body, {}, timeout)
        stop = "truncated" if data.get("done_reason") == "length" else "ok"
        return Response((data.get("message") or {}).get("content", ""), data.get("model", ""),
                        data.get("prompt_eval_count", 0), data.get("eval_count", 0), stop)


class StubChannel:
    """替身：按预设行为返回结果，只用于检验流程，不反映任何模型的质量。"""
    supports_schema = True
    model = "stub-r0"

    def send(self, req, timeout):
        text = req.prompt.rsplit("<ticket_text>", 1)[1].split("</ticket_text>")[0].strip()
        verdict, evidence = "no_swap", text.split("；")[0]
        if "换" in text and any(w in text for w in ("暂不", "如仍", "若", "拟", "视情况", "是否")):
            verdict, evidence = "cannot_judge", None
        elif "已更换" in text:
            verdict, evidence = "no_swap", "已更换"
        elif "换" in text:
            i = text.index("换")
            verdict, evidence = "requires_swap", text[max(0, i - 2): i + 1]
        elif "同上次" in text:
            verdict, evidence = "cannot_judge", "同上次"
        out = json.dumps({"evidence": evidence, "verdict": verdict,
                          "need_human": verdict == "cannot_judge"}, ensure_ascii=False)
        return Response(out, self.model)


class Scripted:
    """按剧本依次返回Response或抛出ProviderError，记下调用次数。"""
    supports_schema = True
    model = "scripted"

    def __init__(self, *script, delay=0.0):
        self.script, self.delay, self.calls, self.requests = list(script), delay, 0, []

    def send(self, req, timeout):
        self.calls += 1
        self.requests.append(req)
        if self.delay:
            time.sleep(min(self.delay, timeout))
            if self.delay > timeout:
                raise ProviderError("timeout")
        item = self.script.pop(0) if len(self.script) > 1 else self.script[0]
        if isinstance(item, Exception):
            raise item
        return item if isinstance(item, Response) else Response(item, self.model)
