# 在 ReMe 中复用数据层

[English](../en/reme.md)

[数据协议](data.md) · [存储布局](layout.md) · [来源规则](sources.md)

这是宿主对接示例。Finance MCP 提供可复用的数据协议。下方的 ReMe 存储、进度记录和队列适配器由宿主实现。

## 1. 替换三个接口

| 接口 | 独立应用 | 嵌入宿主 |
| --- | --- | --- |
| `StorageOp` | 校验并保存本地副本 | 在宿主授权范围内进行文件操作 |
| `RunStore` | 按页提交的本地日志和可重建索引 | 宿主管理的私有进度和回执 |
| `EventHook` | 持久化到收件箱 | 投递到按事件 ID 去重的队列 |

```python
async def collect_in_reme(connector, request, fs, scope, private_state, context_queue, log):
    ports = Ports(
        storage_op=ReMeStorageOp(fs, scope=scope, instance=request.connector),
        run_store=ReMeRunStore(private_state, instance=request.connector),
        event_hook=ContextAgentHook(context_queue),
        logger=log,
    )
    return await connector.collect(request, ports=ports)
```

## 2. 保存和恢复

区分来源标识、来源修订和本地存储版本。页引用和进度必须一起提交。重启时从已提交的覆盖区间恢复。进程状态、数据覆盖、事件投递、消费确认分别记录。

## 3. 权限与调度

存储适配器只能使用宿主授权的路径，来源不能指定本地写入位置。将凭据、分页令牌、索引和回执放在私有区域。宿主与独立应用只能由一方调度同一个连接器。

## 4. 事件投递

```python
class ContextAgentHook:
    def __init__(self, queue):
        self.queue = queue

    async def deliver(self, event):
        return await self.queue.put_once(key=event.event_id, payload=event)
```

队列持久化完成或确认已经接收相同事件后，再返回回执。不要等待一次模型推理结束才确认投递。

## 5. 会话监听

宿主负责发现有权限读取的会话，按会话分页，只提交已完成的轮次。例如会话 A 的第七轮已完成，会话 B 的第三轮仍在生成，则先提交 A7。B3 写入副本后若尚未提交就中断，重启后复用正文并补交该页。

## 6. 日志

由宿主注入日志对象。退出嵌入应用后，宿主仍应能正常记录日志。跨进程用请求 ID 关联操作。
