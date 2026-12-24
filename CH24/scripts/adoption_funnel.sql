-- 按周统计采纳漏斗。输入：已去重的事件表events与用户名册roster
WITH valid AS (                  -- 有效任务：展示过建议，且用户已响应
  SELECT user_pseudo, task_id, MIN(ts) AS ts
  FROM events GROUP BY user_pseudo, task_id
  HAVING SUM(event = 'shown') > 0
     AND SUM(event IN ('accepted','modified','rejected','handoff')) > 0
),
reach AS (                       -- 触达：当周看到过建议的用户数
  SELECT strftime('%Y-%W', ts) AS wk, COUNT(DISTINCT user_pseudo) AS reached
  FROM events WHERE event = 'shown' GROUP BY wk
),
done AS (                        -- 完成：当周完成有效任务的用户数与任务数
  SELECT strftime('%Y-%W', ts) AS wk,
         COUNT(DISTINCT user_pseudo) AS users, COUNT(*) AS tasks
  FROM valid GROUP BY wk
)
SELECT wk, reached, users, tasks,
       ROUND(1.0 * users / (SELECT COUNT(*) FROM roster WHERE eligible=1), 3)
FROM reach LEFT JOIN done USING (wk) ORDER BY wk;
