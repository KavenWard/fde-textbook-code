import json, os
from typing import Annotated
from pydantic import BaseModel, Field
from mcp.server.mcpserver.exceptions import ToolError
from strict_server import ContractServer
from tool_layer import TicketService, TicketNotFound
 
CONTRACTS = {"get_ticket": json.load(open("get_ticket_contract.json"))}
service = TicketService({"TT-0000000001": {"status": "open", "as_of": "2026-11-24T08:00:00Z"}})
mcp = ContractServer("tickets", CONTRACTS)
TicketId = Annotated[str, Field(pattern=r"^TT-[0-9]{10}$")]
class TicketOut(BaseModel):  # 有输出类型，才生成输出模式和结构化内容
    ticket_id: str
    status: str
    as_of: str
@mcp.tool()
def get_ticket(ticket_id: TicketId) -> TicketOut:
    """按工单编号读取状态和数据截止时间，只读。"""
    try:
        return TicketOut(**service.get_ticket(ticket_id))
    except TicketNotFound:  # 业务失败走工具执行错误，文本为JSON
        raise ToolError(json.dumps({"type": "not_found", "message": "工单不存在"}, ensure_ascii=False))
if os.environ.get("ENABLE_WRITE_TOOLS") == "1":  # 写入类工具默认关闭
    @mcp.tool()
    def add_ticket_note(ticket_id: TicketId, text: str, idempotency_key: str) -> dict:
        """给已存在的工单追加一条备注，实现后按契约处理同键重试。"""
        raise NotImplementedError("实验中须接入授权、状态检查和IdempotencyStore")
if __name__ == "__main__":
    mcp.run()
