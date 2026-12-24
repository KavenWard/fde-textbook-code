from evidence_capture import digest

def check_evidence(ev, store, reader_labels):
    """单条证据的程序校验，返回失败码列表，空表示通过。"""
    src = store.get(ev["source_id"])
    if src is None:
        return ["missing"]                    # 来源不存在
    bad = []
    if src["version"] != ev["version"]:
        bad.append("version")                 # 来源已更新
    if ev["label"] not in reader_labels:
        bad.append("invisible")               # 读者无权查看
    span = src["text"][ev["start"]:ev["end"]]
    if not span or digest(span) != ev["sha256"]:
        bad.append("content")                 # 定位处的内容已变
    return bad
