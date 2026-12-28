"""原生结构：docx与xlsx直接读结构，不做识别。合并关系原样保留。"""
import io

import docx
import openpyxl
from docx.table import Table
from docx.text.paragraph import Paragraph


def read_docx(data, out):
    d = docx.Document(io.BytesIO(data))
    t_no = 0
    for child in d.element.body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            text = Paragraph(child, d).text.strip()
            if text:
                out.add("line", text, {"para": len(out.elements)})
        elif tag == "tbl":
            table, t_id = Table(child, d), f"t{t_no}"
            t_no += 1
            seen = {}
            for r, row in enumerate(table.rows):
                for c, cell in enumerate(row.cells):
                    seen.setdefault(cell._tc, []).append((r, c))
            for tc, at in seen.items():
                r, c = min(at)
                text = "".join(t.text or "" for t in tc.iter() if t.tag.endswith("}t"))
                out.add_cell(t_id, r, c, text.strip(), {"table": t_id, "row": r, "col": c},
                             row_span=len({a for a, _ in at}), col_span=len({b for _, b in at}))
    out.path_used[1] = "native"


def read_xlsx(data, out):
    values = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
    formulas = openpyxl.load_workbook(io.BytesIO(data), data_only=False)
    for s_no, ws in enumerate(values.worksheets):
        t_id, hidden = f"t{s_no}", ws.sheet_state != "visible"
        if hidden:
            out.flags.append(f"hidden_sheet:{ws.title}")
        merged = {}
        for m in ws.merged_cells.ranges:
            for r in range(m.min_row, m.max_row + 1):
                for c in range(m.min_col, m.max_col + 1):
                    merged[(r, c)] = (m.min_row, m.min_col, m.max_row - m.min_row + 1,
                                      m.max_col - m.min_col + 1)
        for row in formulas[ws.title].iter_rows():
            for f in row:
                r, c = f.row, f.column
                top = merged.get((r, c))
                if top and top[:2] != (r, c):
                    continue
                v = ws.cell(r, c).value
                loc = {"sheet": ws.title, "cell": f.coordinate, "hidden": hidden}
                if v is None and f.data_type == "f":
                    out.flags.append(f"formula_without_cache:{ws.title}!{f.coordinate}")
                    text = ""
                elif v is None:
                    continue
                else:
                    text = v.date().isoformat() if hasattr(v, "date") else str(v)
                out.add_cell(t_id, r - 1, c - 1, text.strip(), loc,
                             row_span=top[2] if top else 1, col_span=top[3] if top else 1)
    out.path_used[1] = "native"
