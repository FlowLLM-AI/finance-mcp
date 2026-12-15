# 连接器与存储协议

[English](../en/data.md)

[返回总览](architecture.md) · [接入 ReMe](reme.md) · [各来源的锚点](sources.md)

**连接器回答“这次读到了什么”。存储 Op 回答“保存在哪里”。Hook 回答“结果交给谁”。** 基类按固定顺序调用它们。直接查询只复用数据源客户端，以下流程适用于需要持久进度的采集。运行接口以 [finance_mcp.data](../../finance_mcp/data/) 的模型和[基类](../../finance_mcp/data/base.py)为准。下文也列出宿主扩展和后续验收目标。

以财联社为例。某页包含三条新闻，第一条已见过，第二条是新消息，第三条保存时磁盘满了。系统保留已经写好的第二条，进度停在上一页，发送一条失败结果。释放空间后重试，核对第二条并继续保存第三条。两条新消息都要出现在成功提交的页清单里，下游不能漏掉之前写到一半的第二条。

## 1. 新来源要实现什么

`BaseDataConnector` 放在 `finance_mcp/data/base.py`。它是可嵌入的 Python 基类。框架组件 `ConnectorComponent` 管生命周期、`bind()` 和依赖注入，手动和定时采集复用绑定好的客户端。ReMe 有自己的组件适配器，复用同一个基类。数据层不导入 ReMe、QwenPaw 或 Web 服务。

```text
BaseDataConnector
├── TushareDailyConnector          交易日与完整分区
├── ClsNewsConnector               时间窗和重叠读取
└── MarketBarsConnector            BTC 小时线，黄金复用日线连接器
```

`ports` 由宿主传入。最小示例可以接入 ReMe 自己的存储、运行记录、日志和通知。宿主提供的 Hook 实现 `async deliver(event)`，在事件持久化后返回回执。

```python
from finance_mcp.data import Ports


async def collect(connector, request, storage, journal, hook, logger):
    ports = Ports(storage_op=storage, run_store=journal, event_hook=hook, logger=logger)
    return await connector.collect(request, ports=ports)
```

接口见 [ports.py](../../finance_mcp/data/ports.py)。只有独立服务需要额外管理采集计划、对账、查询与收件箱。替换独立服务的整个存储后端时，还需实现 [JournalRunStore](../../finance_mcp/components/journal.py) 和 [LocalStorageOp](../../finance_mcp/components/storage.py) 中的查询及运行管理方法。

- 一般只实现 `fetch`。默认 `plan` 将待采集区间按 UTC 日长切窗，回溯时跳过已确认的区间。需要按交易日、时间区间或会话分片时重写 `plan`。允许覆盖 `retention_for`，不能绕过最后的删除检查。
- `collect` 可在页数、字节数和时限内循环取页，每页单独提交。宿主可把预算设成一页。长回溯分批执行。网络请求期间不占用连接器写锁。正文落盘、检查点加载和页提交使用线程池。
- 存储、运行记录和通知三者可单独替换。业务扩展放在来源或这些接口的实现里。Hook 只接收已落盘事件。用户自定义存储 Op 不需要引入旧版 `flow_content` 或 Op 调度器。

### 新增一个来源的最小例子

假设已有一个分页的公告客户端，保证条目有稳定 ID 和版本。客户端由组件创建并注入，先过滤授权范围。只需把返回值转成通用格式。此处假设客户端已经验证本页覆盖范围。

```python
from finance_mcp.data import BaseDataConnector, Page, Resource, ResourceKey


class BulletinConnector(BaseDataConnector):
    def __init__(self, instance, client):
        self.instance = instance
        self.client = client

    async def fetch(self, request):
        batch = await self.client.list_bulletins(
            window=request.window,
            after=request.anchor,
            token=request.page_token,
            limit=request.limit,
        )
        return Page(
            items=tuple(
                Resource(
                    key=ResourceKey(self.instance, row.id, row.revision),
                    media_type="text/plain",
                    suffix=".txt",
                    body=row.text,
                    replayable=False,
                )
                for row in batch.rows
            ),
            next_token=batch.next_token,
            has_more=batch.next_token is not None,
            complete_through=batch.complete_through,
            gaps=batch.gaps,
        )
```

这个子类没有路径、数据库、邮件地址或定时表达式。单元测试可以给它传一个只会返回两页数据的模拟客户端。

## 2. 来源、保存和进度分别用什么标识

