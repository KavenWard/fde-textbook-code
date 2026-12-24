# hezhong_ops/adoption（第24章配套脚本，24.1至24.5）

使用事件模型、四类数据质量检查与四个采纳指标（24.1）；建议依赖度量、自主程度升降判定与推广闸门（24.3至24.4）；流程指标与采纳计划检查（24.5）。全部示例数据由合成脚本生成，缺陷按已知数量注入，阈值与数值均为示意。

## 文件
24.1
- `hezhong_ops/adoption/events.py`　事件模型与必需属性校验
- `hezhong_ops/adoption/quality.py`　缺失、重复、时钟与顺序错乱、身份映射错误的检出与去重
- `hezhong_ops/adoption/metrics.py`　用户采纳率、任务覆盖率、建议接受率（式24-1）、重复使用率
- `hezhong_ops/adoption/synth.py`　合成使用事件（24名用户、28天、固定随机种子）
- `hezhong_ops/adoption/report.py`　命令行入口，输出质量检查与指标
- `adoption_funnel.sql`　按周采纳漏斗（SQLite方言）；在合成数据上与Python的逐周结果一致

24.3至24.4
- `hezhong_ops/adoption/reliance.py`　过度依赖率（式24-2）、依赖不足率（式24-3）、Wilson区间、橡皮图章信号
- `hezhong_ops/adoption/autonomy.py`　自主程度升降判定：升级逐级且须确认，降级即时，恢复须连续3个周期无触发；动作类别上限
- `hezhong_ops/adoption/rollout.py`　推广闸门：逐层检查，样本不足的层标为“不足以判断”，所有层通过才放行
- `hezhong_ops/adoption/synth_reliance.py`　合成的复核记录（12名复核者，其中4名为橡皮图章式使用者）
- `hezhong_ops/adoption/report_reliance.py`　命令行入口，输出依赖度量、闸门与升降日志
- `autonomy_rules.yaml`　升降规则示例（正文节选的完整版）
24.5
- `hezhong_ops/adoption/process.py`　由步骤日志计算周期时间、人工处理时间、等待时间、交接次数、返工占比；并行步骤按时间区间合并，不重复计算
- `hezhong_ops/adoption/synth_process.py`　合成的工单核对步骤日志（改造前、改造后各60个任务）
- `hezhong_ops/adoption/plan_check.py`　采纳计划的完整性检查（必备项、成功判据、首次上线级别、动作类别上限、回退方式、复盘决定、个人考核）与试用样本量估算
- `hezhong_ops/adoption/report_plan.py`　命令行入口，输出流程指标对照、计划检查与样本量
- `adoption_plan.yaml`　采纳计划0.1版示例（正文节选的完整版，待Tom认定）

- `hezhong_ops/adoption/tests/`　单元测试（共20项）

## 运行
    python3 -m hezhong_ops.adoption.report
    python3 -m hezhong_ops.adoption.report_reliance
    python3 -m hezhong_ops.adoption.report_plan
    python3 -m unittest hezhong_ops.adoption.tests.test_adoption hezhong_ops.adoption.tests.test_reliance hezhong_ops.adoption.tests.test_process_plan

在scripts目录下运行；report_plan默认读取当前目录的adoption_plan.yaml。

## 24.3至24.4运行结果（合成数据，示意）
复核记录384条（12人，每人抽样30条、植入2条），其中错误建议96条（抽样72，植入24）。被依赖的建议占已展示建议的80.5%，未响应占2.9%。
过度依赖率53.1%（51/96），95%区间43.2%～62.8%；抽样50.0%（36/72），植入62.5%（15/24）。依赖不足率7.3%（21/288），区间4.8%～10.9%。
橡皮图章信号：4人（r08至r11），过度依赖率82.9%（29/35），被依赖建议的耗时中位数错误1.8秒、正确1.9秒；其余8人36.1%（22/61），错误12.1秒、正确7.3秒。
推广闸门：4个班组按用户数加权的合并更正率29.1%（低于0.35），但三班0.50未通过，夜班3人样本不足，不放行。
升降日志：L1升到L2，漂移告警降回L1，恢复观察满3个周期后再次升到L2。

## 24.5运行结果（合成数据，示意）
流程指标（改造前／改造后，各60个任务）：周期时间中位数48.9分／7.3分；人工处理时间7.6分／0.5分；等待时间41.9分／5.8分；交接次数均值0／2；有返工的任务占比11.7%／3.3%；走例外路径的任务占比0／15%。这些数字只演示指标的计算，不构成效果证据。
采纳计划检查：无错误；1条警告（标注样本中预计只有12条错误建议，过度依赖率区间约19%至68%）。
试用样本量：540个任务、建议接受率0.80时，区间半宽约3.4个百分点；标注120、300、540条（错误率10%、过度依赖率40%）时，过度依赖率区间分别为19.3%至68.0%、24.6%至57.7%、28.7%至54.0%。
