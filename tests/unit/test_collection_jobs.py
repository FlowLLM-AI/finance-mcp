import asyncio
from datetime import UTC, datetime, timedelta

from finance_mcp import FinanceMcpApp
from finance_mcp.components import connector
from finance_mcp.data import Page
from finance_mcp.providers import ProviderError

ARGS = {
    "connector": "cls",
    "mode": "backfill",
    "start": "2026-01-01",
    "end": "2026-01-03",
    "request_key": "batch",
}


async def test_embedded_concurrent_replay_and_recovery(tmp_path, monkeypatch):
    calls = []
    started = asyncio.Event()
    resume = asyncio.Event()

    async def query(api, **params):
        calls.append(params["start_date"])
        started.set()
        await resume.wait()
        return [{"datetime": params["start_date"], "content": "test"}]

    async with FinanceMcpApp(presets=["collection"], workspace_dir=str(tmp_path)) as app:
        assert app.daemon is None
        src = app.graph.items["connector", "cls"].source
        monkeypatch.setattr(src.connector.client, "query", query)
        first = asyncio.create_task(app.call("collect", **ARGS))
        await asyncio.wait_for(started.wait(), 2)
        duplicate = asyncio.create_task(app.call("collect", **ARGS))
        try:
            conflict = await app.call("collect", **{**ARGS, "end": "2026-01-04"})
            assert conflict.metadata["error"]["code"] == "request_conflict"
            recovery = app.job_manager.jobs["deliver_events"]
            assert (await app.job_manager.scheduled(recovery, "init")).success
            assert not (await app.call("inbox_list")).answer
        finally:
            resume.set()
        one, two = await asyncio.gather(first, duplicate)
        assert one.success
        assert two.success
        assert one.answer == two.answer
        assert one.answer["created"] == 2
        assert len(calls) == 2
        assert len((await app.call("inbox_list")).answer) == 1
        assert not (tmp_path / "daemon").exists()

    async with FinanceMcpApp(presets=["collection"], workspace_dir=str(tmp_path)) as app:
        replay = await app.call("collect", **ARGS)
        assert replay.answer == one.answer
        assert not (await app.call("collect", **ARGS, task_id="injected")).success


async def test_cron_backfill_in_batches_and_refresh_first(tmp_path, monkeypatch):
    now = datetime(2026, 1, 12, tzinfo=UTC)
    monkeypatch.setattr(connector, "utcnow", lambda: now)
    calls = []

    async def fetch(request):
        calls.append(request.window)
        return Page(complete_through=request.window[1])

    config = {"connector": {"cls": {"history_days": 4, "history_batch_days": 2}}}
    async with FinanceMcpApp(presets=["collection"], components=config, workspace_dir=str(tmp_path)) as app:
        src = app.graph.items["connector", "cls"].source
        monkeypatch.setattr(src.connector, "fetch", fetch)
        job = app.job_manager.jobs["cls_updates"]
        assert (await app.job_manager.scheduled(job, "init")).success
        assert len(calls) == 2
        assert calls[-1][1] == now
        assert (await app.job_manager.scheduled(job, "scheduled", now.isoformat())).success
        assert len(calls) == 5
        assert calls[2] == (now - timedelta(days=1), now)
        assert await src.history_window() is None
        assert (await app.job_manager.scheduled(job, "init")).success
        assert len(calls) == 5
        assert len((await app.call("inbox_list")).answer) == 3


async def test_failed_request_has_queryable_outcome(tmp_path, monkeypatch):
    async def failed(request):
        raise ProviderError("provider_busy")

    async with FinanceMcpApp(presets=["collection"], workspace_dir=str(tmp_path)) as app:
        src = app.graph.items["connector", "cls"].source
        monkeypatch.setattr(src.connector, "fetch", failed)
        response = await app.call("collect", **ARGS)
        assert not response.success
        assert response.metadata["error"]["code"] == "collection_failed"
        run = await app.call("collection_get", run_id=response.metadata["run_id"])
        assert run.answer["metadata"]["status"] == "failed"
        assert run.answer["metadata"]["error"]["code"] == "provider_busy"
        assert run.answer["delivery"] == "delivered"
