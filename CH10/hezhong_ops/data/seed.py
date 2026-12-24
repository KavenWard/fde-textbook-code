"""合成数据：主快照与陷阱快照（示意）。两个库结构相同，陷阱库在主库基础上追加少量行。"""
import random, datetime as dt, psycopg2

ADMIN = dict(host="127.0.0.1", user="hz_admin", password="adminpw")
DDL = """
CREATE TABLE sites(site_ref text PRIMARY KEY, site_name text, region_code text);
CREATE TABLE element_types(ne_type text PRIMARY KEY, type_name text);
CREATE TABLE network_elements(ne_id text PRIMARY KEY, ne_type text, site_ref text);
CREATE TABLE engineers(engineer_id text PRIMARY KEY, name text, phone text, perf_score numeric);
CREATE TABLE trouble_tickets(ticket_id text, site_ref text, ne_id text, opened_at timestamp,
    closed_at timestamp, status text, severity int, engineer_id text, customer_phone text);
CREATE TABLE ticket_parts(ticket_id text, part_id text, part_status text);
CREATE TABLE parts(part_id text PRIMARY KEY, part_name text);
CREATE TABLE stock_levels(part_id text PRIMARY KEY, qty_onhand int);
CREATE TABLE reservations(part_id text, ticket_id text, qty int);
CREATE TABLE data_loads(source text, exported_at timestamp, loaded_at timestamp, row_count int);
"""
VIEWS = """
CREATE SCHEMA assistant;
CREATE VIEW assistant.v_tickets AS SELECT ticket_id, site_ref, ne_id, opened_at, closed_at, status, severity, engineer_id FROM public.trouble_tickets;
CREATE VIEW assistant.v_ticket_parts AS SELECT ticket_id, part_id, part_status FROM public.ticket_parts;
CREATE VIEW assistant.v_network_elements AS SELECT ne_id, ne_type, site_ref FROM public.network_elements;
CREATE VIEW assistant.v_sites AS SELECT site_ref, site_name, region_code FROM public.sites;
CREATE VIEW assistant.v_stock AS SELECT part_id, qty_onhand FROM public.stock_levels;
CREATE VIEW assistant.v_data_loads AS SELECT source, exported_at, loaded_at, row_count FROM public.data_loads;
GRANT USAGE ON SCHEMA assistant TO assistant_ro;
GRANT SELECT (ticket_id, site_ref, ne_id, opened_at, closed_at, status, severity, engineer_id) ON assistant.v_tickets TO assistant_ro;
GRANT SELECT (ticket_id, part_id, part_status) ON assistant.v_ticket_parts TO assistant_ro;
GRANT SELECT (ne_id, ne_type, site_ref) ON assistant.v_network_elements TO assistant_ro;
GRANT SELECT (site_ref, site_name, region_code) ON assistant.v_sites TO assistant_ro;
GRANT SELECT (part_id, qty_onhand) ON assistant.v_stock TO assistant_ro;
GRANT SELECT (source, exported_at, loaded_at, row_count) ON assistant.v_data_loads TO assistant_ro;
"""
def role_setup(db):
    return f"""
REVOKE ALL ON SCHEMA public FROM PUBLIC;
REVOKE TEMP ON DATABASE {db} FROM PUBLIC;
REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA public FROM PUBLIC;
GRANT CONNECT ON DATABASE {db} TO assistant_ro;
"""
ROLE_GUCS = """
ALTER ROLE assistant_ro SET search_path = assistant;
ALTER ROLE assistant_ro SET default_transaction_read_only = on;
ALTER ROLE assistant_ro SET statement_timeout = '5s';
ALTER ROLE assistant_ro SET lock_timeout = '1s';
ALTER ROLE assistant_ro SET idle_in_transaction_session_timeout = '10s';
ALTER ROLE assistant_ro CONNECTION LIMIT 20;
"""
TYPES = {"BBU": "基带处理单元", "RRU": "射频拉远单元", "ANT": "天线", "PWR": "电源模块"}
PARTS = ["P-30218", "P-30219", "P-30305", "P-30410", "P-41076", "P-41077", "P-41102", "P-52001"]

