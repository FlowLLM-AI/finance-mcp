"""Audit the plugin boundary, externally available jobs and scheduler startup offline."""

import asyncio
from itertools import combinations
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from finance_mcp import FinanceMcpApp
from finance_mcp.core import http
from finance_mcp.plugins.news.components.cls import ClsNews
from finance_mcp.plugins.news.components.rolling import RollingNews
from finance_mcp.plugins.news.resources.catalog import SOURCES

PUBLIC = {
    "news": {"news_catalog", "news_read", "news_read_changes"},
    "market": {"market_catalog", "market_read", "market_coverage"},
    "tushare": {"tushare_catalog"},
}
TOTALS = {"news": (6, 2), "market": (10, 4), "tushare": (18, 13)}
BUILTIN = {"version", "help", "health_check"}


@pytest.mark.parametrize("selected", [items for n in range(4) for items in combinations(PUBLIC, n)])
async def test_independent_plugins_and_public_jobs(selected, tmp_path, monkeypatch):
    monkeypatch.setenv("FINANCE_MCP_TOKEN", "test-only")
    request = AsyncMock()
    monkeypatch.setattr(http, "request", request)
    plugins = ["finance-" + key for key in selected]
    args = {"plugins": plugins, "workspace": {"root": str(tmp_path / "workspace")}}
    cfg = FinanceMcpApp.plan(args, managed=True).config
    assert cfg.plugins == plugins
    assert not (tmp_path / "workspace").exists()
    public = {name for name, job in cfg.jobs.items() if job.enabled and job.expose}
    assert public == BUILTIN.union(*(PUBLIC[k] for k in selected))
    assert "build_skill" not in cfg.jobs
    for key in PUBLIC:
        jobs = [n for n in cfg.jobs if n.startswith(key + "_")]
        schedules = [n for n in cfg.schedules if n.startswith(key + "_")]
        assert (len(jobs), len(schedules)) == (TOTALS[key] if key in selected else (0, 0))
        assert (key in cfg.components) == (key in selected)
    async with FinanceMcpApp(**args) as app:
        assert set(app.plugins.loaded) == set(plugins)
        for key in PUBLIC:
            result = await app.call(key + "_catalog")
            assert result.success == (key in selected)
            if key in selected:
                assert result.answer
            else:
                assert not app.registry.backends(key)
    request.assert_not_awaited()


def test_default_selection_and_explicit_exposure():
    cfg = FinanceMcpApp.plan({}, managed=True).config
    assert cfg.plugins == ["finance-news", "finance-market", "finance-tushare"]
    assert {name for name, job in cfg.jobs.items() if job.expose} == BUILTIN.union(*PUBLIC.values())
    jobs = {"news_download": {"expose": True}}
    override = FinanceMcpApp.plan({"jobs": jobs}, managed=True).config
    assert {name for name, job in override.jobs.items() if job.expose} == BUILTIN.union(
        *PUBLIC.values(), {"news_download"}
    )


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
    exposed = BUILTIN.union(*PUBLIC.values())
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
    async with FinanceMcpApp(
        plugins=["finance-news"], language=language, workspace={"root": str(tmp_path)}
    ) as app:
        for name in PUBLIC["news"]:
            result = await app.call("help", name=name)
            assert result.success
            details = result.answer
            config = app.config.jobs[name]
            assert details["description"] == (
                config.description_zh if language == "zh" else config.description
            )
            assert details["name"] == name
            assert details["full_name"] == "finance-news." + name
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
async def test_news_schedules_with_shared_dependency(override, fetch_count, timers, tmp_path, monkeypatch):
    # A second installed plugin also requires the news feeds. It needs no backend of its own.
    root = tmp_path / "site"
    info = root / "brief-1.0.dist-info"
    info.mkdir(parents=True)
    (info / "METADATA").write_text("Metadata-Version: 2.1\nName: brief\nVersion: 1.0\n")
    (info / "entry_points.txt").write_text("[finance_mcp.plugins]\nbrief = brief\n")
    plugin = root / "brief"
    plugin.mkdir()
    (plugin / "plugin.yaml").write_text("requires:\n  - finance-news\n")
    monkeypatch.syspath_prepend(str(root))
    fetched = []

    async def fetch(self, window):
        fetched.append(self.name)
        return [{"news_id": self.name, "published_at": window.end.isoformat()}]

    for backend in (ClsNews, RollingNews):
        monkeypatch.setattr(backend, "fetch", fetch)
    jobs = ("news_poll_cron", "news_calendar_cron")
    app = FinanceMcpApp(
        workspace={"root": str(tmp_path / "workspace")},
        plugins=["brief", "finance-news"],
        scheduler=True,
        schedules=dict.fromkeys(jobs, override),
    )
    assert not fetched
    async with app:
        assert list(app.plugins.loaded) == ["finance-news", "brief"]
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