| 类型 | 核心字段 | 约束 |
| --- | --- | --- |
| `CollectRequest` | `run_id, connector, mode, start, end, phase, limits` | 先把相对天数解析成固定边界。`phase` 为 `init / scheduled / manual` |
| 检查点流 | 工作区、实例、数据集、过滤条件指纹、分区、进度种类 | 切换账号或过滤语义用新命名空间。回溯计划与实时进度隔离 |
| `FetchRequest` | `window, anchor, page_token, limit` | 给来源当前窗口、已完成边界和页内位置。源端私有令牌不进入公开文件 |
| `ResourceKey` | `connector, source_id, revision` | 连接器实例内稳定 ID 加来源版本。键的作用域是当前工作区 |
| `Resource` | `key, media_type, suffix, body, source_url?, published_at?, updated_at?, replayable` | 待写入。正文可为文本、字节或可重开的异步流。URL 脱敏，默认不能保证重取 |
| `Page` | `items, next_token, has_more, complete_through, gaps` | 提供候选进度。只有确认完整的区间才能推进边界 |
| `SavedResource` | `key, uri, storage_version, sha256, size, saved_at, media_type, replayable` 及来源时间与出处 | URI 由存储返回。`storage_version` 用于检查本地变化，`revision` 表示源端版本 |
| `PageCommit` | `run_id, stream, seq, refs, changes, next_checkpoint, counts` | 保存本次确认的引用、首次提交的变化、下一检查点和页计数 |
| `Checkpoint` | `generation, anchor, window, page_token, covered, gaps` | 分页与完整覆盖分开。敏感位置只存凭据引用。`generation` 用于比较后提交 |
| `CleanupResult` | `candidates, deleted, skipped, failed` | 每项给引用和原因。执行与预览返回相同结构 |

`ResourceKey.digest()` 按 `[connector,source_id,revision]` 的紧凑 JSON 数组计算 UTF-8 SHA-256，非 ASCII 字符原样编码。`content_revision` 只对稳定字节计算摘要，抓取时间和临时链接不得混入。没有可信版本时，在限额内流式暂存并计算摘要，然后确定键。一次性正文流在取消和失败时也必须关闭。

保存例子为 `items/<完整键摘要>/content.json` 和 `meta.json`。实例名只允许安全单段，扩展名来自白名单。来源给的文件名不能直接成为目标路径。文件正文变动、来源版本变动、检查点前进是三件独立的事。

## 3. 每页怎样提交

**允许源端重读，保证同一版本只作为新变化提交一次。** 默认运行目录按工作区与连接器实例隔离。

```text
<workspace>/
├── daemon/                              # FlowLLM supervision
├── resource/<connector>/items/<key_digest>/
│   ├── content.json
│   └── meta.json
├── state/<connector>/
│   ├── pages/<seq>.json
│   ├── runs/<run_id>/start.json
│   ├── runs/<run_id>/run.lock
│   ├── runs/<run_id>/final.json
│   ├── receipts/<event_digest>.json
│   ├── unresolved/<run_id>.json
│   ├── outbox/<run_id>.json
│   ├── cleanup/<key_digest>.json
│   ├── write.lock
│   └── index.db
└── inbox/<event_digest>.json
```

1. **登记。** 授权后按调用者、连接器和请求键确定 `run_id`，在 `start.json` 保存原始参数的摘要与固定区间。相同键改参数时返回冲突。`CollectStep` 在当前进程等待下载。`RunStore.run(request)` 是异步上下文，同一运行的并发调用等待前一次完成，再返回已保存的结果。
2. **取页。** 读检查点和版本号，在写锁外获取一页。来源支持列表和详情分离时先查版本键，已知且校验通过的记录不再取详情。来源只返回全文时收到后去重。`has_more=true` 却没有可前进的位置时报告错误，禁止死循环。
3. **写内容。** 获取当前连接器的跨进程写锁，重查版本和权限。统一去重历史与实时两路输入。已有提交且内容一致记复用。只有正文时核对摘要再补记录。已写完整但还未被任一页提交的条目仍计入 `changes`。相同键对应不同正文时报冲突，禁止覆盖。
4. **推进进度。** 所有正文、元数据核验成功后，`commit_page(expected=generation)` 原子发布一条页记录，包含下一位置。比较失败就从最新进度重算。窗口未读完只更新分页状态。遇到空页要区分确实没有数据和暂未发布。断页、截断或权限错误均不跨越缺口。
5. **最后收口。** 所有出口共用 `finish`，以 `run_id` 为唯一键，把最终计数、已提交页引用、状态和待投递事件同写入 `final.json`。正常完成、异常、取消均进入该流程。进程被强制终止时，恢复 Step 使用已提交页补齐结果。
6. **投递。** 写入终态后立即尝试通知。`deliver_events` 在启动和此后每分钟恢复未结束的运行，重试未确认的事件。接收方按 `event_id` 去重。通知失败不触发重新下载。