def build(db, trap):
    rnd = random.Random(20261112)
    root = psycopg2.connect(dbname="postgres", **ADMIN); root.autocommit = True
    cur = root.cursor()
    cur.execute(f"DROP DATABASE IF EXISTS {db}"); cur.execute(f"CREATE DATABASE {db}")
    root.close()
    c = psycopg2.connect(dbname=db, **ADMIN); c.autocommit = True; cur = c.cursor()
    cur.execute(DDL); cur.execute(VIEWS); cur.execute(role_setup(db)); cur.execute(ROLE_GUCS)
    sites = []
    for r in "EWNS":
        nums = list(range(171, 181)) if r == "E" else list(range(101, 111))
        for k in nums:
            sites.append((f"HZ-S-{r}-{k:04d}", f"{r}区{k}站", r))
    cur.executemany("INSERT INTO sites VALUES (%s,%s,%s)", sites)
    cur.executemany("INSERT INTO element_types VALUES (%s,%s)", list(TYPES.items()))
    nes, seq = [], 404
    for sref, _, _ in sites:
        for t in TYPES:
            nes.append((f"NE-{t}-{seq:06d}", t, sref)); seq += 1
    nes_by_site = {}
    for ne in nes: nes_by_site.setdefault(ne[2], []).append(ne)
    # 说明：NE-BBU-000412 恰在东区173站（见下方断言）
    cur.executemany("INSERT INTO network_elements VALUES (%s,%s,%s)", nes)
    engs = [(f"E{k:03d}", f"工程师{k}", f"1380000{k:04d}", round(rnd.uniform(60, 95), 1)) for k in range(1, 13)]
    cur.executemany("INSERT INTO engineers VALUES (%s,%s,%s,%s)", engs)
    cur.executemany("INSERT INTO parts VALUES (%s,%s)", [(p, f"备件{p}") for p in PARTS])
    cur.executemany("INSERT INTO stock_levels VALUES (%s,%s)", [(p, q) for p, q in zip(PARTS, [5, 0, 12, 3, 2, 7, 1, 20])])
    cur.executemany("INSERT INTO reservations VALUES (%s,%s,%s)", [("P-41076", "TT-2026000600", 1), ("P-30218", "TT-2026000517", 1)])
    start = dt.datetime(2026, 9, 1); span = (dt.datetime(2026, 11, 11, 23, 0, 0) - start).total_seconds()
    tickets, parts_rows = [], []
    for i in range(1200):
        tid = f"TT-2026{300 + i:06d}"
        ne = rnd.choice(nes); sref = ne[2]
        shown = sref
        if rnd.random() < 0.30:                       # 约三成站点引用不是标准写法
            r, k = sref[5], int(sref[-4:])
            shown = rnd.choice([f"{r}{k}", f"{ {'E':'东','W':'西','N':'北','S':'南'}[r]}区{k}站"])
        op = start + dt.timedelta(seconds=int(rnd.random() * span))
        if op.hour == 0 and op.minute == 0 and op.second == 0: op += dt.timedelta(seconds=7)
        sev = rnd.choice([1, 2, 2, 3, 3, 3])
        old = op < dt.datetime(2026, 10, 10)
        if rnd.random() < (0.97 if old else 0.55):
            cl = op + dt.timedelta(minutes=rnd.randint(30, 60 * 60)); cl = min(cl, dt.datetime(2026, 11, 12, 6, 0, 0))
            st = rnd.choice(["已关闭", "已关闭", "已解决"] + (["已完成"] if old else []))
        else:
            cl = None; st = rnd.choice(["新建", "处理中", "处理中", "处理中"])
        eng = rnd.choice(engs)[0]
        tickets.append((tid, shown, ne[0], op, cl, st, sev, eng, "13900000000" if rnd.random() < 0.05 else None))
        if rnd.random() < 0.30:
            ps = "未到库" if st == "处理中" and rnd.random() < 0.8 else rnd.choice(["已到库待领出", "已领出", "未到库"])
            parts_rows.append((tid, rnd.choice(PARTS), ps))
    tickets_orph = [("TT-2026009901", "HZ-S-E-0173", "NE-BBU-999001", dt.datetime(2026, 10, 20, 9, 15, 3), None, "处理中", 2, "E001", None),
                    ("TT-2026009902", "HZ-S-E-0173", "NE-RRU-999002", dt.datetime(2026, 10, 21, 14, 2, 41), None, "新建", 3, "E002", None),
                    ("TT-2026009903", "HZ-S-W-0103", "NE-ANT-999003", dt.datetime(2026, 10, 22, 8, 40, 12), None, "新建", 3, "E003", None)]
    tickets += tickets_orph
    if trap:
        k = 9100
        def tt(sref, ne, op, cl, st, sev=2, eng="E004"):
            nonlocal k; k += 1; return [f"TT-2026{k:06d}", sref, ne, op, cl, st, sev, eng, None]
        e0173 = [n for n in nes if n[2] == "HZ-S-E-0173"][0][0]
        w0103 = [n for n in nes if n[2] == "HZ-S-W-0103"][0][0]
        n0105 = [n for n in nes if n[2] == "HZ-S-N-0105"][0][0]
        s0107 = [n for n in nes if n[2] == "HZ-S-S-0107"][0][0]
        extra = []
        for sref, ne in (("HZ-S-E-0173", e0173), ("HZ-S-W-0103", w0103), ("HZ-S-N-0105", n0105)):  # 一对多：每张工单2至3行未到库
            for d in (dt.datetime(2026, 10, 14, 10, 0, 5), dt.datetime(2026, 11, 10, 11, 30, 0)):
                r = tt(sref, ne, d, None, "处理中"); extra.append(r)
                for j in range(2 + (len(extra) % 2)): parts_rows.append((r[0], PARTS[j], "未到库"))
        for sref, ne in (("HZ-S-E-0173", e0173), ("HZ-S-W-0103", w0103), ("HZ-S-N-0105", n0105), ("HZ-S-S-0107", s0107)):
            for ts in ("2026-10-31 23:59:59", "2026-11-01 00:00:00", "2026-11-09 00:00:00", "2026-11-16 00:00:00", "2026-11-12 00:00:00"):
                extra.append(tt(sref, ne, dt.datetime.fromisoformat(ts), dt.datetime.fromisoformat(ts) + dt.timedelta(hours=2), "已关闭"))
            ties = [tt(sref, ne, dt.datetime(2026, 11, 5, 9, 0, 0), None, "处理中") for j in range(3)]   # 并列的开单时刻
            extra += ties[::-1]                      # 物理插入次序与编号次序相反，使缺少主键次序的写法露出差异
            for j in range(2):                       # 重开：同一编号两行
                a = tt(sref, ne, dt.datetime(2026, 11, 3, 8, 0, 10), dt.datetime(2026, 11, 3, 12, 0, 0), "已解决")
                b = list(a); b[3] = dt.datetime(2026, 11, 3, 8, 0, 10); b[4] = None; b[5] = "处理中"
                extra += [a, b]
            extra.append(tt(sref, ne, dt.datetime(2026, 11, 2, 15, 0, 0), dt.datetime(2026, 11, 2, 16, 0, 0), "已完成"))
        tickets += extra
    cur.executemany("INSERT INTO trouble_tickets VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)", tickets)
    cur.executemany("INSERT INTO ticket_parts VALUES (%s,%s,%s)", parts_rows)
    cur.execute("INSERT INTO data_loads VALUES ('tickets','2026-11-12 06:00:00','2026-11-12 06:10:00',%s)", (len(tickets),))
    cur.execute("INSERT INTO data_loads VALUES ('stock','2026-11-12 02:00:00','2026-11-12 02:20:00',%s)", (len(PARTS),))
    cur.execute("ANALYZE")
    cur.execute("SELECT ne_id FROM network_elements WHERE site_ref='HZ-S-E-0173' ORDER BY 1")
    c.close()
    return len(tickets)

if __name__ == "__main__":
    print("hz_main", build("hz_main", False)); print("hz_trap", build("hz_trap", True))
