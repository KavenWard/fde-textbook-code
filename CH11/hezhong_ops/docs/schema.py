"""抽取模式（代码11-2）。三种“没有值”分开表示，原文与规范化值同时保存。"""
from datetime import date
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, model_validator

T = TypeVar("T")


class Loc(BaseModel):
    doc_id: str
    page: int | None = None
    element_id: str            # 指向中间表示中的元素


class Field(BaseModel, Generic[T]):
    model_config = ConfigDict(extra="forbid")
    status: Literal["present", "absent", "unrecognized", "not_applicable"]
    value: T | None = None     # 规范化后的值
    raw_text: str | None = None  # 原文片段
    source: list[Loc] = []     # 来源位置

    @model_validator(mode="after")
    def _value_matches_status(self):
        if self.status == "present" and self.value in (None, ""):
            raise ValueError("present必须带值")
        if self.status != "present" and self.value is not None:
            raise ValueError("没有值的三种情形不得带值，空串和0也不行")
        return self


class ResponseTier(BaseModel):
    severity: Literal["重大", "一般"]
    minutes: Field[int]


class ServiceContract(BaseModel):
    schema_version: str = "c1"
    contract_no: Field[str]
    effective_date: Field[date]
    end_date: Field[date]
    tiers: list[ResponseTier]  # 一对多


class CheckItem(BaseModel):
    name: str
    value: Field[float]


class InspectionReport(BaseModel):
    schema_version: str = "i1"
    site_ref: Field[str]       # 保留原文写法，不在此归一
    inspected_on: Field[date]
    items: list[CheckItem]


class TicketAttachment(BaseModel):
    schema_version: str = "a1"
    ticket_id: Field[str]
    part_no: Field[str]
    quantity: Field[int]


SCHEMAS = {"contract": ServiceContract, "inspection": InspectionReport,
           "attachment": TicketAttachment}
