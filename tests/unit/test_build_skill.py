from pathlib import Path

from flowllm.config import read_config, resource

from finance_mcp.app import FinanceMcpApp
from finance_mcp.builtin import COLLECTION, DEFAULT


def test_english_presets_and_chinese_job_descriptions():
    defaults = resource(DEFAULT)
    jobs = defaults["jobs"] | resource(COLLECTION)["jobs"]
    assert all(job["description"] and "description_zh" not in job for job in jobs.values())
    assert set(defaults["skill"]["templates"]["$version"]) == {"en"}
    assert set(resource(FinanceMcpApp.spec.skill_locales["zh"])["jobs"]) == jobs.keys()


async def test_collection_skill_uses_app_config(tmp_path):
    settings = read_config(Path(__file__).parents[2] / "examples/manual.yaml")
    async with FinanceMcpApp(launch=tmp_path, skill={"language": "zh"}, **settings) as app:
        result = await app.call("build_skill")
        assert result.success
        assert result.metadata["version"] == app.spec.version
        doc = result.answer
        assert "先用 `finance-mcp data_notes`" in doc
        mcp = doc.split("## MCP 接入")[1]
        assert "`data_read`" in mcp
        assert "列出指定连接器已提交的数据版本。" in doc
        assert "增量更新或回补历史数据" in doc
        assert "查看应用版本。" in doc
        for key in ("connector", "source_id", "revision"):
            assert f"| `{key}` | string | 是 | — |" in doc
        assert "| `limit` | integer | 否 | `50` |" in doc
        assert '`{"connector": "daily", "limit": 10}`' in mcp
        assert "`collect`" in mcp
        assert "需要授权" in doc
        assert "deliver_events" not in doc
        assert "Python SDK" not in doc
        assert "cls_updates" not in doc
        assert "TUSHARE_API_TOKEN" not in doc
        assert "POST /" not in doc
        english = (await app.call("build_skill", language="en")).answer
        assert "Start with `finance-mcp data_notes`" in english
        assert "List committed financial resource versions" in english
        assert "数据" not in english


async def test_default_guide_covers_only_published_commands_and_local_build(tmp_path):
    async with FinanceMcpApp(launch=tmp_path) as app:
        result = await app.call("build_skill")
        assert result.success
        assert result.metadata["jobs"] == 8
        assert "finance-mcp data_list connector=daily limit=10" in result.answer
        assert "finance-mcp build skill language=en" in result.answer
        assert "finance-mcp cleanup" not in result.answer
        assert "finance-mcp inbox_list" not in result.answer
        assert "finance-mcp collection_get" not in result.answer
        assert "finance-mcp data_read" in result.answer
        assert "finance-mcp data_notes" in result.answer
        assert not list(tmp_path.iterdir())
