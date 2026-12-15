"""Build a connector and its storage and delivery ports for each configured source."""

import json
from datetime import datetime, timedelta

from flowllm import BaseComponent, FlowError

from ..connectors import ClsNewsConnector, MarketBarsConnector, TushareDailyConnector
from ..connectors.cls_news import SHANGHAI
from ..data import CollectRequest, Ports, content_revision
from ..data.checkpoint import gaps
from ..data.models import utcnow
from ..providers import Binance, Tushare
from .inbox import InboxHook
from .journal import JournalRunStore
from .storage import LocalStorageOp, read


def parse_date(value):
    t = datetime.fromisoformat(value)
    if not t.tzinfo:
        t = t.replace(tzinfo=SHANGHAI)
    return t.astimezone(SHANGHAI)


class Provider(BaseComponent):
    component_type = "provider"

    def build(self):
        return {"tushare": Tushare, "binance": Binance}[self.backend](**self.settings)


class StorageFactory(BaseComponent):
    component_type = "storage_op"

    def build(self, name):
        assert self.app is not None
        return LocalStorageOp(self.app.paths.workspace, name)


class JournalFactory(BaseComponent):
    component_type = "run_store"

    def build(self, name):
        assert self.app is not None
        return JournalRunStore(self.app.paths.workspace, name)


class HookFactory(BaseComponent):
    component_type = "event_hook"

    def build(self, name):
        assert self.app is not None
        return InboxHook(self.app.paths.workspace)


class ConnectorComponent(BaseComponent):
    component_type = "connector"

    def __init__(
        self, *, provider, dataset, storage_op="local", run_store="local", event_hook="inbox", **kwargs
    ):
        super().__init__(**kwargs)
        self.provider = self.bind(provider, Provider)
        self.dataset = dataset
        self.storage_op = self.bind(storage_op, StorageFactory)
        self.run_store = self.bind(run_store, JournalFactory)
        self.event_hook = self.bind(event_hook, HookFactory)

    async def _start(self):
        assert self.app is not None
        ports = Ports(
            self.storage_op.build(self.name),
            self.run_store.build(self.name),
            self.event_hook.build(self.name),
            self.app.logger,
        )
        self.source = Source(
            self.name,
            self.backend,
            self.provider,
            self.dataset,
            self.settings,
            ports,
        )


class Source:
    def __init__(self, name, backend, provider, dataset, settings, ports):
        self.name = name
        self.backend = backend
        self.settings = settings
        self.notes = {"provider": provider.backend, "dataset": dataset}
        client = provider.build()
        if backend == "cls_news":
            self.connector = ClsNewsConnector(name, client)
        elif backend == "tushare_daily":
            self.connector = TushareDailyConnector(name, client, dataset)
        elif backend == "market_bars":
            self.connector = MarketBarsConnector(name, client, settings.get("symbol", "BTCUSDT"))
        else:
            raise ValueError("unknown source")
        self.connector.replayable = settings.get("replayable") is True
        self.stream = content_revision(
            json.dumps(
                [self.notes, settings.get("symbol"), provider.name, settings.get("namespace")], sort_keys=True
            )
        )
        self.ports = ports
        self.store = ports.run_store
        self.storage = ports.storage_op
        self.hook = ports.event_hook

    def can_access_run(self, caller, run_id):
        start = read(self.store.path(run_id, "start"))
        return start is not None and (caller.rules is None or start["subject"] == caller.subject)

    def boundary(self, t):
        if self.backend == "tushare_daily":
            return t.astimezone(SHANGHAI).replace(hour=0, minute=0, second=0, microsecond=0)
        if self.backend == "market_bars":
            return t.replace(minute=0, second=0, microsecond=0)
        return t.replace(microsecond=0)

    def latest(self):
        return self.boundary(utcnow() - timedelta(minutes=self.settings.get("delay_minutes", 0)))

    async def history_window(self, end=None):
        end = end or self.latest()
        start = end - timedelta(days=self.settings.get("history_days", 1))
        history = await self.store.load(self.stream + "/backfill")
        live = await self.store.load(self.stream + "/incremental")
        missing = gaps((start, end), [*history.covered, *live.covered])
        if not missing:
            return None
        left, right = missing[-1]
        batch = timedelta(days=self.settings.get("history_batch_days", 7))
        return max(left, right - batch), right

    async def plan(self, args, run_id, phase):
        end = self.latest()
        if args.start:
            start, end = parse_date(args.start), parse_date(args.end)
            if (start, end) != (self.boundary(start), self.boundary(end)):
                raise ValueError("unaligned interval")
        elif args.mode == "backfill":
            start = end - timedelta(days=args.days)
        else:
            state = await self.store.load(self.stream + "/incremental")
            start = state.anchor or end - timedelta(days=1)
            if state.anchor:
                start = self.boundary(start - timedelta(minutes=self.settings.get("overlap_minutes", 120)))
        return CollectRequest(
            run_id=run_id,
            connector=self.name,
            mode=args.mode,
            phase=phase,
            start=start,
            end=end,
            stream=self.stream,
            rescan=args.rescan,
        )


def source(ctx, name):
    component = ctx.app.graph.items.get(("connector", name))
    if not component or not ctx.caller.allows(ctx.execution["job"], target=name):
        raise FlowError("not_found")
    return component.source


def sources(ctx):
    return [
        obj.source
        for (kind, name), obj in ctx.app.graph.items.items()
        if kind == "connector" and ctx.caller.allows(ctx.execution["job"], target=name)
    ]
