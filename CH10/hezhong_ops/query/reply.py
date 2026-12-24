"""答复组装：七部分结构、摘要数字核对、新鲜度档位。"""
import re, datetime as dt
from . import registry as R

NUM = re.compile(r"\d+(?:\.\d+)?")

def freshness(loads, asof, need):
    """loads: {source: (exported_at, loaded_at, row_count)}；返回(档位, 小时数, 说明)。档位 ok/warn/error/unknown"""
    rec = loads.get(need)
    if rec is None or rec[0] is None:
        return "unknown", None, f"无法得知{need}数据的导出时点"
    hours = (asof - rec[0]).total_seconds() / 3600
    if hours < 0: return "unknown", hours, "导出时点晚于查询时刻，时点不可信"
    if hours > R.ERROR_AFTER_H: return "error", hours, f"数据导出距今已{hours:.0f}小时，超过{R.ERROR_AFTER_H}小时"
    if hours > R.WARN_AFTER_H: return "warn", hours, f"数据导出距今已{hours:.0f}小时，超过{R.WARN_AFTER_H}小时，至少漏过一次导出"
    return "ok", hours, ""

def fmt_val(v):
    if isinstance(v, dt.datetime): return v.strftime("%Y-%m-%d %H:%M:%S")
    return "" if v is None else str(v)

def default_summary(kind, cols, rows, total, truncated, limit):
    if kind == "list":
        n = total if total is not None else len(rows)
        return f"共{n}张工单满足条件" + (f"，已显示前{limit}张" if truncated else "")
    if not cols[:-1]:
        return f"工单数为{rows[0][-1] if rows else 0}"
    return f"按{len(cols) - 1}个维度分组，共{len(rows)}组" + (f"，已显示前{limit}组" if truncated else "")

def number_check(summary, allowed_text):
    allowed = set(NUM.findall(allowed_text))
    bad = [n for n in NUM.findall(summary) if n not in allowed]
    return bad

def render(parts):
    lines = [parts["summary"] or "（摘要未通过数字核对，仅返回结果表）"]
    lines.append("口径：" + parts["calibers"])
    lines.append("范围：" + parts["scope"])
    lines.append("数据时点：" + parts["freshness"])
    if parts.get("table"): lines.append("结果：\n" + parts["table"])
    lines.append("核对：" + parts["checks"])
    if parts.get("notes"): lines.append("说明：" + "；".join(parts["notes"]))
    return "\n".join(lines)

def table_text(cols, rows, limit):
    out = [" | ".join(cols)]
    for r in rows[:limit]: out.append(" | ".join(fmt_val(x) for x in r))
    return "\n".join(out)
