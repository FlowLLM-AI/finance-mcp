"""Official announcements, rolling RSS feeds and release calendars."""

import calendar
import re
from datetime import date, datetime
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit

import lxml.etree as etree
from lxml import html

from ..utils.http import ProviderError, request
from .cls import SHANGHAI, URL

SOURCES = {
    "cls": (URL, 5),
    "nbs": ("https://www.stats.gov.cn/sj/zxfb/rss.xml", 60),
    "fed": ("https://www.federalreserve.gov/feeds/press_monetary.xml", 10),
    "ecb": ("https://www.ecb.europa.eu/rss/press.html", 15),
    "hkma": ("https://api.hkma.gov.hk/public/press-releases?lang=sc", 30),
    "chinanews": ("https://www.chinanews.com.cn/rss/finance.xml", 10),
    "coindesk": ("https://www.coindesk.com/arc/outboundfeeds/rss/", 15),
    "nbs_calendar": ("https://www.stats.gov.cn/sj/fbrc/bnxxfb/", None),
    "fomc_calendar": ("https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm", None),
}


def article(key, title, url, published, summary=""):
    link = urlsplit(url)
    if link.scheme not in ("https", "http") or not link.hostname or not title.strip():
        raise ValueError
    return {
        "news_id": key or url,
        "title": title.strip(),
        "url": url,
        "content": summary.strip(),
        "published_at": published.isoformat(),
        "time_precision": "second" if isinstance(published, datetime) else "day",
    }


def rss(content):
    root = etree.fromstring(content, etree.XMLParser(resolve_entities=False, no_network=True))
    for item in root.findall("./channel/item"):
        stamp = item.findtext("pubDate", "").strip()
        if re.match(r"^\d{4}-", stamp):
            published = datetime.fromisoformat(stamp)
            if published.tzinfo is None:
                published = published.replace(tzinfo=SHANGHAI)
        else:
            published = parsedate_to_datetime(stamp)
        if published.utcoffset() is None:
            raise ValueError
        yield article(
            item.findtext("guid") or item.findtext("docId"),
            item.findtext("title", ""),
            item.findtext("link", "").strip(),
            published.astimezone(SHANGHAI),
            item.findtext("description", ""),
        )


def schedule(source, key, title, stamp):
    return {
        "news_id": key,
        "title": title,
        "url": SOURCES[source][0],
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


async def download(source):
    url, _ = SOURCES[source]
    try:
        if source == "hkma":
            data = await request("GET", url)
            if not data["header"]["success"]:
                raise ValueError
            rows = [
                article(r["link"], r["title"], r["link"], date.fromisoformat(r["date"]))
                for r in data["result"]["records"]
            ]
        else:
            raw = await request("GET", url, raw=True, follow_redirects=True)
            if source.endswith("_calendar"):
                page = html.fromstring(raw.decode("utf-8-sig"))
                rows = list(nbs_calendar(page) if source == "nbs_calendar" else fomc_calendar(page))
            else:
                rows = list(rss(raw))
        if not rows:
            raise ValueError
        return list({row["news_id"]: row for row in rows}.values())
    except (
        KeyError,
        TypeError,
        ValueError,
        AttributeError,
        IndexError,
        StopIteration,
        OverflowError,
        etree.LxmlError,
    ) as exc:
        raise ProviderError("invalid_news_feed") from exc
