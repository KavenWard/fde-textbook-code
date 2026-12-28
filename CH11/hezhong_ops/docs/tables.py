"""视觉表格的结构识别与续表继承（11.3）。用框线定位单元格，只适用于有框线的表。"""
import cv2
import numpy as np

from .ocr import read_line


def _lines(binary, horizontal):
    """先开运算去掉文字笔画，再闭运算修补轻微断线。次序不能颠倒。"""
    h, w = binary.shape
    size = w // 25 if horizontal else h // 40
    k = cv2.getStructuringElement(cv2.MORPH_RECT, (size, 1) if horizontal else (1, size))
    gap = cv2.getStructuringElement(cv2.MORPH_RECT, (17, 1) if horizontal else (1, 17))
    return cv2.morphologyEx(cv2.morphologyEx(binary, cv2.MORPH_OPEN, k), cv2.MORPH_CLOSE, gap)


def _positions(mask, axis, min_len):
    proj = (mask > 0).sum(axis=axis)
    idx = np.where(proj >= min_len)[0]
    groups = []
    for i in idx:
        if groups and i - groups[-1][-1] <= 4:
            groups[-1].append(i)
        else:
            groups.append([i])
    return [int(np.mean(g)) for g in groups]


def find_grid(gray):
    """返回(竖线横坐标, 横线纵坐标, 竖线掩膜, 横线掩膜)；没有表格时返回None。"""
    binary = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C,
                                   cv2.THRESH_BINARY_INV, 31, 15)
    hm, vm = _lines(binary, True), _lines(binary, False)
    ys = _positions(hm, 1, gray.shape[1] * 0.3)
    if len(ys) < 2:
        return None
    xs = _positions(vm[ys[0]:ys[-1]], 0, (ys[-1] - ys[0]) * 0.5)
    if len(xs) < 2:
        return None
    return xs, ys, vm, hm


def _has_line(mask, y, x0, x1):
    band = mask[max(y - 4, 0):y + 5, x0 + 5:x1 - 5]
    return band.size > 0 and (band.max(axis=0) > 0).mean() > 0.5


def read_cell(img):
    """单元格识别分数偏低时换一个缩放比例重读，取分数高者。"""
    text, conf = read_line(img, psm=7)
    if conf < 0.8 and img.size:
        small = cv2.resize(img, None, fx=0.75, fy=0.75, interpolation=cv2.INTER_AREA)
        text2, conf2 = read_line(small, psm=7)
        if conf2 > conf:
            return text2, conf2
    return text, conf


def read_table(gray, grid, out, table_id, page):
    xs, ys, _, hm = grid
    for c in range(len(xs) - 1):
        r = 0
        while r < len(ys) - 1:
            span = 1       # 单元格下沿没有横线，即跨行
            while r + span < len(ys) - 1 and not _has_line(hm, ys[r + span], xs[c], xs[c + 1]):
                span += 1
            x0, x1, y0, y1 = xs[c], xs[c + 1], ys[r], ys[r + span]
            text, conf = read_cell(gray[y0 + 4:y1 - 3, x0 + 4:x1 - 3])
            out.add_cell(table_id, r, c, text,
                         {"page": page, "bbox": [x0, y0, x1, y1]}, conf, row_span=span)
            r += span


def inherit_header(out, prev_id, next_id, header_words):
    """续页首行不含表头时继承上一页表头；列数不一致时不猜，置标记转人工。"""
    tables = out.tables()
    prev, nxt = tables[prev_id], tables[next_id]
    first = "".join(c.text for c in nxt if c.row == 0)
    if any(w in first for w in header_words):
        return
    n_prev = max(c.col for c in prev) + 1
    n_next = max(c.col for c in nxt) + 1
    if n_prev != n_next:
        out.flags.append("continuation_column_mismatch")
        return
    offset = max(c.row for c in prev) + 1
    for c in nxt:
        c.table_id, c.parent, c.row = prev_id, prev_id, c.row + offset
    out.flags.append("header_inherited")


def as_records(cells):
    """按表头展开为行记录：{列名: 单元格}；跨行单元格复制到它覆盖的各行。"""
    head = {c.col: c.text.replace(" ", "") for c in cells if c.row == 0}
    rows = {}
    for c in cells:
        for r in range(c.row, c.row + c.row_span):
            if r > 0:
                rows.setdefault(r, {})[head.get(c.col, f"col{c.col}")] = c
    return [rows[r] for r in sorted(rows)]
