"""生成全部合成样本与标准答案。所有文件均为虚构的合成数据，不含任何真实记录。

用法：python -m hezhong_ops.docs.synth_docs [--out data]
标准答案取自生成参数，独立于抽取管道。
"""
import argparse
import csv
import io
import json
import random
from datetime import date, timedelta
from pathlib import Path

import docx
import numpy as np
import openpyxl
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

FONTS = ["/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
         "C:/Windows/Fonts/simhei.ttf", "C:/Windows/Fonts/msyh.ttc",
         "/System/Library/Fonts/PingFang.ttc"]
MARK = "合成样本　仅供教学"
SPOKEN = {120: "两小时", 240: "四小时", 60: "一小时", 180: "三小时", 360: "六小时", 480: "八小时"}


def font(size):
    for f in FONTS:
        if Path(f).exists():
            return ImageFont.truetype(f, size)
    raise SystemExit("未找到中文字体，请修改synth_docs.FONTS")


def contract_truth(i, rng):
    major = rng.choice([60, 120, 180])
    normal = rng.choice([240, 360, 480])
    start = date(2026, 1, 1) + timedelta(days=rng.randrange(0, 240))
    return {"contract_no": f"HZ-WB-2026-{i:03d}", "effective_date": start.isoformat(),
            "end_date": (start + timedelta(days=364)).isoformat(),
            "tiers": {"重大": major, "一般": normal},
            # 每四份里有一份：一般故障时限只写在正文，附件表里没有
            "normal_in_body_only": i % 4 == 0,
            "phone": f"138{rng.randrange(10**8):08d}"}


def body_lines(t):
    s, e = date.fromisoformat(t["effective_date"]), date.fromisoformat(t["end_date"])
    lines = [f"合同编号：{t['contract_no']}",
             "甲方：合众通信（虚构）　乙方：示例维保服务商（虚构）",
             f"本合同自{s.year}年{s.month}月{s.day}日起生效，至{e.year}年{e.month}月{e.day}日止。",
             f"乙方值班联系电话：{t['phone']}",
             "乙方接到故障通知后，应按附件服务级别表的时限响应。"]
    if t["normal_in_body_only"]:
        lines.append(f"一般故障的响应时限为{SPOKEN[t['tiers']['一般']]}。")
    return lines


def sla_rows(t):
    rows = [["故障等级", "响应时限", "备注"],
            ["重大", f"{t['tiers']['重大']}分钟", "自通知时起算"]]
    if not t["normal_in_body_only"]:
        rows.append(["一般", f"{t['tiers']['一般']}分钟", ""])
    return rows


def contract_text_pdf(t):
    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    style = ParagraphStyle("z", fontName="STSong-Light", fontSize=11, leading=18)
    buf = io.BytesIO()
    rows = sla_rows(t)
    cmds = [("FONTNAME", (0, 0), (-1, -1), "STSong-Light"), ("GRID", (0, 0), (-1, -1), 0.8, colors.black)]
    if len(rows) > 2:
        cmds.append(("SPAN", (2, 1), (2, 2)))
    story = [Paragraph(MARK, style)] + [Paragraph(x, style) for x in body_lines(t)]
    story += [Spacer(1, 16), Paragraph("附件　服务级别表", style), Spacer(1, 8),
              Table(rows, colWidths=[110, 130, 160], style=TableStyle(cmds))]
    SimpleDocTemplate(buf, invariant=1).build(story)
    return buf.getvalue()


