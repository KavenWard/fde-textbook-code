# 第7章　模型调用、提示与结构化输出

本目录是第7章的配套代码与数据。合众通信为虚构公司，数据均为合成数据，数字均为示意。运行环境为Python 3.10及以上；模型调用只用标准库，测试需要pytest。

## 文件与正文的对应

| 文件 | 正文 | 内容 |
|---|---|---|
| `hezhong_ops/models/adapter.py` | 7.2.2 | 超时、重试与总预算，错误归类（表7-3） |
| `hezhong_ops/models/record.py` | 7.2.3 | 调用记录 |
| `hezhong_ops/models/channels.py` | 7.2.4、7.5.4 | 替身、云端、本地三条渠道 |
| `hezhong_ops/models/swap_intent_v*.txt`、`prompts.py` | 7.3 | 带版本号的提示与拼装 |
| `hezhong_ops/models/schema.py`、`validate.py`、`judge.py` | 7.4 | 输出模式、三道校验、修复与裁决 |
| `hezhong_ops/models/pipeline.py` | 7.5.6 | 一张工单的完整流程与输入检查 |
| `hezhong_ops/evals/run_swap.py` | 7.5.3 | 运行R0至R5 |
| `hezhong_ops/evals/swap_report.py`、`compare.py`、`stats.py` | 7.5.5、7.5.7 | 指标汇总、配对比较、区间与检验 |
| `tests/` | 7.5.6 | 故障注入与边界测试 |

## 运行

在`CH07`目录下执行。

```
python -m pytest -q tests
python -m hezhong_ops.evals.run_swap --run R0 --fault-tests passed
```

`--fault-tests`按上一条命令的实际结果填写。R0使用替身，只检验流程与故障路径，其一致率不反映任何模型的质量。报告与调用记录写入`out/`。

## 云端版（R1至R3）

接口采用常见的Chat Completions写法。模型须填固定的版本快照。

```
export HZ_CLOUD_BASE_URL=服务地址（含版本路径）
export HZ_CLOUD_API_KEY=密钥（只放环境变量，不写入文件）
export HZ_CLOUD_MODEL=模型快照标识
python -m hezhong_ops.evals.run_swap --run R1 --fault-tests passed --price-in 单价 --price-out 单价
```

模型不接受温度参数时，设`HZ_CLOUD_TEMPERATURE=`（空值）。

## 本地版（R4、R5）

本地版使用Ollama服务，先自行安装并拉取一个小型指令模型。

```
export HZ_LOCAL_MODEL=本地模型名
python -m hezhong_ops.evals.run_swap --run R4 --fault-tests passed
```

本地版与云端版不等价，差别见表7-8，两者的结果分开报告。首次接入时程序先发一条请求检查引擎是否接受本项目的模式，不接受则退回提示加重试。

## 提示版本的比较

```
python -m hezhong_ops.evals.compare out/R1_v1_records.jsonl out/R3_v2_records.jsonl
```

第三版提示用`--run R3 --prompt v3`运行。

## 数据

`hezhong_ops/evals/data/swap_intent_v1.1.jsonl`由`tools/build_swap.py`从第5章开发集生成：原开发集60条，其中4条做提示示例，余下56条为比较样本；另有补写样本17条，单独汇总。`swap_injected.jsonl`为10条夹带指令的描述。

这里的换件意图标签由生成脚本按三条判定条款给出，**没有经过两人独立标注和裁定**。提及“同上次”的两条按无法判定处理。正式实验应按7.5.2补标，并记录分歧与裁定结果。

## 限制

- `urllib`的超时针对单次网络操作，不是整个请求的总时长；对耗时有严格要求时应换用支持总超时的客户端。
- 描述长度上限500字、单次超时20秒、总预算30秒均为示意，应按实测延迟调整。
- 原始输出默认写入`out/raw`，可用`HZ_RAW_DIR`改到受控目录。不要把真实工单送到外部服务。
