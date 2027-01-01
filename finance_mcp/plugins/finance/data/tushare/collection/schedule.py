"""Translate Shanghai cron candidates into market-local data partitions."""

import asyncio
from calendar import monthrange
from datetime import datetime, timedelta
from functools import lru_cache
from zoneinfo import ZoneInfo

from finance_mcp.core.dates import SHANGHAI
from finance_mcp.plugins.finance.resources.tushare.api import API_REGISTRY

NEW_YORK = ZoneInfo("America/New_York")
PREOPEN = {"adj_factor", "stk_limit", "stk_premarket", "stock_st", "suspend_d"}


def calendar(store, name="trade_cal"):
    frame = store.snapshot([name]).table(name)
    if "exchange" in frame and name == "trade_cal":
        import polars as pl

        frame = frame.filter(pl.col("exchange") == "SSE")
    days = {}
    for day, opened in frame.select("cal_date", "is_open").iter_rows():
        if str(opened) not in {"0", "1"} or str(day) in days:
            raise ValueError(f"Ambiguous {name} entry for {day}")
        days[str(day)] = bool(int(opened))
    return days


def trading_days(days, end, count):
    result = []
    while len(result) < count:
        day = end.strftime("%Y%m%d")
        if days[day]:
            result.append(day)
        end -= timedelta(days=1)
    return result


def month_end(days, end):
    last = end.replace(day=monthrange(end.year, end.month)[1])
    session = trading_days(days, last, 1)[0]
    if session > end.strftime("%Y%m%d"):
        session = trading_days(days, end.replace(day=1) - timedelta(days=1), 1)[0]
    return session


@lru_cache(maxsize=16)
def us_hours(day):
    import exchange_calendars as xcals

    close = xcals.get_calendar("XNYS").session_close(day.strftime("%Y-%m-%d"))
    regular = day.replace(tzinfo=NEW_YORK, hour=16, minute=0, second=0, microsecond=0)
    return close.to_pydatetime().astimezone(SHANGHAI), regular.astimezone(SHANGHAI) + timedelta(hours=6)


def scheduled_days(store, window, now, count):
    """Return most recent first. A missing calendar entry must never imply a holiday."""
    today = now.strftime("%Y%m%d")
    at = now.hour * 100 + now.minute
    if window == "margin":
        if at not in (835, 905):
            return []
        local = calendar(store)
        return trading_days(local, now - timedelta(days=1), 1) if local[today] else []
    if window == "open" and not 900 <= at <= 929:
        return []
    if window == "us_financial":
        return [(now - timedelta(days=1)).strftime("%Y%m%d")]
    if window == "hk_financial":
        return [today] if at == 2200 else []
    if window == "us_open":
        opened = now.replace(tzinfo=NEW_YORK, hour=9, minute=30).astimezone(SHANGHAI)
        return [today] if opened.hour - 3 <= now.hour <= opened.hour else []
    if window == "reference" and now.minute == 0:
        return [today]
    if window == "hk_open" and now.hour < 9:
        return [today] if now.minute == 25 else []
    if window == "hk_close":
        hk = calendar(store, "hk_tradecal")
        return trading_days(hk, now, count) if hk[today] else []
    if window == "global" and at not in (1000, 1200, 1400):
        return [today]
    if window == "us_close":
        if (now.minute != 0 and at != 1510) or at == 1500:
            return []
        end = now - timedelta(days=1)
        us = calendar(store, "us_tradecal")
        if not us[end.strftime("%Y%m%d")]:
            return []
        start, stop = us_hours(end)
        if at == 1510:
            if not calendar(store)[today]:
                return []
        elif (
            now < start
            or now.replace(second=0, microsecond=0) > stop
            or (at > 900 and calendar(store)[today])
        ):
            return []
        return trading_days(us, end, count)
    local = calendar(store)
    opened = local[today]
    if window == "global":
        return [] if opened else [today]
    if window == "hk_open":
        return [today] if at == (915 if opened else 925) else []
    if window == "reference":
        return [today] if at == (910 if opened else 926) else []
    if window in ("open", "close"):
        return trading_days(local, now, count) if opened else []
    raise ValueError(f"Unknown collection window {window}")


