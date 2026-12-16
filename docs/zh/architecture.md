# 应用架构

[English](../en/architecture.md)

[FinanceMcpApp](../../finance_mcp/app.py) 通过 [FlowLLM](https://flowllm-ai.github.io/flowllm/zh/) 注册组件和步骤。同一任务在 CLI、MCP、HTTP 和 SDK 中共用输入定义。默认服务负责查目录、读经验和本地版本。采集按需启用。

`FinanceMcpApp` 继承 `Application`，通过 `modules = (components, steps)` 在 FlowLLM 内置实现上添加业务能力。组件和 Step 在类上用 `@register("dashscope")`、`@register("collect_step")` 声明后端名，并由各自包的 `__all__` 导出。应用组装时收集这些实现，YAML 的 `backend` 按名称选择它们。数据提供方和连接器复用各自工厂映射的键作为后端名。

![Finance MCP](../../docs/figure/workflow.svg)

## 从来源到版本

1. [提供方客户端](../../finance_mcp/providers/)请求已配置的上游服务。[连接器](../../finance_mcp/connectors/)校验记录并报告未覆盖区间。
2. `StorageOp` 校验或写入正文。`RunStore` 将整页引用和进度一起提交。没有提交的页面不会推进覆盖范围。
3. `EventHook` 投递完成事件。接收方再单独确认消费。[收件箱工具](tools.md)负责查询与确认。
4. `data_list` 返回版本键。`data_read` 校验存储摘要后读取指定版本。客户端无需传入本地路径。

## 复用数据层

导入 `finance_mcp.data` 不加载应用或网络客户端。下面的例子跳过已见的新闻，保留一次修订。

```python
from finance_mcp.data import ResourceKey, content_revision, unseen

first = ResourceKey("cls", "news-42", content_revision("First report"))
update = ResourceKey("cls", "news-42", content_revision("Revised report"))
assert list(unseen([first, update, update], known=[first])) == [update]
```

通过[接口协议](data.md)注入自己的存储、进度记录和投递方式。调度和日志由宿主负责。[ReMe 示例](reme.md)展示了对接边界。
