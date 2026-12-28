import hashlib, json
 
def definition_digest(tool):
    # 对完整定义计算摘要：名称、描述、模式、注解全部参与
    keys = sorted(tool)  # 覆盖发布的全部定义字段，不只取固定子集
    # 包括图标、扩展元数据等可能影响行为的字段
    body = {k: tool.get(k) for k in keys}
    text = json.dumps(body, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"))
    return hashlib.sha256(text.encode()).hexdigest()
 
def compare_with_pins(listed_tools, pins):
    # pins: 工具名 -> 评审通过时记录的摘要；返回需要重新批准的工具
    changed, unknown = [], []
    for t in listed_tools:
        pin = pins.get(t["name"])
        if pin is None:
            unknown.append(t["name"])         # 未评审过的新工具
        elif pin != definition_digest(t):
            changed.append(t["name"])         # 定义已变化
    return {"changed": changed, "unknown": unknown}
