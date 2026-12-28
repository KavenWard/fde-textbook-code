# 第15章　工具契约与MCP

本目录是第15章的配套代码。合众通信为虚构公司，数据均为合成数据，不调用任何模型，不连接任何生产系统。需要Python 3.10及以上。

## 文件与正文的对应

| 文件 | 正文代码块 |
|---|---|
| `contracts/add_ticket_note.json` | 15-1 |
| `validate.py`、`idempotency.py` | 15-2、15-3 |
| `tool_layer.py`、`protocol.py`、`schema_gen.py`、`audit.py` | 15-5至15-8 |
| `auth.py`、`approval.py`、`pins.py`、`lint.py`、`layers.py` | 15-9至15-13 |
| `test_idempotency.py`、`asset_export.py` | 15-14、15-15 |
| `strict_server.py`、`server_ticket.py`、`test_server.py` | 15-16至15-18 |
| `server_ticket_lab.py`、`server_docs.py`、`context.py`、`ticket_db.py` | 15.9实验实现，正文未列代码 |

代码块15-4（HTTP请求）和15-19（检查器命令）不是Python代码，未单列文件。

## 运行

```sh
python -m pip install -r requirements.txt
python -m pytest -q .
python server_ticket_lab.py   # 以stdio方式启动工单服务器
```

身份由环境变量`CALLER_ID`、`CALLER_SCOPES`、`CALLER_SITES`指定，是本机模式的示意，不能替代传输层认证。`ENABLE_WRITE_TOOLS=1`且范围含`tickets:note`时才能写备注。

## 未实现的部分

- 资源台账服务器：是习题9的内容，这里只提供导出文件适配层。
- HTTP传输与OAuth授权：过期令牌只测了声明校验逻辑。
- MCP检查器命令行测试、模型评估与60个评估任务。
- 文档库用内存中的合成片段做关键词匹配，未接第13章的索引。
- 幂等记录和备注保存在内存中，进程退出即丢失。
