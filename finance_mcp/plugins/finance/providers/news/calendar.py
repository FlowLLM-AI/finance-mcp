"""Parse NBS release times and FOMC meeting dates."""

import calendar
import re
from datetime import date, datetime

from lxml import html

from finance_mcp.core import http
from finance_mcp.core.dates import SHANGHAI
from finance_mcp.plugins.finance.resources.news.catalog import SOURCES


def schedule(source, key, title, stamp):
    return {
        "news_id": key,
        "title": title,
        "url": SOURCES[source]["url"],
        "scheduled_at": stamp.isoformat(),
        "time_precision": "minute" if isinstance(stamp, datetime) else "day",
        "kind": "schedule",
    }


def nbs_calendar(page):
    match = re.search(r"(\d{4})年国家统计局主要统计信息发布日程表", page.text_content())
    if not match:
        raise ValueError
    year = int(match[1])
    rows = page.xpath("//tr")
    for index, tr in enumerate(rows):
        cells = tr.xpath("./td")
        if len(cells) != 14 or not cells[0].text_content().strip().isdigit():
            continue
        title = cells[1].text_content().strip()
        # Empty months span both rows and have no corresponding time cell.
        times = iter(rows[index + 1].xpath("./td"))
        for month, cell in enumerate(cells[2:], 1):
            if cell.get("rowspan") == "2":
                continue
            time_cell = next(times, None)
            if time_cell is None:
                raise ValueError
            hour, minute = map(int, time_cell.text_content().strip().split(":"))
            # Footnote numbers can directly precede a second date in the same cell.
            for seq, day in enumerate(re.findall(r"(\d{1,2})/", cell.text_content())):
                stamp = datetime(year, month, int(day), hour, minute, tzinfo=SHANGHAI)
                yield schedule("nbs_calendar", f"{title}-{year}-{month}-{seq}", title, stamp)


def fomc_calendar(page):
    months = {name[:3]: i for i, name in enumerate(calendar.month_name) if i}
    for heading in page.xpath("//h4[contains(., 'FOMC Meetings')]"):
        year = int(heading.text_content().strip()[:4])
        panel = heading.getparent().getparent()
        for index, node in enumerate(panel.xpath(".//*[contains(@class,'fomc-meeting__month')]")):
            name = node.text_content().strip().split("/")[-1]
            value = node.getnext().text_content().strip()
            days = re.match(r"(\d+)(?:-(\d+))?", value)
            if not days or "notation vote" in value:
                continue
            # Record the decision day as a US calendar date, with no invented time.
            stamp = date(year, months[name[:3]], int(days[2] or days[1]))
            yield schedule("fomc_calendar", f"fomc-{year}-{index}", "FOMC meeting: final day", stamp)


async def download(source, url):
    raw = await http.request("GET", url, raw=True, follow_redirects=True)
    page = html.fromstring(raw.decode("utf-8-sig"))
    parse = nbs_calendar if source == "nbs_calendar" else fomc_calendar
    return list(parse(page))
