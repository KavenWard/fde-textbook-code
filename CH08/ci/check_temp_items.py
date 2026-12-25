# ci/check_temp_items.py：核对临时项登记表与代码中的标记
import datetime as dt, pathlib, re, sys
import yaml

MAX_ITEMS = 8                                    # 示意：同时存在的临时项上限
today = dt.date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else dt.date.today()
items = {i["name"]: i for i in yaml.safe_load(open("docs/temp_items.yaml", encoding="utf-8"))}
marked = set()
for p in pathlib.Path("hezhong_ops").rglob("*.py"):
    marked |= set(re.findall(r"# TEMP:(\w+)", p.read_text(encoding="utf-8")))

errors = [f"代码中有标记但未登记：{n}" for n in sorted(marked - items.keys())]
errors += [f"登记项在代码中无标记：{n}" for n in sorted(items.keys() - marked)]
for name, it in items.items():
    left = (dt.date.fromisoformat(str(it["due"])) - today).days
    if left < 0:
        errors.append(f"已到期：{name}（{it['due']}），须退出或书面续期")
    elif left <= 14:
        print(f"警告：{name}将在{left}天后到期")
    if it.get("renewals", 0) > 1:
        errors.append(f"续期超过一次：{name}，须提交复审")
if len(items) > MAX_ITEMS:
    errors.append(f"临时项共{len(items)}项，超过上限{MAX_ITEMS}")
print("\n".join(errors) or "通过")
sys.exit(1 if errors else 0)
