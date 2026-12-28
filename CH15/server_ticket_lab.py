"""工单服务器的实验实现：两个只读工具，写入工具默认不注册。"""
import json, os, pathlib
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from context import fail, require, seal, unseal
from idempotency import IdempotencyStore
from strict_server import ContractServer
from ticket_db import AS_OF, make_db
from validate import validate_call

HERE = pathlib.Path(__file__).parent
NAMES = ("get_ticket", "search_tickets", "add_ticket_note")
CONTRACTS = {n: json.loads((HERE / "contracts" / f"{n}.json").read_text("utf-8")) for n in NAMES}
db, store = make_db(), IdempotencyStore()
mcp = ContractServer("tickets-lab", CONTRACTS)
TicketId = Annotated[str, Field(pattern=r"^TT-[0-9]{10}$")]


class Ticket(BaseModel):
    ticket_id: str
    status: str
    as_of: str


class Page(BaseModel):
    items: list[Ticket]
    next_cursor: str | None


class Note(BaseModel):
    note_id: str
    created_at: str


def visible(ticket_id, caller):
    """把站点权限并入查找，不泄露对象是否存在（15.5.5）。"""
    row = db.execute("SELECT site, status FROM tickets WHERE id=?", (ticket_id,)).fetchone()
    if row is None or row[0] not in caller.sites:
        fail("not_found", "工单不存在")
    return {"site": row[0], "status": row[1]}


@mcp.tool()
def get_ticket(ticket_id: TicketId) -> Ticket:
    """按工单编号读取状态和数据截止时间，只读。"""
    _, caller = require("tickets:read")
    return Ticket(ticket_id=ticket_id, status=visible(ticket_id, caller)["status"], as_of=AS_OF)


@mcp.tool()
def search_tickets(status: Literal["open", "closed"], site: str | None = None,
                   limit: int = 3, cursor: str | None = None) -> Page:
    """按状态和站点检索工单，分页返回，只读。"""
    name, caller = require("tickets:read")
    query = [name, status, site, sorted(caller.sites)]
    after = ""
    if cursor:
        data = unseal(cursor)
        if data["query"] != query:
            fail("invalid_params", "游标与当前调用者或查询条件不符")
        after = data["after"]
    rows = db.execute("SELECT id, site, status FROM tickets WHERE status=? AND id>? ORDER BY id",
                      (status, after)).fetchall()
    rows = [r for r in rows if r[1] in caller.sites and site in (None, r[1])]
    page = rows[:limit]
    more = seal({"query": query, "after": page[-1][0]}) if len(rows) > limit else None
    return Page(items=[Ticket(ticket_id=r[0], status=r[2], as_of=AS_OF) for r in page],
                next_cursor=more)


def write_note(args):
    cur = db.execute("INSERT INTO notes (ticket, text) VALUES (?,?)",
                     (args["ticket_id"], args["text"]))
    db.commit()
    return {"note_id": f"N-{cur.lastrowid:06d}", "created_at": AS_OF}


def add_note(ticket_id: TicketId, text: str, idempotency_key: str) -> Note:
    """给已存在的工单追加一条备注，同一幂等键不重复写入。仅限测试环境。"""
    name, caller = require("tickets:note")
    args = {"ticket_id": ticket_id, "text": text, "idempotency_key": idempotency_key}
    tickets = {ticket_id: visible(ticket_id, caller)}
    problem = validate_call(CONTRACTS["add_ticket_note"], args, caller, tickets)
    if problem:
        fail(problem["error"]["type"], problem["error"]["message"])
    key = f"{name}:add_ticket_note:{idempotency_key}"  # 键空间按调用者和工具划分
    result = store.run(key, args, write_note)
    if result.get("ok") is False:
        fail(result["error"]["type"], result["error"]["message"])
    return Note(**result)


if os.environ.get("ENABLE_WRITE_TOOLS") == "1":
    mcp.tool(name="add_ticket_note")(add_note)

if __name__ == "__main__":
    mcp.run()
