# Finance MCP 开发约定

[English](AGENT.md)

先读 [应用架构](docs/zh/architecture.md)、[数据协议](docs/zh/data.md) 和[源码目录](docs/zh/layout.md)。沿用 `finance-mcp` 仓库、发行包和 CLI，Python 包名为 `finance_mcp`。应用使用 FlowLLM，按框架开发范式扩展。先核对所在仓库、版本和已实现接口，保留无关工作。

1. 应用继承 `flowllm.Application`。按 `Component → Step → Job → HTTP / MCP / CLI / SDK` 设计。用 `@register` 标记实现类，再通过 `components.__all__` 或 `steps.__all__` 导出。配置预设复用框架。不要重写服务、守护进程、定时循环、插件加载或全局日志。
2. 下载在当前进程内执行。手动 Job 和定时 Job 共用 `CollectStep`，直接调用 `connector.collect`。启动分批补历史，到点先追增量再补缺。按页提交，中断后从已保存的进度恢复。
3. 数据基类放在 `finance_mcp.data`，供 ReMe 直接导入。新增来源先实现 `fetch`，按需实现 `plan` 和 `retention_for`。复用统一的逐页提交、去重、事件、清理与故障恢复。来源不决定本机路径或最终收件人。
4. 分开来源 ID、来源版本、存储版本、已提交进度和消费回执。回溯不能覆盖实时进度。无法证明完整时列出缺口。所有受理的运行都需最终 metadata 和可重试事件。
5. 通过 `StorageOp`、`RunStore`、`EventHook` 注入宿主行为，日志沿用最外层应用。ReMe 专属逻辑放在 ReMe。不能扩大宿主文件权限，不能删除未确认归属的内容和原件。
6. 移除旧研究流程、Op 执行字符串和旧配置。测试用合成数据和临时工作区。不得提交密钥、缓存分卷、下载数据、日志和构建产物。
7. 运行相关测试和全套测试。涉及存储时验证中断重放，涉及任务时用真实进程验证重启，涉及发布时核对同一版本的 wheel 和 sdist 内容并在隔离环境安装。报告本次实测与尚未验证的范围。
8. 在包的 `__init__.py` 中显式声明 `__all__`。跨项目只使用公开入口。`finance_mcp.data` 须能独立导入，避免加载应用、FlowLLM 或网络客户端。

## 语言约定

代码、注释、文档字符串、配置注释、默认提示和错误消息使用英文。Skill 的中文说明放入 `builtin/skill/zh.yaml`。README、开发指南和设计文档同时维护英文与中文。站点文档使用 `docs/en` 和 `docs/zh` 下相同的相对路径。根目录和随包经验使用 `_ZH.md` 后缀，两版互相链接。保留来源数据原文。
