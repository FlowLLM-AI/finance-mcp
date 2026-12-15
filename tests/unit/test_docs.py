"""Validate the bilingual documentation against the installed application."""

import json
import re
import subprocess
from pathlib import Path

import pytest
from flowllm.config import resource

from finance_mcp import FinanceMcpApp
from finance_mcp.builtin import COLLECTION, DEFAULT
from finance_mcp.data import RunEvent

ROOT = Path(__file__).parents[2]


def snippets(path, kind):
    return re.findall(rf"^```{kind}\n(.*?)^```", path.read_text(encoding="utf8"), re.M | re.S)


def test_guide_pairs_and_code_blocks():
    docs = ROOT / "docs"
    paths = {p.name for p in (docs / "en").glob("*.md")}
    assert paths == {p.name for p in (docs / "zh").glob("*.md")}
    for filename in paths:
        for lang, other in [("en", "zh"), ("zh", "en")]:
            text = (docs / lang / filename).read_text(encoding="utf8")
            assert f"](../{other}/{filename})" in text
    for path in [*ROOT.glob("README*.md"), *docs.glob("en/*.md"), *docs.glob("zh/*.md")]:
        for code in snippets(path, "sh"):
            subprocess.run(["sh", "-n"], input=code, text=True, check=True)
        for code in snippets(path, "python"):
            compile(code, str(path), "exec")
        for code in snippets(path, "json"):
            json.loads(code)


@pytest.mark.parametrize("lang", ["en", "zh"])
async def test_examples_match_catalog_and_query(lang, tmp_path):
    docs = ROOT / "docs" / lang
    readme = ROOT / ("README.md" if lang == "en" else "README_ZH.md")
    (catalog,) = snippets(docs / "quickstart.md", "json")
    assert snippets(readme, "json") == [catalog]
    (result,) = snippets(docs / "tools.md", "json")
    async with FinanceMcpApp(launch=tmp_path) as app:
        for example, args in [(catalog, {}), (result, {"connector": "daily"})]:
            expected = json.loads(example)
            response = await app.call(expected["metadata"]["job"], **args)
            assert response.success == expected["success"]
            assert response.answer == expected["answer"]
            assert expected["metadata"].items() <= response.metadata.items()
    (event,) = snippets(docs / "data.md", "json")
    doc = RunEvent.model_validate_json(event)
    assert doc.event_id == "collection.finished/" + doc.metadata.run_id


@pytest.mark.parametrize("lang", ["en", "zh"])
def test_documented_fields_match_request_models(lang):
    text = (ROOT / "docs" / lang / "tools.md").read_text(encoding="utf8")
    rows = re.findall(r"^\| `(\w+)` \| ([^|]+) \| ([^|]+) \|", text, re.M)
    declared = resource(DEFAULT)["jobs"] | resource(COLLECTION)["jobs"]
    assert {name for name, _, _ in rows} == {
        name for name, cfg in declared.items() if cfg.get("backend", "base") == "base"
    }
    app = FinanceMcpApp(presets=["collection"])
    for name, required, optional in rows:
        model = app.job_manager.jobs[name].model
        fields = model.model_fields
        for cell, mandatory in ((required, True), (optional, False)):
            assert set(re.findall(r"`(\w+)`", cell)) == {
                key for key, field in fields.items() if field.is_required() == mandatory
            }, name
