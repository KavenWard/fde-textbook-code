# 正文代码块14-1
import re

REGION = {"东区": "E", "西区": "W"}   # 示意，完整映射取自受控词表


def normalize_site(raw: str):
    """把常见写法统一为 HZ-S-{区域码}-{四位序号}，无法确定时返回 None，不猜测。"""
    s = raw.strip().upper().replace("－", "-").replace("—", "-")
    m = re.fullmatch(r"HZ-S-([A-Z])-(\d{1,4})", s)
    if not m:
        m = re.fullmatch(r"([A-Z])(\d{1,4})", s)                 # 如 E173
    if m:
        return f"HZ-S-{m.group(1)}-{int(m.group(2)):04d}"
    m = re.fullmatch(r"(东区|西区)(\d{1,4})站", s)               # 如 东区173站
    if m:
        return f"HZ-S-{REGION[m.group(1)]}-{int(m.group(2)):04d}"
    return None


def exact_match(raw: str, register: set):
    """返回（规范编号，状态）。状态：matched / not_in_register / unparsed。"""
    key = normalize_site(raw)
    if key is None:
        return None, "unparsed"
    return (key, "matched") if key in register else (key, "not_in_register")
