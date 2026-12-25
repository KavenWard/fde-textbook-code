# 第8章　第一个可运行版本

本目录是第8章的配套代码与数据。合众通信为虚构公司，数据均为合成数据，版本号、日期和数字均为示意。运行环境为Python 3.10及以上。本目录可单独运行，其中`hezhong_ops/models/`与第7章相同，评分器等来自第5章。

## 文件与正文的对应

| 文件 | 正文 | 内容 |
|---|---|---|
| `hezhong_ops/service/fetch.py`、`pipeline.py` | 8.2.1、8.2.3 | 只读取数、串联与失败出口（表8-3） |
| `hezhong_ops/service/response.py` | 8.2.2 | 响应模型与不变量 |
| `hezhong_ops/rules/` | 8.2.1、8.3.3、8.5 | 核对规则、口径参数、换件说法清单 |
| `hezhong_ops/evals/runner.py`、`versions.py` | 8.2.4、8.6 | 评估运行器与版本记录 |
| `docs/agent_permissions.example.json` | 8.3.2 | 编码智能体的权限配置示例 |
| `ci/check.sh`、`requirements.lock` | 8.3.5 | 合并前检查与依赖锁定 |
| `hezhong_ops/service/daily_list.py`、`feedback.py` | 8.2.1、8.4.2 | 每日清单、操作日志与更正记录 |
| `docs/temp_items.yaml`、`ci/check_temp_items.py` | 8.5 | 临时项登记表与到期检查 |
| `docs/component_list.yaml` | 8.6.3 | 组件版本清单 |
| `tests/` | 8.2.3、8.3 | 失败注入、边界值、不变量与反例测试 |

## 运行

在`CH08`目录下执行。

```
python -m pip install pyyaml pytest
python -m pytest -q tests
python -m hezhong_ops.evals.runner --split synthetic
python -m hezhong_ops.evals.runner --split dev --must-pass hezhong_ops/evals/must_pass.txt
python -m hezhong_ops.service.daily_list
python ci/check_temp_items.py 2027-06-01
```

临时项的到期日以虚构的验证门日期2027-06-30为起点。不带日期参数时按当天检查，过期后检查失败是预期行为。

完整的合并前检查需要Linux或macOS的shell和git仓库，建议在新的虚拟环境中运行：

```
BASE_REF=origin/main bash ci/check.sh
```

依赖锁定文件在Python 3.13下生成；其他版本如安装失败，用`pip-compile --generate-hashes`重新生成。

## 关于结果的说明

- 规则版在合成开发集上60条全部通过。这只说明管线畅通：清单和规则是对照同一批合成数据写的。正文8.2.4中的50/58、55/58等数字是示意，本代码不会复现，也不复现0.1和0.1.1中的错误。
- 模型环节默认关闭（`rules/params.yaml`中`model_enabled`）。开启后需在调用时传入第7章的渠道对象，真实模型调用的运行方法见第7章。
- 配套代码没有第8章的图形界面；8.4的操作日志与更正记录以`feedback.py`的函数提供。
- 时限计算沿用第5章口径登记表r1：已到场的工单按到场时刻定案。

## 留出集

真实项目的留出集及其标签不得放进开发仓库，应放在独立账号的评估环境里。这里一并提供合成的留出集，只为让读者跑通“只返回汇总、每次运行留记录”的流程（`--split holdout`，记录写入`out/holdout_runs.jsonl`）。
