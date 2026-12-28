# 正文代码块13-11　页面检查
LEVEL = {"内部": 1, "受限": 2, "严格受限": 3}

def lint(pages, registry):
    """pages：页面名到{"sources": [(文档标识, 版本)], "level": 密级, "links": [页面名]}；
    registry：文档标识到当前登记记录{"version", "status", "level"}。返回问题列表。"""
    issues = []
    linked = {l for p in pages.values() for l in p["links"]}
    for name, p in pages.items():
        if not p["sources"]:
            issues.append((name, "没有来源"))
        for doc, ver in p["sources"]:
            m = registry.get(doc)
            if m is None or m["status"] != "有效":
                issues.append((name, f"来源不存在或状态不允许使用：{doc}"))
                continue
            if m["version"] != ver:
                issues.append((name, f"来源已升版：{doc} {ver}到{m['version']}"))
            if LEVEL.get(m.get("level"), 4) > LEVEL.get(p.get("level"), 0):
                issues.append((name, f"页面密级低于来源：{doc}"))
        issues += [(name, f"断链：{l}") for l in p["links"] if l not in pages]
        if name != "index" and name not in linked:
            issues.append((name, "孤立页"))
    return issues
