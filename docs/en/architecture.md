# How Finance MCP works

[中文](../zh/architecture.md)

[FinanceMcpApp](../../finance_mcp/app.py) registers components and steps through [FlowLLM](https://flowllm-ai.github.io/flowllm/). Each named job has one input contract across CLI, MCP, HTTP and the SDK. The default service reads the catalog, notes and stored versions. Enable collection separately.

`FinanceMcpApp` extends `Application` and adds `modules = (components, steps)` to the FlowLLM built-ins. Classes declare their backend names with `@register("dashscope")` or `@register("collect_step")`. When assembling the app, FlowLLM collects decorated classes exported in each package’s `__all__`. YAML selects them by `backend`. Provider and connector factories use their mapping keys as backend names.

![Finance MCP](../../docs/figure/workflow.svg)

## From a source to a saved revision

1. A [provider](../../finance_mcp/providers/) contacts the configured upstream service. A [connector](../../finance_mcp/connectors/) checks rows and reports uncovered intervals.
2. `StorageOp` verifies or writes each body. `RunStore` commits a page of references and its checkpoint together. An incomplete page never advances coverage.
3. `EventHook` delivers a completion event. The receiver acknowledges consumption separately. [Inbox tools](tools.md) expose both states.
4. `data_list` returns keys. `data_read` checks the stored digest and retrieves exactly one revision. The client supplies no local paths.

## Reuse the data layer

Importing `finance_mcp.data` leaves the application and network clients unloaded. The example skips a known article but keeps its correction exactly once.

```python
from finance_mcp.data import ResourceKey, content_revision, unseen

first = ResourceKey("cls", "news-42", content_revision("First report"))
update = ResourceKey("cls", "news-42", content_revision("Revised report"))
assert list(unseen([first, update, update], known=[first])) == [update]
```

Use [the port contracts](data.md) to supply your own storage, run store and delivery hook. The host controls scheduling and logging. The [ReMe example](reme.md) describes that integration boundary.
