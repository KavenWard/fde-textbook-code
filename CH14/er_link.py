# 正文代码块14-4
import re
from er_normalize import normalize_site

SITE = re.compile(r"(?<![A-Za-z0-9])(?:HZ-S-[EW]-\d{4}|[EW]\d{1,4}|(?:东区|西区)\d{1,4}站)(?![A-Za-z0-9])", re.IGNORECASE)
CLUE_SITE = ("站", "机房")            # 示意：邻近出现这些词，倾向是站点
CLUE_OTHER = ("型号", "板卡", "设备")  # 示意：邻近出现这些词，倾向是设备型号


def link_sites(text: str, register: set, window: int = 6):
    """在文本中找出站点提及，返回带原文位置和状态的链接记录。"""
    out = []
    for m in SITE.finditer(text):
        raw, s, e = m.group(), m.start(), m.end()
        left = re.split(r"[，。；：、\s]", text[max(0, s - window):s])[-1]   # 线索只取同一分句内
        right = re.split(r"[，。；：、\s]", text[e:e + window])[0]
        ctx = left + right
        status, key = "linked", normalize_site(raw)
        if re.fullmatch(r"[EW]\d{1,4}", raw, re.I):          # 短写法同时可能是型号
            site, other = any(w in ctx for w in CLUE_SITE), any(w in ctx for w in CLUE_OTHER)
            if other and not site:
                status, key = "not_site", None
            elif site == other:                         # 线索冲突或没有线索
                status, key = "ambiguous", None
        if status == "linked" and key not in register:
            status = "not_in_register"                  # 格式合法，台账中没有：拒识
        out.append({"raw": raw, "span": (s, e), "canonical": key, "status": status})
    return out
