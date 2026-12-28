import csv, datetime
STATUS = {"A": "in_service", "S": "spare", "R": "repair"}
 
class StaleExport(Exception):
    pass
 
def load_export(text, now, max_age_h=26):
    # 第一行形如 #EXPORT 2026-11-24T02:00:00+00:00，其余为分号分隔的记录
    lines = text.strip().splitlines()
    if not lines or not lines[0].startswith("#EXPORT "): raise ValueError("导出文件头无效")
    head, *rows = lines
    as_of = datetime.datetime.fromisoformat(head.split()[1])
    if as_of.utcoffset() is None or now.utcoffset() is None:
        raise ValueError("导出时间与当前时间须带时区")
    if not 0 <= (now - as_of).total_seconds() <= max_age_h * 3600:
        raise StaleExport(as_of.isoformat())      # 导出过旧，不向调用方提供
    index = {}
    for r in csv.DictReader(rows, delimiter=";"):
        if r["ASSET_NO"] in index: raise ValueError("导出文件含重复资产编号")
        index[r["ASSET_NO"]] = {"asset_id": r["ASSET_NO"], "site": r["SITE"],
                                "status": STATUS.get(r["STATUS"], "unknown")}
    return as_of, index
 
def get_asset(as_of, index, asset_id):
    a = index.get(asset_id)
    if a is None:
        return {"ok": False, "error": {"type": "not_found", "message": "资产不存在"}}
    return {"ok": True, "data": {**a, "as_of": as_of.isoformat()}}
