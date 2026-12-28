"""接入、路径选择与解析：所有路径输出同一中间表示。"""
import hashlib
import io

import numpy as np
import pdfplumber
import pypdfium2 as pdfium
from PIL import Image

from . import intake, native, ocr, tables
from .ir import ParsedDoc

VERSIONS = {"pipeline": "p1.0", "parser": "native+pdfplumber+tesseract", "model": "standin-1"}
TABLE_HEADER = ("站点类别", "故障等级", "时限", "检查项", "读数")


def _text_layer_ok(page):
    text = page.extract_text() or ""
    bad = sum(1 for ch in text if ch == "\ufffd" or "(cid:" in ch)
    n = len(text.replace(" ", ""))
    enough = n >= 10 or (n > 0 and not getattr(page, "images", []))   # 续页可能只有几个字
    return enough and bad / max(len(text), 1) < 0.05


def _read_text_page(page, out, no):
    found = page.find_tables()
    boxes = [t.bbox for t in found]

    def outside(obj):
        mid = ((obj["x0"] + obj["x1"]) / 2, (obj["top"] + obj["bottom"]) / 2)
        return not any(b[0] <= mid[0] <= b[2] and b[1] <= mid[1] <= b[3] for b in boxes)

    for line in page.filter(lambda o: o.get("object_type") != "char" or outside(o)).extract_text_lines():
        out.add("line", line["text"], {"page": no, "bbox": [line["x0"], line["top"], line["x1"], line["bottom"]]})
    ids = []
    for i, t in enumerate(found):
        t_id = f"p{no}t{i}"
        ids.append(t_id)
        cols = sorted({round(c[0]) for c in t.cells})
        rows = sorted({round(c[1]) for c in t.cells})
        for c in t.cells:
            text = (page.crop(c).extract_text() or "").strip()
            r, col = rows.index(round(c[1])), cols.index(round(c[0]))
            span = sum(1 for y in rows if round(c[1]) <= y < round(c[3]) - 2)
            out.add_cell(t_id, r, col, text, {"page": no, "bbox": list(c)}, row_span=max(span, 1))
    return ids


def _read_image_page(gray, out, no):
    grade, reason, m = ocr.assess(gray)
    out.path_used[no] = "ocr" if grade != "reject" else "rejected"
    if grade == "reject":
        raise intake.Rejected(f"第{no}页{reason}，请重拍或重扫", kind="quality")
    if grade == "enhance":
        gray = ocr.enhance(gray, m)
        out.flags.append(f"enhanced:p{no}")
    grid = tables.find_grid(gray)
    masked, ids = gray.copy(), []
    if grid:
        xs, ys = grid[0], grid[1]
        tables.read_table(gray, grid, out, f"p{no}t0", no)
        ids.append(f"p{no}t0")
        masked[max(ys[0] - 4, 0):ys[-1] + 5, max(xs[0] - 4, 0):xs[-1] + 5] = 255
    ink = (masked < 128).sum(axis=1) > 2
    y = 0
    while y < len(ink):                       # 按水平投影切行
        if ink[y]:
            end = y
            while end < len(ink) and ink[end]:
                end += 1
            if end - y >= 15:
                text, conf = ocr.read_line(masked[max(y - 6, 0):end + 6])
                if text:
                    out.add("line", text, {"page": no, "bbox": [0, y, gray.shape[1], end]}, conf)
            y = end
        y += 1
    return ids


def parse(name, data):
    kind, notes = intake.check(name, data)
    out = ParsedDoc(hashlib.sha256(data).hexdigest(), {}, dict(VERSIONS), flags=list(notes))
    if kind == "docx":
        native.read_docx(data, out)
    elif kind == "xlsx":
        native.read_xlsx(data, out)
    elif kind in ("png", "jpeg"):
        _read_image_page(np.array(Image.open(io.BytesIO(data)).convert("L")), out, 1)
    else:
        page_tables = []
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            images = pdfium.PdfDocument(data)
            for no, page in enumerate(pdf.pages, 1):
                if _text_layer_ok(page):          # 有可信文本层的页不重做识别
                    out.path_used[no] = "text_layer"
                    page_tables.append(_read_text_page(page, out, no))
                else:
                    img = images[no - 1].render(scale=150 / 72, grayscale=True).to_pil().convert("L")
                    page_tables.append(_read_image_page(np.array(img), out, no))
        for prev, nxt in zip(page_tables, page_tables[1:]):
            if prev and nxt:
                tables.inherit_header(out, prev[-1], nxt[0], TABLE_HEADER)
    return out
