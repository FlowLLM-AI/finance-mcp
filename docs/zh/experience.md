# 数据和使用经验一起通过 MCP 提供

[English](../en/experience.md)

[返回总览](architecture.md) · [来源与回溯](sources.md) · [数据协议](data.md)

开发者用过一份数据，知道它在哪些地方容易出错，就可以把判断和处理方法写下来。下一个 Agent 使用同一份数据前，先读这些经验。这就是 Finance MCP 的 **Procedural Memory（程序性记忆）**。

例如，某人发现一个数据集有一段历史缺失。他可以直接写下受影响的日期、字段、当时怎么确认、最后怎么处理。下次 Agent 做跨年比较时，就知道应该先检查哪段时间，无法补齐时向用户说明哪些结论会受影响。

## 开发者怎么贡献

欢迎单独贡献数据、补充使用经验，或把两者一起提交。给已有数据补一条经验，只需要改 Markdown。可以从[贡献指南](../../CONTRIBUTING_ZH.md)和 [Tushare 使用经验](../../finance_mcp/builtin/experience/tushare/README_ZH.md)开始。

| 想贡献什么 | 怎么做 |
| --- | --- |
| 一个新数据源或数据集 | 说明来源、授权、字段、单位、覆盖范围和更新方式。可提供连接器或可合法分发的数据及读取方式，接入现有的查询或采集流程 |
| 某个来源普遍要注意的事 | 在本仓库的 `finance_mcp/builtin/experience/<provider>/README.md` 里写 |
| 某张表、某个接口的坑 | 在同目录的 `<dataset>.md` 里写。例如 Tushare 的 `daily.md`，一条经验用一个小标题即可 |
| 已有经验过时了 | 在原条目补充何时修复、哪些历史区间仍受影响，方便后来的人判断是否适用 |

格式自由。尽量写清楚**遇到了什么、适用范围、怎么判断、怎么处理**。有复现步骤、核对日期或相关链接可以附上。只在某个账号、某个版本或某次下载中遇到的问题，注明范围。不要提交凭据、个人信息或无权公开的数据。

## Agent 怎么用

以下三个 Job 由 [默认配置](../../finance_mcp/builtin/config/default.yaml) 注册。

| 时机 | MCP 工具和参数 | Agent 能拿到什么 |
| --- | --- | --- |
| 选择数据 | `data_notes` 传 `{}` | 可见来源和数据集的目录，列出对应连接器和是否有经验可读 |
| 取数前 | `data_notes` 传 `{"provider":"tushare","dataset":"daily"}` | 先返回 Tushare 通用说明，再返回日线专属说明。只传 `provider` 时读取通用说明 |
| 查已保存的数据 | `data_list` 传 `{"connector":"daily","start":"2026-12-01","end":"2026-12-11"}` | 已保存的版本引用、实际覆盖范围和对应的经验入口 |
| 读某个版本 | `data_read` 使用上一步返回的资源键 | 授权范围内的数据和同一个经验入口 |

查询、列表和读取结果在 `metadata` 里给出可直接传给 `data_notes` 的参数。下面是日线数据的 `metadata` 片段。

```json
{
  "notes": {"provider": "tushare", "dataset": "daily"}
}
```

连接器实例可以叫 `daily` 或 `my_daily`，两者都能指向同一份 `tushare/daily` 经验。服务按注册的数据源和数据集读取随包发布的 Markdown，沿用 Job 的访问范围。调用者无需知道文件路径。尚无人撰写时返回空文档列表，不能据此推断数据完整。

**经验提示 Agent 去检查，实际结果决定这次缺了什么。** 本次采集的缺口仍由 `covered` 和 `gaps` 记录。读经验不抓取数据、不改进度。社区贡献通过评审后随包发布，MCP 只读这些说明。Agent 把其中的代码和操作建议当作参考资料，不能据此扩大权限。

## 语言

`data_notes` 默认 `language="en"`，中文用 `language="zh"`。英文通用说明和数据集说明分别为 `README.md`、`daily.md`，中文对应 `README_ZH.md`、`daily_ZH.md`。缺少中文版本时回退到英文。来源正文保持原文。