def publication_retry(store, name, window, day, now):
    """Next scheduled check for a late first publication. Never delay a worker."""
    today = now.strftime("%Y%m%d")
    at = now.hour * 100 + now.minute
    if name == "adj_factor" and window == "open" and day == today and 900 <= at < 925:
        return now + timedelta(minutes=5)
    if name in {"etf_share_size", "margin_detail"} and window == "close":
        if day == today and now.hour < 22:
            return now + timedelta(hours=1)
        days = calendar(store)
        if day == today or (at == 1600 and not days[today]):
            tomorrow = now + timedelta(days=1)
            opened = days.get(tomorrow.strftime("%Y%m%d"))
            if opened is not None:
                morning = (9, 15) if name == "etf_share_size" else (8, 35)
                hour, minute = morning if opened else (16, 0)
                return tomorrow.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if name == "etf_share_size" and window == "open" and at == 915:
        return now.replace(hour=16, minute=0)
    if name == "us_daily" and window == "us_close" and day == (now - timedelta(days=1)).strftime("%Y%m%d"):
        if at >= 1510:
            return None
        if calendar(store)[today]:
            return now + timedelta(hours=1) if at < 900 else now.replace(hour=15, minute=10)
        _, stop = us_hours(now - timedelta(days=1))
        if now.hour < stop.hour:
            return now + timedelta(hours=1)
    return None


def protected(now, endpoint, params):
    minute = now.hour * 60 + now.minute
    if not 560 <= minute < 910:
        return False
    if params.get("trade_date") == now.strftime("%Y%m%d"):
        if minute < 566 and endpoint in PREOPEN:
            return False
        if 566 <= minute < 570 and endpoint == "stk_auction":
            return False
    return True


async def guard(store, endpoint, params):
    now = datetime.now(SHANGHAI)
    if (
        protected(now, endpoint, params)
        and (await asyncio.to_thread(calendar, store))[now.strftime("%Y%m%d")]
    ):
        resume = now.replace(hour=15, minute=10, second=0, microsecond=0)
        await asyncio.sleep((resume - now).total_seconds())


def plan(store, datasets, now, *, window, day, count, params):
    """Yield requests lazily so later entries see prior calendar and roster updates."""
    end = datetime.strptime(day, "%Y%m%d") if day else now
    if window == "open":
        for day in scheduled_days(store, "open", now, count):
            for name in datasets:
                if name not in {"margin_detail", "etf_share_size"}:
                    yield name, day, params
        if "etf_share_size" in datasets and (now.hour, now.minute) == (9, 15):
            for day in scheduled_days(store, "open", now, 2)[1:]:
                if not store.info("etf_share_size", day):
                    yield "etf_share_size", day, params
        if "margin_detail" in datasets:
            for day in scheduled_days(store, "margin", now, 1):
                yield "margin_detail", day, params
        return
    if window:
        days = scheduled_days(store, window, now, count)
        # Closed mainland sessions still receive late data. Probe only missing
        # tables once at 16:00, never the whole seven-session refresh window.
        if window == "close" and not days and (now.hour, now.minute) == (16, 0):
            for name in ("margin_detail", "etf_share_size"):
                if name not in datasets:
                    continue
                previous = trading_days(calendar(store), now, 1)[0]
                if not store.info(name, previous) and not store.file(name, previous).exists():
                    yield name, previous, params
    else:
        days = [(end - timedelta(days=i)).strftime("%Y%m%d") for i in range(count)]
    for i, day in enumerate(days):
        for name in datasets:
            spec = API_REGISTRY.get(name)
            if not spec:
                yield name, day, params
                continue
            if i and spec.mode in ("static", "financial"):
                continue
            if window == "reference" and name == "index_weight":
                yield name, month_end(calendar(store), end), {}
            elif window == "reference" and name in ("sw_daily", "fina_indicator_vip"):
                for j in range(7):
                    yield name, (end - timedelta(days=j)).strftime("%Y%m%d"), {}
            elif spec.mode == "financial" and not params:
                source = spec.market + "_basic"
                codes = store.snapshot([source]).table(source, columns=["ts_code"])["ts_code"]
                existing = store.checked(spec.market, name).glob("*.parquet")
                for code in sorted(set(codes) | {path.stem for path in existing}):
                    yield name, day, {"ts_code": code}
            else:
                yield name, day, params
