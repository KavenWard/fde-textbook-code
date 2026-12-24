"""受控执行：只读角色、可重复读只读事务、成本闸门、取回上限加一行、连接层超时、先写审计。"""
import json, threading, time, hashlib, psycopg2
from . import registry as R

class ExecError(Exception):
    def __init__(self, kind, msg): super().__init__(msg); self.kind, self.msg = kind, msg

class Session:
    """一次答复内的所有查询共用一个REPEATABLE READ的只读事务。"""
    def __init__(self, db, port=5432, user="assistant_ro", password="ropw", deadline_s=8.0, gate=True,
                 audit=None, role_timeout=True):
        self.db, self.gate, self.audit, self.calls = db, gate, audit, []
        self.deadline = time.monotonic() + deadline_s
        try:
            opts = f"-c statement_timeout={R.STMT_TIMEOUT_MS}" if role_timeout else ""
            self.conn = psycopg2.connect(host="127.0.0.1", port=port, dbname=db, user=user, password=password,
                                         connect_timeout=3, options=opts)
        except psycopg2.OperationalError as e:
            raise ExecError("db_unavailable", f"数据库不可用：{str(e).strip()[:60]}")
        self.conn.set_session(isolation_level="REPEATABLE READ", readonly=True, autocommit=False)
        self.cur = self.conn.cursor()

    def estimate(self, sql, params):
        self.cur.execute("EXPLAIN (FORMAT JSON) " + sql, params)
        plan = self.cur.fetchone()[0][0]["Plan"]
        return plan["Plan Rows"], plan["Total Cost"]

    def run(self, sql, params=None, tag="main", gate=None):
        params = params or {}
        if time.monotonic() > self.deadline: raise ExecError("deadline", "超过整次答复的期限")
        use_gate = self.gate if gate is None else gate
        est = None
        if use_gate:
            try: rows, cost = self.estimate(sql, params)
            except psycopg2.Error as e: self._fail(e)
            est = {"plan_rows": rows, "total_cost": cost}
            if rows > R.MAX_PLAN_ROWS or cost > R.MAX_TOTAL_COST:
                raise ExecError("cost_gate", f"估计行数{rows}或总成本{cost:.0f}超过阈值")
        remaining = max(0.05, self.deadline - time.monotonic())
        timer = threading.Timer(min(remaining, R.STMT_TIMEOUT_MS / 1000), self.conn.cancel)   # 连接层兜底取消
        timer.start(); t0 = time.monotonic()
        try:
            self.cur.execute(sql, params)
            out = self.cur.fetchall(); cols = [d[0] for d in self.cur.description]
        except psycopg2.Error as e:
            self._fail(e)
        finally:
            timer.cancel()
        ms = (time.monotonic() - t0) * 1000
        self.calls.append({"tag": tag, "est": est, "rows": len(out), "ms": round(ms, 1),
                           "hash": hashlib.sha1(sql.encode()).hexdigest()[:8]})
        return cols, out

    def _fail(self, e):
        code = getattr(e, "pgcode", None)
        self.conn.rollback()
        if code == "57014": raise ExecError("timeout", "语句超时被取消")
        if code in ("42703", "42P01"): raise ExecError("schema_drift", f"结构与登记不一致：{str(e).splitlines()[0]}")
        if code == "42501": raise ExecError("permission", f"数据库拒绝：{str(e).splitlines()[0]}")
        raise ExecError("db_error", str(e).splitlines()[0])

    def close(self):
        try: self.conn.rollback(); self.conn.close()
        except Exception: pass

def schema_fingerprint(db):
    """登记的视图与列，与数据库实际的视图列是否一致；不一致则助手不启动。"""
    c = psycopg2.connect(host="127.0.0.1", dbname=db, user="hz_admin", password="adminpw")
    cur = c.cursor()
    cur.execute("SELECT table_name, column_name FROM information_schema.columns WHERE table_schema='assistant' ORDER BY 1,2")
    actual = {}
    for t, col in cur.fetchall(): actual.setdefault(t, set()).add(col)
    c.close()
    diffs = []
    for v, cols in R.VIEWS.items():
        have = actual.get(v)
        if have is None: diffs.append(f"缺少视图{v}"); continue
        for col in cols:
            if col not in have: diffs.append(f"{v}缺少列{col}")
    return diffs

def write_audit(path, record):
    """先写后执行：写不进去就不执行。"""
    try:
        with open(path, "a", encoding="utf8") as f: f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
    except OSError as e:
        raise ExecError("audit_failed", f"审计记录无法写入：{e}")
