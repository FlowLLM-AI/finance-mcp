# Agent Skill 接入

[English](../en/agents.md)

## 连接服务

在 Agent 使用的环境里验证下方命令。首次安装请看[快速开始](quickstart.md)。只想离线查看已有快讯时，在本地运行 `finance-mcp run news_read source=cls limit=5`。仅关闭两个新闻调度仍会保留[其他定时任务](configuration.md#选择够用的权限)。

目录和新闻示例默认无需令牌。开启鉴权后，在终端 B 设置 `FINANCE_MCP_TOKEN`。自定义地址使用 `FINANCE_MCP_URL`。手动下载、实时报价和 Tushare 分区任务需由部署者[显式开放](configuration.md)。

## 选择 CLI 或 MCP

在终端 B 先试一次只读查询。`items` 是服务已保存的快讯。空列表表示没有匹配结果，阅读进度保持不变。

```sh
finance-mcp health_check
finance-mcp version
finance-mcp news_catalog
finance-mcp news_read source=cls limit=5
```

| 入口 | 配置 | 验证 |
| --- | --- | --- |
| CLI | 确保 Agent 能执行 `finance-mcp`，在其环境设置所需的地址和令牌 | `finance-mcp news_read source=cls limit=5` |
| MCP | Streamable HTTP · `http://127.0.0.1:8080/mcp` · 开启鉴权时填 Bearer Token | `news_read` · `{"source":"cls","limit":5}` |

## 安装内置 Skill

选择[中文版](../../finance_mcp/builtin/skills/finance-mcp_zh/SKILL.md)或[英文版](../../finance_mcp/builtin/skills/finance-mcp/SKILL.md)，只将所选文件保存到 Agent 技能目录下的 `finance-mcp/SKILL.md`，再重新加载技能。两份文件的技能名都是 `finance-mcp`，CLI 命令和 MCP 参数相同。快讯修订、跨日和覆盖率详见[数据使用经验](field-notes.md)。

要在 Python 中把内置说明交给 Agent，可以先执行 `from finance_mcp import load_skill`，再调用 `load_skill("zh")` 读取中文正文。`load_skill()` 默认读取英文，也支持 `zh_CN`、`en-US` 等地区写法。返回内容省略安装用的文件头，无需启动服务。

如果已用 pip 安装，可以从包内直接取出含文件头的 Skill。在 Agent 的技能目录中执行以下脚本。安装中文版时把脚本中的 `language = "en"` 改成 `language = "zh"`。已有文件时脚本会停止，请先比较本地修改。

```python
from importlib.resources import files
from pathlib import Path

language = "en"
folder = {"en": "finance-mcp", "zh": "finance-mcp_zh"}[language]
source = files("finance_mcp").joinpath("builtin", "skills", folder, "SKILL.md")
target = Path("finance-mcp/SKILL.md")
target.parent.mkdir(exist_ok=True)
with target.open("xb") as stream:
    stream.write(source.read_bytes())
```

## 让 Agent 核对一条快讯

打开新会话，先试一条只读请求。

> 查 2026 年 12 月 15 日北京时间 10:05 时已经收到的财联社快讯，最多五条。列出原文链接、发布时间和接收时间，保留我的阅读进度。如果本地历史没覆盖到这一天，请说明。

查看调用记录。Agent 应该使用 `news_read`，传入 `source=cls`、`limit=5` 和带时区的 `as_of`。每条 `received_at` 都应早于或等于截止时刻。如果 Agent 断言当时没有新闻，先检查服务是否返回了 `insufficient_history`。[离线跑一遍对照实验](replay.md)。

服务显式开放 `news_download` 后，可以另外请求更新。此时应先下载再读快照。采集端可能访问外部来源。

## 查看当前服务

通过在线帮助查看实际开放的命令和查询参数。需要处理后再确认时，先用空游标读取。

```sh
finance-mcp help
finance-mcp help name=news_read_changes
finance-mcp news_read_changes source=cls 'cursor=""' limit=5
```

处理成功后保存 `next_cursor`。若使用具名 `consumer`，则读取后自动推进进度。如果为本例启动了服务，用完后在启动目录运行 `finance-mcp daemon stop`。

[四种接入方式](api.md) · [服务配置](configuration.md)
