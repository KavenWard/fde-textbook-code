# 第14章　实体、事件与证据链

本目录是第14章的配套代码。合众通信为虚构公司，数据均为合成数据。只依赖Python标准库（测试用pytest；`crosswalk.sql`需PostgreSQL及btree_gist扩展），不调用任何模型。Windows上zoneinfo可能需要另装tzdata。

## 文件与正文的对应

| 文件 | 正文代码块 |
|---|---|
| `er_normalize.py`、`er_fs.py`、`crosswalk.sql` | 14-1至14-3 |
| `er_link.py` | 14-4 |
| `time_norm.py`、`time_check.py` | 14-5、14-6 |
| `alarm_pair.py`、`seg_gap.py`、`net_time.py` | 14-7至14-9 |
| `route_check.py`、`plan_run.py` | 14-10、14-11 |
| `evidence_capture.py`、`evidence_check.py`、`claim_check.py`、`evidence_metrics.py` | 14-12至14-15 |
| `synth.py`、`report.py` | 14.9实验的合成数据与最小报告生成器，正文未列代码 |

## 运行

```sh
python -m pip install pytest
python -m pytest -q .
python synth.py      # 生成data/
python report.py     # 输出带证据编号的复盘报告草稿
python gold.py       # 重新生成data/gold/中的标注集
python eval_gold.py  # 在开发集上按表14-29评测；验收时加--split holdout
```

## 标注集（data/gold/）

| 文件 | 内容 |
|---|---|
| `reports.jsonl` | 30份复盘报告的要素标注（开发20、留出10），由第5章标注补充站点、起止时间、备件和处理过程 |
| `mentions.jsonl`、`register.csv` | 文档中编号的提及标注与站点台账 |
| `pairs.csv` | 对应关系标准答案，含坐标相近、名称相似的难负例 |
| `timeline_order.csv` | 事件时间线的标准顺序 |
| `routes.jsonl` | 100个路由问题，类型比例同表14-18，开发70、留出30 |
| `refuse_acceptance.jsonl` | 40个范围外验收样本 |
| `semantic_sample.csv` | 语义抽检表，“是否支持”和“标注人”留空，由读者填写 |

使用时注意以下几点。

- 标准答案在造数据时确定，不是人工独立标注，指标只说明流程和脚本能运行，不代表真实效果。
- 留出部分（含留出报告）只在验收时使用，不进入检索索引，不据此调规则。
- 本章不提供路由器。把自己的路由结果写成每行`{"id": "R001", "route": "sql"}`的文件，用`--routes-pred`评测；验收时还需包含`X001`至`X040`。
- 样本量小，多数比例条款会得到“未能判定”，这是预期结果。
- 事件关联的强关联错误比例未实现；表14-27的故障注入只覆盖测试文件中的部分项目。
