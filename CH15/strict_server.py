import json
from jsonschema import Draft202012Validator
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
 
class ContractServer(MCPServer):
    """在SDK校验之前，先按契约文件检查原始参数，拒绝契约之外的字段。"""
    def __init__(self, name, contracts):
        super().__init__(name)
        self.validators = {n: Draft202012Validator(c["input_schema"])
                           for n, c in contracts.items()}
 
    async def call_tool(self, name, arguments, *args, **kwargs):
        v = self.validators.get(name)
        errors = sorted(v.iter_errors(arguments), key=str) if v else []
        if errors:
            body = {"type": "invalid_params", "message": errors[0].message}
            raise ToolError(json.dumps(body, ensure_ascii=False))
        return await super().call_tool(name, arguments, *args, **kwargs)
