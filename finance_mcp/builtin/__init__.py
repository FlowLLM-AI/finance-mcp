"""Packaged Finance MCP instructions for embedded agents."""

from importlib.resources import files

__all__ = ["load_skill"]


def load_skill(language: str = "en") -> str:
    """Return the bundled Markdown body without installation front matter."""
    locale = language.strip().lower().replace("_", "-").partition("-")[0]
    if locale not in {"en", "zh"}:
        raise ValueError("Expected an English or Chinese locale")
    directory = "finance-mcp_zh" if locale == "zh" else "finance-mcp"
    path = files("finance_mcp").joinpath("builtin", "skills", directory, "SKILL.md")
    return path.read_text(encoding="utf-8").split("\n---\n", 1)[1].strip()
