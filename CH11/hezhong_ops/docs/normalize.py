"""规范化由程序完成，不由模型决定。"""
import re
from datetime import date

CN = {"一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6,
      "七": 7, "八": 8, "九": 9, "十": 10}
DUR = re.compile(r"(\d+(?:\.\d+)?|[一二两三四五六七八九十])\s*(分钟|个?小时|min|h)")


def minutes(text):
    """“两小时”“120分钟”“2h”都化为120。读不出时返回None。"""
    m = DUR.search(text or "")
    if not m:
        return None
    n = CN[m[1]] if m[1] in CN else float(m[1])
    return int(n * (60 if m[2] in ("小时", "个小时", "h") else 1))


def iso_date(text):
    m = re.search(r"(20\d\d)\s*[-/.年]\s*(\d{1,2})\s*[-/.月]\s*(\d{1,2})", text or "")
    if not m:
        return None
    try:
        return date(int(m[1]), int(m[2]), int(m[3]))
    except ValueError:
        return None


def squeeze(text):
    """去掉识别结果中汉字之间的空格，保留原文另存。"""
    return re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])", "", (text or "").strip())
