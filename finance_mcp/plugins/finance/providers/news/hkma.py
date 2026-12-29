"""Hong Kong Monetary Authority press releases."""

from datetime import date

from finance_mcp.core import http

from .rss import article


async def download(source, url):
    data = await http.request("GET", url)
    if not data["header"]["success"]:
        raise ValueError
    return [
        article(row["link"], row["title"], row["link"], date.fromisoformat(row["date"]))
        for row in data["result"]["records"]
    ]
