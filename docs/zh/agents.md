# 按权限生成调用指南

[English](../en/agents.md)

先用[内置 Skill 与避坑经验](field-notes.md)教 Agent 如何判断数据，再单独生成当前身份的调用指南。权限变更后请重新生成。

按[快速开始](quickstart.md)安装。已有服务可跳过这一步。要启动本机服务，请在终端 A 执行。

```sh
# HTTP  http://127.0.0.1:8080
# MCP   http://127.0.0.1:8080/mcp
# 可选：本机默认免鉴权。启用鉴权时取消下一行注释并替换令牌
# export FLOWLLM_TOKEN="<your-private-token>"

# 地址和端口均可选。使用默认值时可简写为 finance-mcp start
finance-mcp start service.host=127.0.0.1 service.port=8080
```

本机默认无需 token。开启鉴权后，在终端 B 设置 `FLOWLLM_TOKEN`，使用 Agent 实际获授权的令牌。服务地址有变时设置 `FLOWLLM_URL`，例如 `http://127.0.0.1:8090`。

## 按当前权限生成 Skill

在终端 B 执行。`--output` 把服务返回的 Markdown 保存到客户端，`language` 可选 `zh` 或 `en`。

<!-- example build -->

```sh
finance-mcp build_skill language=zh --output .finance-mcp/generated-skills/finance-mcp/SKILL.md
```

生成的 `SKILL.md` 节选

```markdown
### `finance-mcp news_read`

Read news as of a cutoff or follow new versions by consumer or cursor.

| 参数 | 类型 | 必填 | 默认值 |
|---|---|---|---|
| `days` | integer | 否 | — |
| `start` | string | 否 | — |
| `end` | string | 否 | — |
| `source` | string | 是 | — |
| `consumer` | string | 否 | — |
| `cursor` | string | 否 | — |
| `as_of` | string | 否 | — |
| `scheduled_day` | string | 否 | — |
| `limit` | integer | 否 | — |
```

远程指南只列出当前身份可用的命令和 MCP 工具，不包含服务地址、自定义示例或参数默认值。表格中的 `—` 表示未展示。生成指南不会改变权限，也不会把 token 写入文件。

## 选择 CLI 或 MCP

将生成的 `.finance-mcp/generated-skills/finance-mcp/` 文件夹复制到 Agent 的技能目录并重新加载。再给 Agent 配置一种调用方式。

| 入口 | 配置 | 验证 |
| --- | --- | --- |
| CLI | 确保 Agent 能执行 `finance-mcp`，在其环境设置所需的地址和令牌 | `finance-mcp news_read source=cls limit=5` |
| MCP | Streamable HTTP · `http://127.0.0.1:8080/mcp` · 开启鉴权时填 Bearer Token | `news_read` · `{"source":"cls","limit":5}` |

在允许下载的服务上试试这条指令。

> 下载最新财联社快讯，摘要最近 5 条，附上发布时间和原文链接，保留我的阅读进度。

检查调用记录。先调用 `news_download`，再调用 `news_read source=cls limit=5`，省略 `consumer`。只能读取时，直接查询已保存的数据。若为本例启动了服务，用完后在启动目录运行 `finance-mcp daemon stop`。

## 本地生成和内置技能

要包含部署地址和非敏感参数的默认值，用启动时的配置在本地生成。令牌单独放在 Agent 的环境变量中。可按需添加 `config=app.yaml`。此命令不需要服务，也不访问数据源。选择中文时，指南标题和表头使用中文，Finance MCP 的任务说明保留英文。

```sh
finance-mcp start job=build_skill language=zh --output .finance-mcp/local-skills/finance-mcp/SKILL.md
```

需要数据使用经验时，复制完整的[内置技能目录](../../finance_mcp/builtin/skills/finance-mcp/)，保留 `references/` 中的[快讯修订](../../finance_mcp/builtin/skills/finance-mcp/references/news.md)、[Tushare 覆盖检查](../../finance_mcp/builtin/skills/finance-mcp/references/tushare.md)和[分钟线跨日读取](../../finance_mcp/builtin/skills/finance-mcp/references/market.md)。仓库根目录的 `skills/` 是指向内置技能的链接。生成的同名指南请另存，避免覆盖。

[四种接入方式](api.md) · [给 Agent 单独的令牌](configuration.md) · [文档首页](index.md)