def draw_table(d, x, y, widths, rows, height, span_last=False, broken=0, rng=None):
    total, bottom = sum(widths), y + height * len(rows)
    for r in range(len(rows) + 1):
        yy = y + r * height
        right = x + total
        if span_last and 1 < r < len(rows):
            right = x + total - widths[-1]          # 末列跨行，中间不画横线
        d.line([(x, yy), (right, yy)], fill=0, width=3)
    cx = x
    for w in [0] + widths:
        cx += w
        d.line([(cx, y), (cx, bottom)], fill=0, width=3)
    for _ in range(broken):                          # 断线
        yy = y + rng.randrange(len(rows) + 1) * height
        bx = x + rng.randrange(total - 12)
        d.rectangle([bx, yy - 2, bx + 10, yy + 2], fill=255)
    f = font(28)
    for r, row in enumerate(rows):
        cx = x
        for c, w in enumerate(widths):
            d.text((cx + 16, y + r * height + 14), row[c], font=f, fill=0)
            cx += w


def page_image(lines, rows, widths, span_last=False, broken=0, rng=None, caption=None):
    img = Image.new("L", (1240, 1754), 255)
    d = ImageDraw.Draw(img)
    y = 90
    for line in [MARK] + lines:
        d.text((90, y), line, font=font(30), fill=0)
        y += 62
    if rows:
        if caption:
            d.text((90, y + 20), caption, font=font(30), fill=0)
            y += 82
        draw_table(d, 90, y + 10, widths, rows, 66, span_last, broken, rng)
    return img


def degrade(img, level, rng):
    """level 0清晰；1轻度倾斜与噪声；2较重；3严重模糊。"""
    if level == 0:
        return img
    if level == 3:
        return img.filter(ImageFilter.GaussianBlur(4.5))
    angle = {1: 1.6, 2: 3.5}[level] * rng.choice([-1, 1])
    img = img.rotate(angle, resample=Image.BICUBIC, fillcolor=255)
    a = np.array(img).astype(np.int16)
    gen = np.random.default_rng(rng.randrange(2**32))
    speck = gen.random(a.shape)
    share = {1: 0.001, 2: 0.004}[level]
    a[speck < share] = 0
    a[speck > 1 - share] = 255
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def image_pdf(img):
    buf = io.BytesIO()
    img.convert("L").save(buf, "PDF", resolution=150)
    return buf.getvalue()


def contract_docx(t):
    d = docx.Document()
    d.add_paragraph(MARK)
    for x in body_lines(t):
        d.add_paragraph(x)
    d.add_paragraph("附件　服务级别表")
    rows = sla_rows(t)
    tb = d.add_table(rows=len(rows), cols=3)
    tb.style = "Table Grid"
    for r, row in enumerate(rows):
        for c, v in enumerate(row):
            tb.cell(r, c).text = v
    if len(rows) > 2:
        tb.cell(1, 2).merge(tb.cell(2, 2)).text = rows[1][2]
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def contract_xlsx(t):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "合同信息"
    for x in [MARK] + body_lines(t):
        ws.append([x])
    s = wb.create_sheet("服务级别表")
    for row in sla_rows(t):
        s.append(row)
    if s.max_row > 2:
        s.merge_cells("C2:C3")
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def inspection(i, level, rng):
    day = date(2026, 9, 1) + timedelta(days=i)
    items = [("蓄电池电压", round(rng.uniform(47.0, 54.0), 1)), ("机房温度", round(rng.uniform(18, 32), 1)),
             ("接地电阻", round(rng.uniform(1.0, 4.0), 1))]
    site = f"HZ-S-E-{rng.randrange(1, 200):04d}"
    lines = ["基站巡检报告", f"站点：{site}", f"巡检日期：{day.isoformat()}"]
    rows = [["检查项", "读数"]] + [[n, str(v)] for n, v in items]
    img = page_image(lines, rows, [420, 320], broken=level, rng=rng)
    img = degrade(img, level, rng)
    truth = {"site_ref": site, "inspected_on": day.isoformat(), "items": dict(items)}
    return image_pdf(img), truth


