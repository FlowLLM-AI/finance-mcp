"""Audit the plugin boundary, externally available jobs and scheduler startup offline."""

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from finance_mcp import FinanceMcpApp
from finance_mcp.core import http
from finance_mcp.plugins.finance.components.news import ClsNews, RollingNews
from finance_mcp.plugins.finance.resources.news.catalog import SOURCES

BUILTIN = {"version", "help", "health_check"}
PUBLIC = BUILTIN | {
    "news_catalog",
    "news_read",
    "news_read_changes",
    "market_catalog",
    "market_read",
    "market_coverage",
    "tushare_catalog",
}
TOTALS = {"news": (6, 2), "market": (10, 4), "tushare": (18, 13)}


async def test_finance_plugin_loads_as_a_unit(tmp_path, monkeypatch):
    request = AsyncMock()
    monkeypatch.setattr(http, "request", request)
    workspace = {"root": str(tmp_path / "workspace")}
    plan = FinanceMcpApp.plan({"workspace": workspace}, managed=True)
    assert plan.config.plugins == ["finance"]
    assert set(plan.mcp_tools) == PUBLIC
    assert not (tmp_path / "workspace").exists()
    async with FinanceMcpApp(workspace=workspace) as app:
        for kind, counts in TOTALS.items():
            jobs = sum(name.startswith(kind + "_") for name in app.config.jobs)
            timers = sum(name.startswith(kind + "_") for name in app.config.schedules)
            assert (jobs, timers) == counts
            assert (await app.call(kind + "_catalog")).answer
    request.assert_not_awaited()


def test_system_only_plan():
    plan = FinanceMcpApp.plan({"plugins": []}, managed=True)
    assert not plan.plugins.loaded
    assert not plan.config.schedules
    assert set(plan.mcp_tools) == BUILTIN
    for kind in TOTALS:
        assert kind not in plan.config.components
        assert not plan.registry.backends(kind)


def test_default_schedules_and_explicit_exposure():
    cfg = FinanceMcpApp.plan({}, managed=True).config
    for timer in cfg.schedules.values():
        assert timer.enabled
        assert cfg.jobs[timer.job].enabled
        assert not cfg.jobs[timer.job].expose
        assert timer.timezone == "Asia/Shanghai"
        if timer.job.startswith(("market_", "news_")):
            assert timer.on_start
        if isinstance(timer.on_start, str):
            assert cfg.jobs[timer.on_start].enabled
            assert not cfg.jobs[timer.on_start].expose
    jobs = {"news_download": {"expose": True}}
    override = FinanceMcpApp.plan({"jobs": jobs}, managed=True).config
    assert {name for name, job in override.jobs.items() if job.expose} == PUBLIC | {"news_download"}


@pytest.mark.parametrize("example", ["docs/examples/operations.yaml", "scripts/deploy/config.example.yaml"])
def test_service_examples_expose_only_intended_jobs(example, tmp_path, monkeypatch):
    path = Path(__file__).resolve().parents[1] / example
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("FINANCE_MCP_TOKEN", "test-only")
    default = FinanceMcpApp.plan({}, managed=True).config
    plan = FinanceMcpApp.plan({"config": str(path)}, managed=True)
    cfg = plan.config
    assert cfg.plugins == default.plugins
    assert cfg.schedules == default.schedules
    assert cfg.service.token_env == "FINANCE_MCP_TOKEN"
    assert (cfg.service.host, cfg.service.port) == ("127.0.0.1", 8080)
    assert cfg.workspace.root is not None
    exposed = PUBLIC.copy()
    if path.name == "operations.yaml":
        exposed.update(
            {
                "news_download",
                "market_download",
                "market_realtime",
                "tushare_download",
                "tushare_read",
                "tushare_coverage",
                "tushare_realtime",
            }
        )
    else:
        assert Path(cfg.workspace.root) == tmp_path / "workspace"
        assert cfg.workspace.resource_dir == "resource"
    assert {name for name, job in cfg.jobs.items() if job.enabled and job.expose} == exposed
    assert set(plan.mcp_tools) == exposed
    assert not Path(cfg.workspace.root).exists()


@pytest.mark.parametrize("language", ["en", "zh"])
async def test_localized_help_matches_both_news_models(language, tmp_path):
    async with FinanceMcpApp(language=language, workspace={"root": str(tmp_path)}) as app:
        for name in ("news_catalog", "news_read", "news_read_changes"):
            result = await app.call("help", name=name)
            assert result.success
            details = result.answer
            config = app.config.jobs[name]
            assert details["description"] == (
                config.description_zh if language == "zh" else config.description
            )
            assert details["name"] == name
            assert details["full_name"] == "finance." + name
            schema = details["parameters"]
            if name == "news_read_changes":
                assert len(schema["anyOf"]) == 2
                models = schema["$defs"].values()
                assert {tuple(m["required"]) for m in models} == {
                    ("source", "consumer"),
                    ("source", "cursor"),
                }
                assert all(m["additionalProperties"] is False for m in models)
                assert all(m["properties"]["limit"]["default"] == 50 for m in models)
            elif name == "news_read":
                fields = schema["properties"]
                assert {"scheduled_day", "days", "start", "end", "as_of"} <= fields.keys()
                assert not {"consumer", "cursor"} & fields.keys()
                assert ("时区" in fields["as_of"]["description"]) == (language == "zh")


@pytest.mark.parametrize(
    ("override", "fetch_count", "timers"),
    [({}, 9, 2), ({"on_start": False}, 0, 2), ({"enabled": False}, 0, 0)],
)
async def test_news_startup_and_scheduled_polling(
    override, fetch_count, timers, tmp_path, monkeypatch, disabled_schedules
):
    fetched = []

    async def fetch(self, window):
        fetched.append(self.name)
        return [{"news_id": self.name, "published_at": window.end.isoformat()}]

    for backend in (ClsNews, RollingNews):
        monkeypatch.setattr(backend, "fetch", fetch)
    jobs = ("news_poll_cron", "news_calendar_cron")
    app = FinanceMcpApp(
        workspace={"root": str(tmp_path / "workspace")},
        scheduler=True,
        schedules=disabled_schedules | dict.fromkeys(jobs, override),
    )
    assert not fetched
    async with app:
        active = [t for t in app.schedules.timers.values() if t.loop is not None]
        assert len(active) == timers
        for _ in range(500):
            if all(t.next_run is not None for t in active):
                break
            await asyncio.sleep(0.01)
        else:
            pytest.fail("Scheduled collection did not finish startup")
        assert len(fetched) == fetch_count
        if fetch_count:
            assert set(fetched) == set(SOURCES)
        else:
            result = await app.call("news_download", sources=["fed"])
            assert result.success
            assert fetched == ["fed"]
        saved = await app.call("news_read", source="fed")
        assert saved.answer["items"][0]["news_id"] == "fed"
