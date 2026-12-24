"""结果集比对函数，六条规则：
1 列名按集合比较，列序不论；2 行序不论，除非样本规定了次序；3 重复行按多重集比较；
4 浮点数保留两位小数后比较；5 空值与0、空串不等同；6 多余的列判为不一致。"""
from collections import Counter
import decimal

def norm(v):
    if isinstance(v, (float, decimal.Decimal)): return round(float(v), 2)
    return v

def compare(cols_a, rows_a, cols_b, rows_b, ordered=False):
    """a为系统结果，b为参考结果。返回(是否一致, 原因)。"""
    if set(cols_a) != set(cols_b):
        extra = set(cols_a) - set(cols_b)
        return False, ("多余的列：" + ",".join(sorted(extra))) if extra else "缺少列"
    order = [cols_a.index(c) for c in cols_b]
    ra = [tuple(norm(r[i]) for i in order) for r in rows_a]
    rb = [tuple(norm(x) for x in r) for r in rows_b]
    if ordered:
        return (ra == rb, "" if ra == rb else "行序或内容不同")
    if Counter(ra) != Counter(rb):
        return False, "行集不同" if set(ra) != set(rb) else "重复行数不同"
    return True, ""
