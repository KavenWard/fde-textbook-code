import asyncio, json
from mcp import Client
import server_ticket
def body(result):  # SDK可能在文本前加前缀，从第一个花括号起解析
    text = result.content[0].text
    return json.loads(text[text.index("{"):])
async def call(name, args):
    async with Client(server_ticket.mcp) as c:
        return await c.call_tool(name, args)
 
def test_server_ok_and_structured():
    r = asyncio.run(call("get_ticket", {"ticket_id": "TT-0000000001"}))
    assert not r.is_error and r.structured_content["status"] == "open"
 
def test_server_rejects_extra_field_and_bad_id():
    r = asyncio.run(call("get_ticket", {"ticket_id": "TT-0000000001", "x": 1}))
    assert r.is_error and body(r)["type"] == "invalid_params"
    r = asyncio.run(call("get_ticket", {"ticket_id": "bad"}))
    assert r.is_error and body(r)["type"] == "invalid_params"
 
def test_server_not_found():
    r = asyncio.run(call("get_ticket", {"ticket_id": "TT-0000000009"}))
    assert r.is_error and body(r)["type"] == "not_found"
 
def test_write_tool_off_by_default():
    async def names():
        async with Client(server_ticket.mcp) as c:
            return [t.name for t in (await c.list_tools()).tools]
    assert "add_ticket_note" not in asyncio.run(names())
