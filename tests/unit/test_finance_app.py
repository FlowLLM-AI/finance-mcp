"""Exercise the public jobs with synthetic data and the deployed permission model."""

from datetime import datetime
from pathlib import Path
from unittest.mock import AsyncMock

import httpx
import pytest
from flowllm.config import read_config
from flowllm.core import Caller
from flowllm.services import HttpService
from flowllm.services.cli import cli

from finance_mcp import FinanceMcpApp
from finance_mcp.providers import ProviderError, Tushare, tushare

EXAMPLES = Path(__file__).parents[2] / "examples"


async def test_local_cli_starts_dynamic_connectors(tmp_path):
    workspace = f"workspace_dir={tmp_path}"
    notes = await cli(FinanceMcpApp, ["start", "job=data_notes", workspace])
    assert isinstance(notes, dict)
    assert [row["connector"] for row in notes["answer"]] == ["cls", "daily", "gold", "btc"]
    listing = await cli(FinanceMcpApp, ["start", "job=data_list", "connector=daily", workspace])
    assert isinstance(listing, dict)
    assert listing["success"]
    assert listing["answer"]["items"] == []


async def test_notes_stop_after_the_first_matching_source(tmp_path):
    async with FinanceMcpApp(launch=tmp_path, lazy_components=True) as app:
        notes = await app.call("data_notes", provider="tushare")
        assert notes.success
        assert notes.answer
        assert [name for kind, name in app.graph.items if kind == "connector"] == ["cls"]
        missing = await app.call("data_list", connector="missing")
        assert missing.metadata["error"]["code"] == "not_found"


async def test_lazy_connectors_obey_scope_before_startup(tmp_path):
    reader = Caller("reader", {job: {"targets": ["daily"]} for job in ("data_list", "data_notes")})
    async with FinanceMcpApp(launch=tmp_path, lazy_components=True, scope=reader) as app:
        denied = await app.call("data_list", connector="btc")
        assert denied.metadata["error"]["code"] == "not_found"
        assert not app.graph.items
        notes = await app.call("data_notes")
        assert [row["connector"] for row in notes.answer] == ["daily"]
        assert [name for kind, name in app.graph.items if kind == "connector"] == ["daily"]


async def test_backfill_filter_and_inbox_follow_caller(tmp_path, monkeypatch):
    jobs = ("collect", "collection_get", "inbox_list", "inbox_ack", "data_list")
    rules = {name: {"targets": ["cls"]} for name in jobs}
    first = Caller("first", rules)
    second = Caller("second", rules)
    async with FinanceMcpApp(presets=["collection"], launch=tmp_path) as app:
        client = app.graph.items["connector", "cls"].source.connector.client
        monkeypatch.setattr(client, "query", AsyncMock(return_value=[]))
        call = app.job_manager.call
        args = {
            "connector": "cls",
            "mode": "backfill",
            "start": "2026-01-01",
            "end": "2026-01-04",
            "request_key": "a",
        }
        result = await call("collect", args, first)
        assert result.success
        run = result.answer["run_id"]
        requested = {"connector": "cls", "start": "2026-01-02", "end": "2026-01-03"}
        listing = (await call("data_list", requested, first)).answer
        assert listing["items"] == []
        assert listing["covered"]["incremental"] == []
        (interval,) = listing["covered"]["backfill"]
        assert [datetime.fromisoformat(t).timestamp() for t in interval] == [
            datetime.fromisoformat(requested[k] + "T00:00:00+08:00").timestamp() for k in ("start", "end")
        ]
        event = {"event_id": f"collection.finished/{run}"}
        assert not (await call("collection_get", {"run_id": run}, second)).success
        assert (await call("inbox_list", {}, second)).answer == []
        assert not (await call("inbox_ack", event, second)).success
        assert len((await call("inbox_list", {}, first)).answer) == 1
        assert (await call("inbox_ack", event, first)).success
        assert (await call("inbox_list", {}, first)).answer == []


async def test_reader_example_limits_sources_and_commands(tmp_path, monkeypatch):
    monkeypatch.delenv("FLOWLLM_TOKEN", raising=False)
    monkeypatch.setenv("FINANCE_READER_TOKEN", "example-only")
    async with FinanceMcpApp(launch=tmp_path, **read_config(EXAMPLES / "reader.yaml")) as app:
        transport = httpx.ASGITransport(app=HttpService(app).api)
        async with httpx.AsyncClient(transport=transport, base_url="http://local") as client:
            assert (await client.post("/data_notes")).status_code == 401
            client.headers["Authorization"] = "Bearer example-only"
            listing = (await client.post("/data_notes")).json()
            assert [row["connector"] for row in listing["answer"]] == ["daily"]
            assert (await client.post("/data_list", json={"connector": "daily"})).is_success
            assert (await client.post("/data_list", json={"connector": "btc"})).status_code == 404
            assert (await client.post("/dashscope_search", json={"query": "example"})).status_code == 404


@pytest.mark.parametrize("filename", ["reader", "manual", "scheduled"])
def test_examples_match_published_jobs(filename):
    _, config, _ = FinanceMcpApp.plan(read_config(EXAMPLES / f"{filename}.yaml"), managed=True)
    assert config.jobs["data_notes"].enable_serve
    if filename == "reader":
        assert "collect" not in config.jobs
    else:
        assert config.jobs["collect"].enable_serve == (filename == "manual")
        assert config.jobs["cls_updates"].enabled == (filename == "scheduled")


@pytest.mark.parametrize(
    "invalid",
    [
        None,
        {"code": 0, "data": {"fields": ["id", "id"], "items": []}},
        {"code": 0, "data": {"fields": ["id"], "items": [[]]}},
        {"code": "unexpected"},
    ],
)
async def test_malformed_provider_payload_never_counts_as_coverage(monkeypatch, invalid):
    monkeypatch.setenv("TUSHARE_API_TOKEN", "synthetic")
    monkeypatch.setattr(tushare, "request", AsyncMock(return_value=invalid))
    with pytest.raises(ProviderError, match="invalid_provider_response"):
        await Tushare().query("news")


async def test_invalid_requests_fail_before_access(tmp_path):
    async with FinanceMcpApp(launch=tmp_path, presets=["collection"]) as app:
        for job, args in (
            ("data_read", {"connector": "cls", "source_id": " ", "revision": "a"}),
            ("data_list", {"connector": "daily", "end": ""}),
            ("collect", {"connector": "daily", "request_key": " "}),
            ("collect", {"connector": "daily", "request_key": "foo", "start": "", "end": ""}),
        ):
            assert (await app.call(job, **args)).metadata["error"]["code"] == "invalid_request"
