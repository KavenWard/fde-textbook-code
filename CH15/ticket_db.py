"""合成工单数据（SQLite内存库）。全部为虚构数据。"""
import sqlite3

AS_OF = "2026-11-24T08:00:00Z"


def make_db():
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.execute("CREATE TABLE tickets (id TEXT PRIMARY KEY, site TEXT, status TEXT)")
    db.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, ticket TEXT, text TEXT)")
    rows = [(f"TT-{i:010d}", "HZ-S-E-0001" if i <= 5 else "HZ-S-W-0002",
             "closed" if i == 5 else "open") for i in range(1, 9)]
    db.executemany("INSERT INTO tickets VALUES (?,?,?)", rows)
    db.commit()
    return db
