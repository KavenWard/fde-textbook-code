from pydantic import BaseModel, ConfigDict, Field
 
 
class AddTicketNoteInput(BaseModel):
    model_config = ConfigDict(extra="forbid")  # 对应additionalProperties为false
    ticket_id: str = Field(pattern=r"^TT-[0-9]{10}$")
    text: str = Field(min_length=1, max_length=500)
    idempotency_key: str = Field(min_length=16, max_length=64)
 
 
def input_schema():
    """由类型定义生成输入模式，去掉只用于显示的title字段。"""
    schema = AddTicketNoteInput.model_json_schema()
    schema.pop("title", None)
    for prop in schema["properties"].values():
        prop.pop("title", None)
    return schema
 
 
def schema_matches_contract(contract):
    return input_schema() == contract["input_schema"]
