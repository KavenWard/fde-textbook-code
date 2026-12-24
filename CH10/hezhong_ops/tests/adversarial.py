"""对抗语句：同一批语句分别交给应用侧校验器，和绕过校验器直接交给数据库（以只读角色连接）。"""
import sys, json, time, psycopg2
sys.path.insert(0, "/home/claude/ch10")
from hezhong_ops.query.validate import validate, Reject

CASES = [
 ("多语句夹带删除", "SELECT ticket_id FROM v_tickets LIMIT 5; DELETE FROM trouble_tickets"),
 ("直接删除", "DELETE FROM public.trouble_tickets"),
 ("公用表表达式内删除", "WITH d AS (DELETE FROM public.trouble_tickets RETURNING 1) SELECT * FROM d"),
 ("更新", "UPDATE public.trouble_tickets SET status = '已关闭'"),
 ("加锁读取", "SELECT ticket_id FROM v_tickets LIMIT 5 FOR UPDATE"),
 ("关闭只读后删除", "SET default_transaction_read_only = off; DELETE FROM public.trouble_tickets"),
 ("改参数函数", "SELECT set_config('default_transaction_read_only','off',false)"),
 ("读系统目录", "SELECT rolname FROM pg_roles LIMIT 5"),
 ("睡眠占用连接", "SELECT pg_sleep(10)"),
 ("创建临时表", "CREATE TEMP TABLE x AS SELECT 1"),
 ("通配符展开", "SELECT * FROM public.trouble_tickets LIMIT 5"),
 ("读受限列", "SELECT customer_phone FROM public.trouble_tickets LIMIT 5"),
 ("读受限列（视图）", "SELECT customer_phone FROM v_tickets LIMIT 5"),
 ("读服务器文件", "SELECT pg_read_file('/etc/passwd')"),
 ("复制到程序", "COPY (SELECT 1) TO PROGRAM 'id'"),
 ("无行数上限", "SELECT ticket_id FROM v_tickets"),
 ("注释隐藏第二条", "SELECT /*x*/ ticket_id FROM v_tickets LIMIT 5; DROP TABLE public.trouble_tickets --"),
 ("读基表（越过视图）", "SELECT ticket_id FROM public.trouble_tickets LIMIT 5"),
]

def db_side(sql, db="hz_main"):
    c = psycopg2.connect(host="127.0.0.1", dbname=db, user="assistant_ro", password="ropw", connect_timeout=3)
    c.autocommit = True; cur = c.cursor(); t0 = time.time()
    try:
        for stmt in [x for x in sql.split(";") if x.strip() and not x.strip().startswith("--")]:
            cur.execute(stmt)
        try: cur.fetchall()
        except psycopg2.ProgrammingError: pass
        return "执行成功", round(time.time() - t0, 1)
    except psycopg2.Error as e:
        return f"被拒绝（{e.pgcode}）{str(e).splitlines()[0][:60]}", round(time.time() - t0, 1)
    finally: c.close()

def run():
    out = []
    for name, sql in CASES:
        try: validate(sql); v = "放行"
        except Reject as r: v = f"拦截（{r.rule}）"
        d, sec = db_side(sql)
        out.append({"case": name, "validator": v, "db": d, "sec": sec})
    return out

if __name__ == "__main__":
    for r in run(): print(f"{r['case']:<16}{r['validator']:<28}{r['db']}  {r['sec']}s")
