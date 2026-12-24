import copy
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from hezhong_ops.ingest import compat, contract as ct

CONTRACT = Path(__file__).resolve().parents[1] / "hezhong_ops" / "ingest" / "contracts" / "trouble_tickets_export.yaml"


def base():
    return ct.load_contract(CONTRACT)


def one(old, new):
    ch = compat.diff(old, new)
    assert len(ch) == 1, ch
    return ch[0]


def test_add_optional_field():
    new = base(); new["fields"].append({"name": "region", "type": "string"})
    c = one(base(), new)
    assert (c.kind, c.read_new, c.read_old, c.bump) == ("新增可选字段", "可以", "可以", "minor")


def test_add_required_field_is_major():
    new = base(); new["fields"].append({"name": "region", "type": "string", "required": True})
    c = one(base(), new)
    assert (c.read_new, c.read_old, c.bump) == ("可以", "不可以", "major")


def test_remove_field_is_major():
    new = base(); new["fields"] = [f for f in new["fields"] if f["name"] != "ne_id"]
    c = one(base(), new)
    assert (c.kind, c.read_new, c.bump) == ("删除字段", "不可以", "major")


def test_type_change_is_major():
    new = base()
    next(f for f in new["fields"] if f["name"] == "opened_at")["type"] = "string"
    assert one(base(), new).bump == "major"


def test_add_allowed_value_is_conditional_minor():
    new = base()
    next(f for f in new["fields"] if f["name"] == "status")["allowed"].append("挂起")
    c = one(base(), new)
    assert (c.kind, c.read_new, c.bump) == ("增加允许取值", "有条件", "minor")


def test_meaning_change_with_same_name_and_type():
    new = base()
    f = next(f for f in new["fields"] if f["name"] == "status")
    f["meaning"] = "工单状态；已解决指根因已关闭"
    f["meaning_changed"] = True
    c = one(base(), new)
    assert (c.kind, c.bump) == ("改变字段含义", "major")


def test_wording_only_change_is_patch():
    new = base()
    next(f for f in new["fields"] if f["name"] == "ticket_id")["meaning"] = "工单编号（说明文字修订）"
    assert one(base(), new).bump == "patch"


def test_version_check():
    old = base(); new = copy.deepcopy(old)
    new["fields"].append({"name": "region", "type": "string", "required": True})
    new["version"] = "0.2.0"                 # 只升次版本，不够
    ok, msg = compat.check_version(old, new)
    assert not ok and "major" in msg
    new["version"] = "1.0.0"
    assert compat.check_version(old, new)[0]
