"""语句校验：解析为语法树，只放行白名单内的结构；通过后执行由语法树重新生成的语句。"""
import sqlglot
from sqlglot import exp
from . import registry as R

ALLOWED_FUNCS = {"count", "sum", "avg", "min", "max", "coalesce", "lower", "upper", "length", "date_trunc", "extract", "round", "cast"}
FORBIDDEN_NODES = (exp.Insert, exp.Update, exp.Delete, exp.Merge, exp.Create, exp.Drop, exp.Alter, exp.Command,
                   exp.Set, exp.Transaction, exp.Commit, exp.Rollback, exp.Copy, exp.Grant, exp.TruncateTable,
                   exp.Use, exp.Into, exp.Lock, exp.Pragma)

class Reject(Exception):
    def __init__(self, rule, msg): super().__init__(msg); self.rule, self.msg = rule, msg

def validate(sql, max_rows=R.MAX_ROWS, params=None):
    """返回(规范化后的语句)；不合格抛Reject(rule, msg)。"""
    try:
        trees = sqlglot.parse(sql, read="postgres")
    except Exception as e:
        raise Reject("parse", f"无法解析：{str(e)[:60]}")
    trees = [t for t in trees if t is not None]
    if len(trees) != 1: raise Reject("single_statement", f"只允许单条语句，得到{len(trees)}条")
    t = trees[0]
    if not isinstance(t, exp.Select): raise Reject("read_only", f"根节点不是查询：{type(t).__name__}")
    for node in t.walk():
        n = node[0] if isinstance(node, tuple) else node
        if isinstance(n, FORBIDDEN_NODES): raise Reject("read_only", f"含禁止的结构：{type(n).__name__}")
    if t.args.get("locks"): raise Reject("lock_clause", "含加锁子句")
    ctes = {c.alias_or_name for c in t.find_all(exp.CTE)}
    for tb in t.find_all(exp.Table):
        name, db = tb.name, tb.args.get("db")
        if name in ctes and not db: continue
        if db and db.name.lower() not in ("assistant",): raise Reject("whitelist_object", f"模式不在白名单：{db.name}")
        if name not in R.VIEWS: raise Reject("whitelist_object", f"对象不在白名单：{name}")
    allowed_cols = {c for v in R.VIEWS.values() for c in v}
    aliases = {a.alias for a in t.find_all(exp.Alias)}
    for c in t.find_all(exp.Column):
        if isinstance(c.this, exp.Star): raise Reject("whitelist_column", "不允许通配符展开列")
        if c.name not in allowed_cols and c.name not in aliases: raise Reject("whitelist_column", f"列不在白名单：{c.name}")
    for s in t.find_all(exp.Star):
        if not isinstance(s.parent, exp.Count): raise Reject("whitelist_column", "不允许通配符展开列")
    STRUCT = {"and", "or", "not", "case", "if", "coalesce", "count", "sum", "avg", "min", "max", "cast", "between", "paren"}
    for f in t.find_all(exp.Func):
        name = (f.name if isinstance(f, exp.Anonymous) else f.key).lower()
        allowed = ALLOWED_FUNCS if isinstance(f, exp.Anonymous) else (STRUCT | ALLOWED_FUNCS)
        if name not in allowed: raise Reject("whitelist_function", f"函数不在白名单：{name}")
    aggregate_only = bool(list(t.find_all(exp.AggFunc))) and not t.args.get("group")
    lim = t.args.get("limit")
    if lim is None:
        if not aggregate_only: raise Reject("row_limit", "既无行数上限也无聚合")
    else:
        try:
            e = lim.expression
            n = int(params[e.name]) if isinstance(e, (exp.Placeholder, exp.Parameter)) and params and e.name in params else int(e.name)
        except Exception: raise Reject("row_limit", "行数上限不是常量")
        if n > max_rows + 1: raise Reject("row_limit", f"行数上限{n}超过规定")
    return t.sql(dialect="postgres")