恢复时跳过仍持有运行锁的下载。锁已释放且没有 `final.json` 时，从该运行的页清单还原计数和缺口，记录 `interrupted`。已有终态则只清理残留标记。补缺时用新请求键和相同固定区间，自动采集在后续批次继续。

每个连接器实例的下载根目录是 `<workspace>/resource/{connector_name}/`。`items/` 按版本键分目录。进程日志统一使用 `<启动目录>/logs/finance-mcp-<workspace_id>/`。默认单机实现用操作系统文件锁和同目录临时文件原子发布。`seq` 在实例锁内分配，`commit_page` 还要核验相应 检查点流 的代数。按源 ID 建的查询索引、游标快照和已见键缓存都可从页记录及清理记录重建。多机共享后端要提供等效的条件提交和互斥能力，否则限制为单写者。不能假设一个 `asyncio.Lock` 能锁住两个 Python 进程。

## 4. 统一结果和事件

每个受理的采集运行产生一次逻辑终态事件。`event_id` 由 `run_id` 与事件类型确定。下面是第一页成功、第二页失败的示例。实际正文和长列表通过授权后的清单读取。

```json
{
  "schema_version": 1,
  "event_id": "collection.finished/0123456789abcdef0123456789abcdef",
  "type": "collection.finished",
  "metadata": {
    "run_id": "0123456789abcdef0123456789abcdef",
    "connector": "cls",
    "mode": "backfill",
    "phase": "manual",
    "status": "partial",
    "started_at": "2026-12-14T08:00:00Z",
    "finished_at": "2026-12-14T08:01:12Z",
    "requested": ["2026-12-12T00:00:00Z", "2026-12-14T00:00:00Z"],
    "covered": [["2026-12-12T00:00:00Z", "2026-12-13T00:00:00Z"]],
    "gaps": [["2026-12-13T00:00:00Z", "2026-12-14T00:00:00Z"]],
    "pages": 1,
    "created": 2,
    "reused": 1,
    "manifest": "runs/0123456789abcdef0123456789abcdef/pages",
    "error": {"code": "TimeoutError", "retryable": true}
  }
}
```

`manifest` 是按 `run_id` 查询已提交页的逻辑引用，不接受调用者拼接的系统路径。`created` 计首次提交的版本，包含修订。`reused` 计复用的版本。两者只统计已提交页。不可按时间表示的来源可用分区和位置摘要表达覆盖，禁止公开登录游标。

| `status` | 何时产生 | 交付规则 |
| --- | --- | --- |
| `succeeded` | 本次计划完成，有新版本 | 交付新增与修订引用 |
| `unchanged` | 计划完成，零新增 | 投递运行回执，默认不唤醒模型 |
| `partial` | 有已提交成果，但还存在失败或上游覆盖缺口 | 交付可用成果和缺口，重试只补未完成部分 |
| `failed` | 未形成有效提交且失败 | 交付脱敏错误、可重试标记 |
| `cancelled` | 已确认停止 | 交付已提交范围、剩余缺口，不回退进度 |

分页预算耗尽不等于历史完成。按 `requested / covered / gaps` 核对每批范围。`collection_get` 另返回 `delivery=pending / delivered / dead_letter`。投递失败指数退避，连续失败八次后进入 `dead_letter`，保留原事件 ID 待核对。重试回执不能改写业务终态。接收端持久化成功后才确认，崩溃窗口可能导致重复投递，接收方必须幂等。

## 5. 清理副本

`cleanup` 默认只预览，每批最多检查 100 条。未指定保留期时不选中任何副本。只有明确可重取、已过保留期、所有关联事件均已消费、且内容与存储版本一致的副本才允许删除。已修改的文件、额外文件和其他连接器的数据保持原样。

执行时先记录删除意图，在写锁内复核，只移除已确认的正文、元数据及空目录。中断的删除意图需在维护时单独核对。删除副本后保留已见版本键，普通采集不会重建已清理的旧版本。没有清理记录却缺失正文时，读取会报完整性错误。当前没有公开的恢复命令。
