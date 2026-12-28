import json
 
class TicketNotFound(Exception):
    pass
 
class TicketService:  # 领域服务层：不依赖协议，可单独测试
    def __init__(self, repo):
        self.repo = repo
 
    def get_ticket(self, ticket_id):
        t = self.repo.get(ticket_id)
        if t is None:
            raise TicketNotFound(ticket_id)
        return {"ticket_id": ticket_id, "status": t["status"], "as_of": t["as_of"]}
 
def tool_result(data=None, error=None):
    body = data if error is None else {"error": error}
    result = {"isError": error is not None,
              "content": [{"type": "text", "text": json.dumps(body, ensure_ascii=False)}]}
    if error is None:
        result["structuredContent"] = body
    return result
 
def make_get_ticket(service):  # 工具处理层：参数进，结果出
    def handler(args):
        try:
            return tool_result(service.get_ticket(args["ticket_id"]))
        except TicketNotFound:
            return tool_result(error={"type": "not_found", "message": "工单不存在"})
    return handler
