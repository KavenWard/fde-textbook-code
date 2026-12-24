# hezhong_ops/evals（示意，第5章配套）

与评估框架无关的评估脚本骨架：被评系统是“输入字典、输出字典”的可调用对象，样本是`EvalSample`，评分器是纯函数。

- `schema.py` 样本记录；`graders.py` 程序评分器；`runner.py` 每条样本跑k次，留出集只返回汇总
- `aggregate.py` 按样本汇总（每次都通过才算通过；硬失败项按运行次数统计）
- `stats.py` Wilson区间、零失败上界、最少通过数、作答最低把握
- `gate.py` + `thresholds.yaml` 按门槛t1判定；`report.py` 生成验收报告
- `controls.py` 对照系统与自检；`synth.py` 自检用的合成样本（只检验逻辑）
- `caliber.py` 口径登记表r1（时限状态、是否在等备件）；`dataset.py` 读取与核对随书示例数据；`graders_report.py` 复盘报告的要素评分
- `data/v1/` 随书示例数据（虚构：100条工单、30份复盘报告标注、双人标注与裁定、标注指南），说明见其中的README.md；`tools/build_v1.py` 是它的生成脚本
- `judge_calib.py` 裁判校正换算

自检（合成样本）：`python -c "from hezhong_ops.evals import controls; controls.selftest('hezhong_ops/evals/thresholds.yaml')"`
自检（示例数据）：`python -c "from hezhong_ops.evals import controls, dataset; controls.selftest('hezhong_ops/evals/thresholds.yaml', dataset.load_tickets())"`
测试：`python -m pytest tests`
所有数值均为示意，不是合众通信实测。依赖：Python 3.10+、PyYAML。
