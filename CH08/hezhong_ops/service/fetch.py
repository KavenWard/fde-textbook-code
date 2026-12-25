# hezhong_ops/service/fetch.py（示意）：取数。整个切片中唯一读取源系统的环节，只读。
from dataclasses import dataclass

from ..rules.core import PART_STATES

# TEMP:个人只读账号取数（账号在部署配置中，不入仓库）
ACCESS_LIST = ("tickets", "parts", "contracts")      # 经批准的读取范围


class ReadError(Exception):
    """超时、无权限、记录不存在。"""


class FieldError(Exception):
    def __init__(self, record_id, field):
        super().__init__(f"{record_id}.{field}")
        self.record_id, self.field = record_id, field


class RecordSource:
    """用一份记录字典代替源系统；真实适配器须实现同样的read方法，且只读。"""

    def __init__(self, records):
        self._records = records

    def read(self, ticket_id):
        if ticket_id not in self._records:
            raise ReadError(f"记录不存在：{ticket_id}")
        return {k: dict(v) for k, v in self._records.items()}


@dataclass(frozen=True)
class Snapshot:
    ticket: dict
    parts: dict
    reservations: dict
    contracts: dict
    seen: tuple


REQUIRED = {"ticket": ("desc", "opened_at"), "ticket_part": ("part_id", "state"),
            "reservation": ("part_id", "state"), "contract": ("response_minutes",)}


def fetch(ticket_id, source, retries=1) -> Snapshot:
    for attempt in range(retries + 1):           # 只有读取失败允许重试一次
        try:
            records = source.read(ticket_id)
            break
        except ReadError:
            if attempt == retries:
                raise
    groups = {kind: {} for kind in REQUIRED}
    for rid, rec in records.items():
        kind = rec.get("type")
        if kind not in groups:
            raise FieldError(rid, "type")
        for name in REQUIRED[kind]:
            if rec.get(name) in (None, ""):
                raise FieldError(rid, name)
        if kind == "ticket_part" and rec["state"] not in PART_STATES:
            raise FieldError(rid, "state")
        if kind == "contract" and rec["response_minutes"] not in (120, 240):
            raise FieldError(rid, "response_minutes")
        groups[kind][rid] = rec
    return Snapshot(groups["ticket"][ticket_id], groups["ticket_part"], groups["reservation"],
                    groups["contract"], tuple(records))
