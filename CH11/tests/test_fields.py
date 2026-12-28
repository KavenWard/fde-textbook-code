"""模式、规范化与依据核对。"""
import pytest
from pydantic import ValidationError

from hezhong_ops.docs.ir import ParsedDoc
from hezhong_ops.docs.normalize import minutes
from hezhong_ops.docs.schema import Field, Loc
from hezhong_ops.docs.validate import grounded


@pytest.mark.parametrize("text,value", [("两小时", 120), ("120分钟", 120), ("4个小时", 240), ("尽快", None)])
def test_minutes(text, value):
    assert minutes(text) == value


def test_missing_statuses_cannot_carry_a_value():
    for status in ("absent", "unrecognized", "not_applicable"):
        with pytest.raises(ValidationError):
            Field[int](status=status, value=0)


def test_grounding_rejects_value_not_derived_from_source():
    doc = ParsedDoc("d", {}, {})
    e = doc.add("line", "重大故障两小时内响应", {"page": 1})
    src = [Loc(doc_id="d", element_id=e.id)]
    assert grounded(doc, Field[int](status="present", value=120, raw_text="两小时", source=src))
    assert not grounded(doc, Field[int](status="present", value=30, raw_text="两小时", source=src))
    assert not grounded(doc, Field[int](status="present", value=120, raw_text="120分钟", source=src))
