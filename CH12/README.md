# 第12章　企业知识库的建设与治理

本目录是第12章12.7节实验的配套代码。合众通信为虚构公司。手册、经验线索、缺口和核实记录均为合成数据，不是任何厂商或企业的资料。历史复盘只含第5章的开发样本，留出样本不在本目录。本目录可单独运行，不调用任何模型。

## 文件与正文的对应

| 文件（`hezhong_ops/docs/`） | 正文 | 内容 |
|---|---|---|
| `model.py` | 代码块12-1、12-2 | 登记模式、状态转换与可检索条件 |
| `registry.py` | 12.7.2脚本一 | 九条校验规则 |
| `scan.py` | 脚本二 | 到期与事件触发、重复内容 |
| `conflicts.py` | 脚本三 | 门限冲突发现 |
| `reconcile.py` | 脚本四 | 检索可见性与传播对账 |
| `gaps.py` | 脚本五 | 缺口归类、指派与时限 |
| `ingest.py` | 脚本六 | 增量采集 |
| `metrics.py` | 12.6.1 | 运营指标 |
| `build.py` | 12.7.1 | 生成合成内容与登记表 |
| `../../tests/` | 表12-14、12.7.3 | 故障注入与通过条件 |

维护规程、选型说明和ADR-0005（提议中）见`docs/`。内容清单在`data/registry/`，冲突登记在`data/conflicts.yaml`。

## 运行

```sh
pip install -r requirements.txt
python -m pytest -q tests
python -m hezhong_ops.docs.build        # 重新生成data/
python -m hezhong_ops.docs.registry     # 之后依次可运行scan、conflicts、reconcile、gaps、ingest、metrics
```

脚本中的扫描日固定为虚构日期2026-12-01，可用`--today`修改。九条校验之外，缺少审核人、门限冲突未登记两项也会拒绝提交。缺口归类只用关键词基线，向量聚类（选做）未实现。指标只对合成数据成立。
