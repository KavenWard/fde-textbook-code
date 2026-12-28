# 第13章　检索增强与证据引用

本目录是第13章的配套代码。合众通信为虚构公司，手册、登记表和评估题均为合成数据，不是任何厂商或企业的资料。本目录可单独运行，不调用任何模型。

**嵌入与生成使用替身**（`standin.py`）：嵌入是字词片段哈希向量，生成只原样摘录原文。它们用来让链路、过滤、引用校验和评估脚本在离线环境跑通，由此得到的指标不代表任何真实模型的效果；表13-27仍记为待测。

## 文件与正文的对应

| 文件（`hezhong_ops/retrieval/`） | 正文 |
|---|---|
| `minimal.py` | 代码块13-1 |
| `chunk_record.py` | 代码块13-2 |
| `../../sql/chunks.sql` | 代码块13-3（需pgvector，本配套代码未执行） |
| `lexical.py` | 代码块13-4 |
| `index_stamp.py` | 代码块13-5 |
| `hybrid.py` | 代码块13-6 |
| `visibility.py` | 代码块13-7 |
| `prompt_tpl.py` | 代码块13-8 |
| `citation.py` | 代码块13-9 |
| `refusal.py` | 代码块13-10 |
| `wiki_lint.py` | 代码块13-11 |
| `metrics.py`、`evalset.py`、`evaluate.py` | 代码块13-12至13-14 |
| `../../tests/test_book_13_15.py` | 代码块13-15 |
| `corpus.py`、`identifiers.py`、`service.py`、`run_eval.py` | 13.9.2的管线，正文未列代码 |

`tests/test_faults.py`对应表13-28。检索配置清单和ADR-0006（提议中）见`docs/`。

## 运行

```sh
pip install -r requirements.txt
python -m pytest -q tests
python -m hezhong_ops.retrieval.run_eval
```

## 未实现的部分

真实嵌入与生成模型、重排、父子块、查询改写、检索缓存、数据库存储（用内存代替）、撤回后的物理清除、完整链路的提示注入测试、留出集评估。合成语料很小，各题型指标接近满分只说明脚本可运行。
