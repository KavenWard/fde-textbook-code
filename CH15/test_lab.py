import asyncio, importlib, json

import pytest
from mcp import Client

import server_docs, server_ticket_lab
from auth import AuthError, challenge, check_claims

T1, KEY = "TT-0000000001", "k" * 16


def call(server, name, args):
    async def go():
        async with Client(server.mcp) as c:
            return await c.call_tool(name, args)
    return asyncio.run(go())


def kind(r):
    text = r.content[0].text
    assert r.is_error, text
    return json.loads(text[text.index("{"):])["type"]


@pytest.fixture
def lab(monkeypatch):
    """打开写入工具并授予写入范围（测试环境）。"""
    monkeypatch.setenv("ENABLE_WRITE_TOOLS", "1")
    monkeypatch.setenv("CALLER_SCOPES", "tickets:read tickets:note")
    return importlib.reload(server_ticket_lab)


def note(server, ticket=T1, text="核对预留记录", key=KEY):
    return call(server, "add_ticket_note",
                {"ticket_id": ticket, "text": text, "idempotency_key": key})


def count(server):
    return server.db.execute("SELECT count(*) FROM notes").fetchone()[0]


def test_write_is_idempotent(lab):
    assert note(lab).structured_content == note(lab).structured_content
    assert count(lab) == 1
    assert kind(note(lab, text="另一内容")) == "invalid_params"


def test_fault_after_side_effect(lab, monkeypatch):
    """故障注入一：写入完成后处理函数抛异常，同键重试返回冲突。"""
    real = lab.write_note
    def crash(args):
        real(args)
        raise RuntimeError("写入后崩溃")
    monkeypatch.setattr(lab, "write_note", crash)
    assert note(lab).is_error
    assert kind(note(lab)) == "conflict" and count(lab) == 1


def test_write_preconditions(lab):
    assert kind(note(lab, ticket="TT-0000000005")) == "conflict"      # 已关闭
    assert kind(note(lab, ticket="TT-0000000006")) == "not_found"     # 站点不可见
    assert count(lab) == 0


def test_write_needs_scope(monkeypatch):
    monkeypatch.setenv("ENABLE_WRITE_TOOLS", "1")
    server = importlib.reload(server_ticket_lab)
    assert kind(note(server)) == "forbidden" and count(server) == 0


def test_write_tool_off_by_default():
    server = importlib.reload(server_ticket_lab)
    async def names():
        async with Client(server.mcp) as c:
            return [t.name for t in (await c.list_tools()).tools]
    assert asyncio.run(names()) == ["get_ticket", "search_tickets"]


def test_search_pages_and_cursor_bound_to_caller(monkeypatch):
    server = importlib.reload(server_ticket_lab)
    first = call(server, "search_tickets", {"status": "open"}).structured_content
    args = {"status": "open", "cursor": first["next_cursor"]}
    second = call(server, "search_tickets", args).structured_content
    assert [t["ticket_id"][-1] for t in first["items"] + second["items"]] == list("1234")
    assert second["next_cursor"] is None
    monkeypatch.setenv("CALLER_ID", "bob")
    assert kind(call(server, "search_tickets", args)) == "invalid_params"
    assert kind(call(server, "search_tickets", {"status": "open", "limit": 99})) == "invalid_params"


def test_docs_handle_is_checked(monkeypatch):
    hits = call(server_docs, "search_manuals", {"query": "基带板卡"}).structured_content["hits"]
    handle = hits[0]["handle"]
    assert call(server_docs, "get_passage", {"handle": handle}).structured_content["text"]
    assert kind(call(server_docs, "get_passage", {"handle": handle[:-1] + "x"})) == "invalid_params"
    monkeypatch.setenv("CALLER_ID", "bob")
    assert kind(call(server_docs, "get_passage", {"handle": handle})) == "not_found"


def test_expired_token_never_reaches_downstream():
    """故障注入三（本机模式的凭据校验逻辑）：过期令牌不得调用下游。"""
    reached = []
    claims = {"iss": "i", "aud": "a", "sub": "alice", "exp": 100, "scope": "tickets:read"}
    with pytest.raises(AuthError) as e:
        check_claims(claims, "i", "a", 101, "tickets:read")
        reached.append(1)
    assert not reached
    head = challenge(e.value, "https://example.test/.well-known/oauth-protected-resource")
    assert head["status"] == 401 and "resource_metadata" in head["WWW-Authenticate"]
