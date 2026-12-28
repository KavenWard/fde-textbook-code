# 第16章　工作流与智能体

本目录是第16章的配套代码。数据均为合成数据，只依赖Python标准库（测试用pytest），不调用任何模型，不连接任何外部系统。

## 文件与正文的对应

| 文件 | 正文代码块 |
|---|---|
| `error_chain.py`、`gates.py`、`state_machine.py`、`agent_loop.py` | 16-1至16-4 |
| `approval.py`、`retry.py`、`saga.py`、`fanout.py` | 16-5至16-8 |
| `final_state.py`、`repeat_stats.py`、`executor.py` | 16-9至16-11 |
| `dispatch_flow.py` | 执行器依赖的表结构、表16-26的转移与台账模拟器，正文未列代码 |
| `step_dist.py` | 表16-12的计算 |

## 运行

```sh
python -m pip install pytest
python -m pytest -q .
```

## 范围

`test_executor.py`只含正常路径和批准后对象变化两项冒烟测试。表16-28的十一个场景、终态与统计脚本的整合、评估报告和ADR-0007由读者完成。

执行器按正文的示意范围实现：动作记录没有持久化，崩溃恢复、独占恢复权和对账需要自行补充。
