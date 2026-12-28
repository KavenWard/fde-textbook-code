# 正文代码块13-2　块记录与入库检查
import hashlib
from dataclasses import dataclass
INDEXABLE = {"有效", "待核实", "冲突待裁定", "已被取代"}   # 草稿、已退役、已撤回不入
LABELS = {"内部", "受限", "严格受限"}

@dataclass
class ChunkRecord:
    doc_id: str; version: str; scope: list      # 来自登记表
    status: str; label: str                     # 状态与访问标签（继承，段落可更严）
    start: int; end: int                        # 块在原文中的字符区间（来源位置）
    title_path: str; text: str

    @property
    def chunk_id(self):                         # 稳定标识：重跑得到同一编号
        key = f"{self.doc_id}|{self.version}|{self.start}|{self.end}"
        return hashlib.sha1(key.encode()).hexdigest()[:16]

    @property
    def content_hash(self):
        return hashlib.sha1(self.text.encode()).hexdigest()[:16]

def check(rec, holdout_docs, source_len):
    why = []
    if not (rec.doc_id and rec.version and rec.scope) or "未知" in rec.scope:
        why.append("必填字段缺失或适用范围未知")
    if rec.status not in INDEXABLE: why.append(f"状态不允许检索：{rec.status}")
    if rec.label not in LABELS: why.append("访问标签缺失或不在取值表内")
    if rec.doc_id in holdout_docs: why.append("属于留出答案隔离清单，不得入索引")
    if not (0 <= rec.start < rec.end <= source_len): why.append("来源位置越界")
    if not rec.text.strip(): why.append("正文为空")
    return why
