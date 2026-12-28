# 正文代码块14-5
import hashlib
import json
from datetime import datetime, timezone
from zoneinfo import ZoneInfo


def to_utc(local_str: str, tz_name: str):
    """把不带偏移的本地时间按给定时区换成UTC，返回（候选时刻列表，状态）。
    状态：ok / ambiguous（夏令时回拨，出现两次）/ nonexistent（夏令时跳过）。"""
    naive, tz = datetime.strptime(local_str, "%Y-%m-%d %H:%M:%S"), ZoneInfo(tz_name)
    a = naive.replace(tzinfo=tz, fold=0).astimezone(timezone.utc)
    b = naive.replace(tzinfo=tz, fold=1).astimezone(timezone.utc)
    if a == b:
        return [a], "ok"
    back = a.astimezone(tz).replace(tzinfo=None)
    return ([], "nonexistent") if back != naive else (sorted([a, b]), "ambiguous")


def event_id(source: str, source_key: str, event_type: str, raw_time: str) -> str:
    """由来源、原始键、事件类型和原始时间串决定，重复导入得到同一个标识。"""
    s = json.dumps([source, source_key, event_type, raw_time], ensure_ascii=False)
    return hashlib.sha256(s.encode("utf-8")).hexdigest()
