from .components import (
    ConnectorComponent,
    DashscopeSearch,
    HookFactory,
    JournalFactory,
    Provider,
    StorageFactory,
)
from .steps import (
    CleanupStep,
    CollectionGetStep,
    CollectStep,
    DataListStep,
    DataReadStep,
    DeliverEventsStep,
    InboxAckStep,
    InboxListStep,
    NotesStep,
    RecoverRunsStep,
    WebSearchStep,
)


def register(registry):
    registry.register("storage_op", "local", StorageFactory)
    registry.register("run_store", "journal", JournalFactory)
    registry.register("event_hook", "inbox", HookFactory)
    registry.register("search", "dashscope", DashscopeSearch)
    for name in ("tushare", "binance"):
        registry.register("provider", name, Provider)
    for name in ("tushare_daily", "cls_news", "market_bars"):
        registry.register("connector", name, ConnectorComponent)
    for name, cls in {
        "web_search": WebSearchStep,
        "data_list": DataListStep,
        "data_read": DataReadStep,
        "data_notes": NotesStep,
        "collect": CollectStep,
        "collection_get": CollectionGetStep,
        "cleanup": CleanupStep,
        "recover_runs": RecoverRunsStep,
        "deliver_events": DeliverEventsStep,
        "inbox_list": InboxListStep,
        "inbox_ack": InboxAckStep,
    }.items():
        registry.register("step", name + "_step", cls)