def attachment(i, photo, rng):
    ticket = f"TT-2026{600000 + i:06d}"
    part = f"P-{30200 + i:05d}"
    qty = rng.randrange(1, 4)
    lines = ["备件领用单", f"工单号：{ticket}", f"备件编号：{part}", f"数量：{qty}"]
    truth = {"ticket_id": ticket, "part_no": part, "quantity": qty}
    if photo:                                          # 照片类图片：光照不均并轻微倾斜
        img = page_image(lines, [], [])
        img = degrade(img, 1, rng)
        a = np.array(img).astype(np.float32)
        a *= np.linspace(0.75, 1.0, a.shape[1])[None, :]
        buf = io.BytesIO()
        Image.fromarray(a.astype(np.uint8)).save(buf, "JPEG", quality=85)
        return buf.getvalue(), "jpg", truth
    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    style = ParagraphStyle("z", fontName="STSong-Light", fontSize=12, leading=22)
    buf = io.BytesIO()
    SimpleDocTemplate(buf, invariant=1).build([Paragraph(x, style) for x in [MARK] + lines])
    return buf.getvalue(), "pdf", truth


def hand_checklist():
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "清单"
    ws.append(["备件编号", "数量", "合计"])
    ws.append(["P-30201", 2, "=SUM(B2:B3)"])     # openpyxl写出的公式没有缓存值
    ws.append(["P-30202", 1, None])
    h = wb.create_sheet("旧清单")
    h.append(["备件编号", "数量"])
    h.append(["P-30199", 5])
    h.sheet_state = "hidden"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def generate(out, seed=11):
    rng = random.Random(seed)
    root = Path(out)
    (root / "files").mkdir(parents=True, exist_ok=True)
    manifest = []

    def put(name, data, doc_type, carrier, group, split, truth, quality=0):
        (root / "files" / name).write_bytes(data)
        manifest.append({"file": name, "doc_type": doc_type, "carrier": carrier, "group": group,
                         "split": split, "quality": quality, "gold": truth})

    contracts = []
    for i in range(1, 13):
        t = contract_truth(i, rng)
        contracts.append(t)
        split, g = ("holdout" if i % 3 == 0 else "dev"), t["contract_no"]   # 同一合同的各载体同组
        no = f"c{i:02d}"
        put(f"{no}_text.pdf", contract_text_pdf(t), "contract", "text_pdf", g, split, t)
        level = 1 if i % 2 else 0
        img = page_image(body_lines(t), sla_rows(t), [240, 260, 360],
                         span_last=not t["normal_in_body_only"], rng=rng, caption="附件　服务级别表")
        put(f"{no}_scan.pdf", image_pdf(degrade(img, level, rng)), "contract", "scan_pdf", g, split, t, level)
        put(f"{no}.docx", contract_docx(t), "contract", "docx", g, split, t)
        put(f"{no}.xlsx", contract_xlsx(t), "contract", "xlsx", g, split, t)
    for i in range(1, 13):
        level = (i - 1) % 4                             # 三种强度的退化，另有清晰页作对照
        data, truth = inspection(i, level, rng)
        put(f"i{i:02d}.pdf", data, "inspection", "scan_pdf", f"insp-{i}",
            "holdout" if i > 8 else "dev", truth, level)
    for i in range(1, 9):
        data, ext, truth = attachment(i, i % 2 == 0, rng)
        put(f"a{i:02d}.{ext}", data, "attachment", "photo" if ext == "jpg" else "text_pdf",
            f"att-{i}", "holdout" if i > 5 else "dev", truth, 1 if ext == "jpg" else 0)
    put("handmade_list.xlsx", hand_checklist(), "checklist", "xlsx", "hand", "dev", {})

    with open(root / "ledger.csv", "w", newline="", encoding="utf-8") as f:     # 合同台账与工单、备件清单
        w = csv.writer(f)
        w.writerow(["kind", "id"])
        w.writerows([["contract", c["contract_no"]] for c in contracts])
        for i in range(1, 9):
            w.writerows([["ticket", f"TT-2026{600000 + i:06d}"], ["part", f"P-{30200 + i:05d}"]])
    (root / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data")
    args = ap.parse_args()
    print(f"已生成{len(generate(args.out))}份合成文件，见{args.out}/")
