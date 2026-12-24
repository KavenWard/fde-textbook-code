"""采纳计划的完整性检查与试用样本量估算。计划为YAML文件（见adoption_plan.yaml）。
错误：缺必备项或与前面章节的规则冲突；警告：试用数据量不足以支持的结论。"""
from .autonomy import MAX_LEVEL
from .reliance import wilson

REQUIRED = ("pilot", "success", "autonomy", "support", "comms", "rollback", "review", "data_use")
NEEDED_METRICS = ("user_adoption", "over_reliance_upper", "correction_rate")   # 成功判据至少含这三项
DECISIONS = {"expand", "keep", "downgrade"}


def interval_halfwidth(k, n):
    lo, hi = wilson(k, n)
    return (hi - lo) / 2


def expected_over_reliance_interval(n_annotated, wrong_rate, over_rate):
    """标注样本中预计的错误建议数及过度依赖率的区间。返回(错误数, 下限, 上限)。"""
    wrong = round(n_annotated * wrong_rate)
    lo, hi = wilson(round(wrong * over_rate), wrong)
    return wrong, lo, hi


def check_plan(plan):
    errors, warnings = [], []
    for k in REQUIRED:
        if not plan.get(k):
            errors.append(f"缺少必备项：{k}")
    if errors:
        return errors, warnings
    p = plan["pilot"]
    for k in ("unit", "period_weeks", "users", "expected_tasks", "annotated_sample", "capability", "wrong_rate", "over_rate"):
        if k not in p:
            errors.append(f"试用范围缺少{k}")
    got = {c.get("metric") for c in plan["success"]}
    for m in NEEDED_METRICS:
        if m not in got:
            errors.append(f"成功判据缺少{m}")
    for c in plan["success"]:
        if not c.get("judge") or c.get("value") is None:
            errors.append(f"成功判据{c.get('metric')}缺少阈值或判断人")
    a = plan["autonomy"]
    if a.get("level") != "L1":
        errors.append("首次上线须从L1开始")
    if a.get("action_class") not in MAX_LEVEL:
        errors.append("动作类别须为read、reversible或irreversible")
    elif int(a.get("target_level", "L1")[1:]) > MAX_LEVEL[a["action_class"]]:
        errors.append(f"目标级别超过{a['action_class']}类动作的上限L{MAX_LEVEL[a['action_class']]}")
    if not a.get("rules_file"):
        errors.append("自主程度缺少升降规则文件")
    for ch in plan["support"].get("channels", []):
        if not ch.get("owner") or not ch.get("response_hours"):
            errors.append(f"支持渠道{ch.get('name')}缺少责任人或响应时限")
    r = plan["rollback"]
    for k in ("trigger", "action", "owner"):
        if not r.get(k):
            errors.append(f"回退方式缺少{k}")
    if not DECISIONS <= set(plan["review"].get("decisions", [])):
        errors.append("复盘须包含放大、保持、降级三种决定")
    if plan["data_use"].get("individual_assessment") is not False:
        errors.append("使用数据不得用于个人考核")
    if "pilot" in plan and not errors:
        wrong, lo, hi = expected_over_reliance_interval(p["annotated_sample"], p["wrong_rate"], p["over_rate"])
        if wrong < 30:
            warnings.append(f"标注样本中预计只有{wrong}条错误建议，过度依赖率的区间约{lo:.0%}至{hi:.0%}，"
                            "试用只用于发现问题，不用于判断依赖是否恰当")
    return errors, warnings
