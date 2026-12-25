# tests/test_rules.py：时限边界、在等判断、换件说法清单（每条一个反例）
from datetime import datetime, timedelta
import pytest

from hezhong_ops.rules import core

START = "2026-03-02 06:00"


@pytest.mark.parametrize("left, expected",
                         [(31, "ok"), (30, "near"), (1, "near"), (0, "near"), (-1, "over")])
def test_deadline_boundaries(left, expected):
    now = datetime.strptime(START, core.FMT) + timedelta(minutes=120 - left)
    assert core.deadline_status(START, now.strftime(core.FMT), 120, 30) == expected


def test_arrived_ticket_is_settled_by_arrival_time():
    assert core.deadline_status(START, "2026-03-02 12:00", 120, 30, "2026-03-02 07:59") == "ok"
    assert core.deadline_status(START, "2026-03-02 12:00", 120, 30, "2026-03-02 08:01") == "over"


def test_waiting_only_for_not_arrived():
    assert core.is_waiting([{"state": "未到库"}])
    assert not core.is_waiting([{"state": "已到库待领出"}, {"state": "已领出"}])


COUNTER = {                      # 清单条目→不应被该条目命中的反例
    "(暂不|不需|无需)更?换": "需更换基带板",
    "已更换": "需更换电源模块",
    "需更换": "复位后恢复，无需备件",
    "(?<!等)待换": "等待换班后复查",
    "整板替换": "整板检查正常",
    "换新板": "换班后新板卡运行正常",
    "重装一块新的": "重装软件后恢复",
}


def test_every_entry_has_a_counter_example():
    assert {w["word"] for w in core.load_words()} == set(COUNTER)


@pytest.mark.parametrize("word", list(COUNTER))
def test_counter_example(word):
    _, hits = core.swap_intent(COUNTER[word], core.load_words())
    assert word not in [h["word"] for h in hits]


@pytest.mark.parametrize("text, value", [
    ("暂不更换，继续观察", "cannot_judge"), ("已更换，复测正常", "no_swap"),
    ("板卡烧毁，需重装一块新的", "requires_swap"), ("软件重启后恢复", "no_swap")])
def test_intent(text, value):
    assert core.swap_intent(text, core.load_words())[0] == value
