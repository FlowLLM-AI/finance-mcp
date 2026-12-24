# Agent Skill 接入

[English](../en/agents.md)

给同一个 Agent 选一份指南即可。服务会在每次调用时检查权限。

| 谁在使用 | 选哪一份 | 什么时候更新 |
| --- | --- | --- |
| 需要通用命令示例的 Agent | 下方的内置 Skill | 升级 Finance MCP 时 |
| 只允许访问部分任务的 Agent | [按当前权限生成](#按当前权限生成-skill) | 角色或可见任务改变时 |
| 本地部署维护者 | [在本地生成](#在本地生成指南) | 地址或默认参数改变时 |

## 安装内置 Skill

选择[中文版](../../finance_mcp/builtin/skills/finance-mcp_zh/SKILL.md)或[英文版](../../finance_mcp/builtin/skills/finance-mcp/SKILL.md)，只将所选文件保存到 Agent 技能目录下的 `finance-mcp/SKILL.md`，再重新加载技能。两份文件的技能名都是 `finance-mcp`，CLI 命令和 MCP 参数相同。快讯修订、跨日和覆盖率详见[数据使用经验](field-notes.md)。

要在 Python 中把内置说明交给 Agent，可以先执行 `from finance_mcp import load_skill`，再调用 `load_skill("zh")` 读取中文正文。`load_skill()` 默认读取英文，也支持 `zh_CN`、`en-US` 等地区写法。返回内容省略安装用的文件头，无需启动服务。

如果只希望 Agent 看到当前账号可用的命令，可以改用下面的 `build_skill`。权限变化后重新生成。

## 连接服务

按[快速开始](quickstart.md)安装。已有服务可跳过这一步。要启动本机服务，请在终端 A 执行。

```sh
# HTTP  http://127.0.0.1:8080
# MCP   http://127.0.0.1:8080/mcp
# 可选：本机默认免鉴权。启用鉴权时取消下一行注释并替换令牌
# export FLOWLLM_TOKEN="<your-private-token>"

# 地址和端口均可选。使用默认值时可简写为 finance-mcp start
finance-mcp start service.host=127.0.0.1 service.port=8080
```

下面的目录和快讯查询默认无需 token。要下载、获取实时报价或读取和校验 Tushare 分区，请先[配置服务鉴权](configuration.md)。开启鉴权后，在终端 B 设置 `FLOWLLM_TOKEN`，使用 Agent 实际获授权的令牌。服务地址有变时设置 `FLOWLLM_URL`，例如 `http://127.0.0.1:8090`。

## 选择 CLI 或 MCP

在终端 B 先试一次只读查询。`answer.items` 是服务已保存的快讯。空列表表示没有匹配结果，阅读进度保持不变。

```sh
finance-mcp health_check
finance-mcp news_catalog
finance-mcp news_read source=cls limit=5
```

| 入口 | 配置 | 验证 |
| --- | --- | --- |
| CLI | 确保 Agent 能执行 `finance-mcp`，在其环境设置所需的地址和令牌 | `finance-mcp news_read source=cls limit=5` |
| MCP | Streamable HTTP · `http://127.0.0.1:8080/mcp` · 开启鉴权时填 Bearer Token | `news_read` · `{"source":"cls","limit":5}` |

在允许下载的服务上试试这条指令。

> 下载最新财联社快讯，摘要最近 5 条，附上发布时间和原文链接，保留我的阅读进度。

检查调用记录。先调用 `news_download`，再调用 `news_read source=cls limit=5`，省略 `consumer`。只能读取时，直接查询已保存的数据。

## 按当前权限生成 Skill

调用 FlowLLM 的 `build_skill` 时按用户偏好选择语言。安装哪个内置文件不会改变服务的语言设置。命令名、参数名和 JSON 字段保持不变。

- `language=zh` 生成中文，`language=en` 生成英文。单次指定只影响这次输出。
- 省略 `language` 时使用服务配置 `skill.language`，默认 `en`。例如在终端 A 用 `finance-mcp start skill.language=zh` 启动服务，终端 B 执行 `finance-mcp build_skill` 就会得到中文。FlowLLM 不读取聊天内容。

在终端 B 执行以下命令，用 `--output` 将 Markdown 保存到客户端。

<!-- example build -->

```sh
finance-mcp build_skill language=zh --output .finance-mcp/generated-skills/finance-mcp/SKILL.md
```

生成的 `SKILL.md` 节选

```markdown
### `finance-mcp news_read`

按截止时间读取快讯，也可通过具名读者或游标订阅后续修订。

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

将生成的 `.finance-mcp/generated-skills/finance-mcp/` 文件夹复制到 Agent 的技能目录并重新加载。

## 在本地生成指南

要包含部署地址和非敏感参数的默认值，用启动时的配置在本地生成。令牌单独放在 Agent 的环境变量中。可按需添加 `--config app.yaml`。此命令不需要服务，也不访问数据源。标题、表头和 Finance MCP 的任务说明都随语言切换。本地指南还会包含经过参数校验的调用示例，生成时不会执行示例。

```sh
finance-mcp run build_skill language=zh --output .finance-mcp/local-skills/finance-mcp/SKILL.md
```

仓库根目录的 `skills/` 指向两种语言的内置文件。将生成结果保存在独立目录中，避免覆盖源文件。服务在每次调用时检查权限。

若为本例启动了服务，用完后在启动目录运行 `finance-mcp daemon stop`。

[四种接入方式](api.md) · [给 Agent 单独的令牌](configuration.md) · [文档首页](index.md)
