def tools_call(request, handlers):  # 协议层：仅示意分派与错误通道
    params, rid = request["params"], request["id"]
    handler = handlers.get(params["name"])
    if handler is None:
        err = {"code": -32602, "message": "Unknown tool: " + params["name"]}
        return {"jsonrpc": "2.0", "id": rid, "error": err}
    result = {"resultType": "complete", **handler(params.get("arguments", {}))}
    return {"jsonrpc": "2.0", "id": rid, "result": result}
