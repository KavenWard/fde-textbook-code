"""实验流程的最小支撑：表结构、表16-26的转移、台账模拟器。全部为合成数据。"""
import sqlite3

from approval import digest

TRANSITIONS = {  # 表16-26
    ("已创建", "提案"): "等待批准",
    ("已创建", "转人工"): "失败待处理",
    ("等待批准", "批准"): "已批准",
    ("等待批准", "拒绝"): "已拒绝",
    ("等待批准", "过期"): "已过期",
    ("等待批准", "取消"): "已取消",
    ("已批准", "取消"): "已取消",
    ("已批准", "开始"): "执行中",
    ("执行中", "复核失败"): "待重新提案",
    ("执行中", "成功"): "已完成",
    ("执行中", "失败已补偿"): "已补偿",
    ("执行中", "补偿失败"): "补偿失败",
}
EVENT = {"completed": "成功", "已补偿": "失败已补偿", "补偿失败": "补偿失败"}
SCHEMA = """
CREATE TABLE flow (id TEXT PRIMARY KEY, state TEXT, version INT,
                   approval TEXT, part TEXT, ticket TEXT);
CREATE TABLE log (id TEXT, state TEXT, event TEXT, note TEXT);
CREATE TABLE approval (id TEXT PRIMARY KEY, flow_id TEXT, status TEXT, proposer TEXT,
                       approver TEXT, digest TEXT, expires_at INT, decided_at INT);
CREATE TABLE stock (part TEXT PRIMARY KEY, available INT, version INT);
CREATE TABLE reservations (key TEXT PRIMARY KEY, ticket TEXT, part TEXT, status TEXT);
CREATE TABLE dispatches (key TEXT PRIMARY KEY, ticket TEXT, status TEXT);
"""


def make_db():
    db = sqlite3.connect(":memory:")
    db.executescript(SCHEMA)
    db.execute("INSERT INTO stock VALUES ('P-30218', 1, 7)")  # 假定原冲突预留已解除
    db.commit()
    return db


def state_of(db, fid):
    return db.execute("SELECT state FROM flow WHERE id=?", (fid,)).fetchone()[0]


def step(db, fid, event):
    """按转移表做一次条件更新，成功与否都记录。"""
    state, ver = db.execute("SELECT state, version FROM flow WHERE id=?", (fid,)).fetchone()
    new, ok = TRANSITIONS.get((state, event)), False
    if new is not None:
        cur = db.execute("UPDATE flow SET state=?, version=version+1 "
                         "WHERE id=? AND version=?", (new, fid, ver))
        ok = cur.rowcount == 1
    db.execute("INSERT INTO log VALUES (?,?,?,?)", (fid, state, event, new if ok else "拒绝"))
    db.commit()
    return ok


def action_digest(db, part, ticket, caller):
    version = db.execute("SELECT version FROM stock WHERE part=?", (part,)).fetchone()[0]
    return digest("reserve_and_dispatch", {"part": part, "ticket": ticket}, version, caller)


def current_digest(db, part, ticket):
    """提案人取自受信的审批记录。"""
    caller = db.execute(
        "SELECT a.proposer FROM flow f JOIN approval a ON a.id=f.approval "
        "WHERE f.part=? AND f.ticket=?", (part, ticket)).fetchone()[0]
    return action_digest(db, part, ticket, caller)


def propose(db, fid, ticket, part, proposer, now, ttl=600):
    """建立流程与待批记录，返回审批人应看到的动作摘要。"""
    aid = fid + ":approval"
    d = action_digest(db, part, ticket, proposer)
    db.execute("INSERT INTO flow VALUES (?,?,?,?,?,?)", (fid, "已创建", 0, aid, part, ticket))
    db.execute("INSERT INTO approval VALUES (?,?,'pending',?,NULL,?,?,NULL)",
               (aid, fid, proposer, d, now + ttl))
    step(db, fid, "提案")
    return d


def make_tools(db):
    """写入模拟器：按幂等键去重，只供执行器调用。"""
    def done(table, key):
        return db.execute(f"SELECT 1 FROM {table} WHERE key=?", (key,)).fetchone()

    def reserve(key, part, ticket):
        if done("reservations", key):
            return
        cur = db.execute("UPDATE stock SET available=available-1, version=version+1 "
                         "WHERE part=? AND available>0", (part,))
        if cur.rowcount != 1:
            raise RuntimeError("库存不足")
        db.execute("INSERT INTO reservations VALUES (?,?,?,'active')", (key, ticket, part))
        db.commit()

    def release(key):
        row = db.execute("SELECT part FROM reservations WHERE key=? AND status='active'",
                         (key,)).fetchone()
        if row:
            db.execute("UPDATE reservations SET status='released' WHERE key=?", (key,))
            db.execute("UPDATE stock SET available=available+1, version=version+1 "
                       "WHERE part=?", row)
            db.commit()

    def dispatch(key, ticket):
        db.execute("INSERT OR IGNORE INTO dispatches VALUES (?,?,'open')", (key, ticket))
        db.commit()

    def undispatch(key):
        db.execute("UPDATE dispatches SET status='cancelled' WHERE key=?", (key,))
        db.commit()

    return {"reserve": reserve, "release": release,
            "dispatch": dispatch, "undispatch": undispatch}
