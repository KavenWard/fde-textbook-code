from dataclasses import dataclass, field
from jsonschema import Draft202012Validator
 
 
@dataclass
class Caller:
    scopes: set = field(default_factory=set)
    sites: set = field(default_factory=set)
 
 
def err(kind, message):
    return {"ok": False, "error": {"type": kind, "message": message}}
 
 
def validate_call(contract, args, caller, tickets):
    """依次做结构、业务引用、权限、当前状态四层校验，通过时返回None。"""
    validator = Draft202012Validator(contract["input_schema"])
    problems = list(validator.iter_errors(args))
    if problems:
        return err("invalid_params", problems[0].message)
    ticket = tickets.get(args["ticket_id"])
    if ticket is None:
        return err("not_found", "工单不存在")
    if (contract["required_scope"] not in caller.scopes
            or ticket["site"] not in caller.sites):
        return err("forbidden", "调用者无权操作该工单")
    if ticket["status"] == "closed":
        return err("conflict", "工单已关闭，不能追加备注")
    return None
