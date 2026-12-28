"""文档库服务器：检索返回片段与句柄，读取时重新校验权限。语料为合成内容。"""
import json, pathlib

from pydantic import BaseModel

from context import fail, require, seal, unseal
from strict_server import ContractServer

HERE = pathlib.Path(__file__).parent
CONTRACTS = {n: json.loads((HERE / "contracts" / f"{n}.json").read_text("utf-8"))
             for n in ("search_manuals", "get_passage")}
# (片段编号, 适用站点, 文档版本, 正文)
PASSAGES = [
    ("M1-01", "HZ-S-E-0001", "v2", "基带板卡告警时，先核对指示灯状态，再检查供电模块。"),
    ("M1-02", "HZ-S-E-0001", "v2", "更换基带板卡前须确认备件型号，并记录旧件序列号。"),
    ("M2-01", "HZ-S-W-0002", "v1", "传输链路告警时，先测量收光功率。"),
]
mcp = ContractServer("manuals", CONTRACTS)


class Hit(BaseModel):
    handle: str
    snippet: str
    doc_version: str


class Hits(BaseModel):
    hits: list[Hit]


class Passage(BaseModel):
    text: str
    doc_version: str


@mcp.tool()
def search_manuals(query: str) -> Hits:
    """按关键词检索手册片段（示意，未使用第13章的索引），只读。"""
    name, caller = require("docs:read")
    words = query.split()
    found = [p for p in PASSAGES if p[1] in caller.sites and any(w in p[3] for w in words)]
    return Hits(hits=[Hit(handle=seal({"id": p[0], "caller": name}),
                          snippet=p[3][:20], doc_version=p[2]) for p in found[:5]])


@mcp.tool()
def get_passage(handle: str) -> Passage:
    """按检索返回的句柄读取片段全文，只读。"""
    name, caller = require("docs:read")
    data = unseal(handle)
    for pid, site, version, text in PASSAGES:
        if pid == data["id"] and data["caller"] == name and site in caller.sites:
            return Passage(text=text, doc_version=version)
    fail("not_found", "片段不存在")


if __name__ == "__main__":
    mcp.run()
