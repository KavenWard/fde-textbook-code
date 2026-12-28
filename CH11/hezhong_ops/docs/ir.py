"""中间表示的最小字段（代码11-1）。下游只依赖它，不依赖具体解析工具。"""
from dataclasses import dataclass, field


@dataclass
class Element:
    id: str                  # 元素标识
    kind: str                # page / block / line / word / cell 等
    text: str
    loc: dict                # 位置，写法随格式而变，见表11-1
    order: int               # 阅读顺序
    conf: float | None = None   # 来源信号，如识别分数；原生结构为 None
    parent: str | None = None   # 所属元素


@dataclass
class Cell(Element):
    table_id: str = ""
    row: int = 0
    col: int = 0
    row_span: int = 1
    col_span: int = 1


@dataclass
class ParsedDoc:
    doc_id: str              # 原件的内容摘要
    path_used: dict          # 每页走的路径：native / text_layer / ocr
    versions: dict           # 解析器、模型、管道版本
    elements: list = field(default_factory=list)
    flags: list = field(default_factory=list)   # 解析阶段发现的问题

    def add(self, kind, text, loc, conf=None, parent=None):
        n = len(self.elements)
        e = Element(f"e{n:04d}", kind, text, loc, n, conf, parent)
        self.elements.append(e)
        return e

    def add_cell(self, table_id, row, col, text, loc, conf=None, row_span=1, col_span=1):
        n = len(self.elements)
        c = Cell(f"e{n:04d}", "cell", text, loc, n, conf, table_id,
                 table_id, row, col, row_span, col_span)
        self.elements.append(c)
        return c

    def by_id(self, element_id):
        return next((e for e in self.elements if e.id == element_id), None)

    def tables(self):
        out = {}
        for e in self.elements:
            if isinstance(e, Cell):
                out.setdefault(e.table_id, []).append(e)
        return out
