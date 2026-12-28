def check_final_state(db, fid, ticket, part):
    """终态验证：逐项断言，返回未通过的条件列表"""
    q = lambda sql, *a: db.execute(sql, a).fetchone()[0]
    bad = []
    if q("SELECT count(*) FROM flow WHERE id=? "
         "AND state='已完成'", fid) != 1:
        bad.append("流程未处于已完成")
    n = q("SELECT count(*) FROM reservations WHERE ticket=? "
          "AND part=? AND status='active'", ticket, part)
    if n != 1:
        bad.append(f"有效预留应为1条，实为{n}条")
    if q("SELECT count(*) FROM dispatches WHERE ticket=? "
         "AND status='open'", ticket) != 1:
        bad.append("派单应恰好1条")
    if q("SELECT count(*) FROM approval WHERE flow_id=? "
         "AND status='consumed'", fid) != 1:
        bad.append("批准应已被消耗")
    # 额外预留检查；任务外数据的未变化断言须另与运行前快照比较
    other = q("SELECT count(*) FROM reservations WHERE ticket=? "
              "AND part<>?", ticket, part)
    if other:
        bad.append("本工单出现非目标备件的预留")
    return bad
