import logging
from datetime import datetime, timedelta
from unittest.mock import AsyncMock

from finance_mcp import FinanceMcpApp
from finance_mcp.components import JournalRunStore, LocalStorageOp
from finance_mcp.connectors import ClsNewsConnector, MarketBarsConnector, TushareDailyConnector
from finance_mcp.connectors.cls_news import SHANGHAI
from finance_mcp.data import CollectRequest, FetchRequest, Ports
from finance_mcp.providers import ProviderError

START = datetime(2025, 5, 1, tzinfo=SHANGHAI)
DAY = timedelta(days=1)


async def test_sixty_days_history_and_no_second_download(tmp_path):
    provider = AsyncMock()
    provider.query.return_value = []
    cls = ClsNewsConnector("cls", provider)
    ports = Ports(LocalStorageOp(tmp_path, "cls"), JournalRunStore(tmp_path, "cls"))

    def request():
        return CollectRequest(connector="cls", mode="backfill", start=START, end=START + 60 * DAY)

    assert (await cls.collect(request(), ports=ports)).pages == 60
    assert not (await cls.collect(request(), ports=ports)).gaps
    assert provider.query.await_count == 60


async def test_news_truncation_and_same_second():
    provider = AsyncMock()
    a = {"datetime": "2025-05-01 00:00:00", "content": "one"}
    b = {**a, "content": "two"}
    provider.query.side_effect = [ProviderError("truncated_page"), [a, b, b], []]
    result = await ClsNewsConnector("cls", provider).fetch(FetchRequest(window=(START, START + DAY)))
    assert not result.gaps
    assert len(result.items) == 2
    assert result.items[0].key != result.items[1].key


async def test_trading_calendar_versus_missing_data():
    client = AsyncMock()
    date = START.strftime("%Y%m%d")
    client.query.side_effect = [
        [{"cal_date": date, "is_open": 0}],
        [{"cal_date": date, "is_open": 1}],
        [],
        [{"trade_date": date, "ts_code": "AU", "close": 12}],
    ]
    daily = TushareDailyConnector("daily", client)
    req = FetchRequest(window=(START, START + DAY))
    assert (await daily.fetch(req)).complete_through == req.window[1]
    assert (await daily.fetch(req)).gaps == [req.window]
    assert len((await TushareDailyConnector("gold", client, "sge_daily").fetch(req)).items) == 1


async def test_btc_detects_missing_bar():
    provider = AsyncMock()
    hour = timedelta(hours=1)
    ms = int(START.timestamp() * 1000)
    provider.candles.return_value = [[ms, "1", "3", "1", "2", "10", ms + 3599999]]
    result = await MarketBarsConnector("btc", provider).fetch(FetchRequest(window=(START, START + 2 * hour)))
    assert len(result.items) == 1
    assert result.gaps == [(START + hour, START + 2 * hour)]


async def test_embedded_logger_notes_and_search(tmp_path, monkeypatch):
    from finance_mcp.components.search import dashscope

    monkeypatch.setenv("DASHSCOPE_API_KEY", "test")
    api = AsyncMock(return_value={"output": {"choices": [{"message": {"content": "answer"}}]}})
    monkeypatch.setattr(dashscope, "request", api)
    log = logging.getLogger("reme")
    async with FinanceMcpApp(logger=log, workspace_dir=str(tmp_path)) as app:
        assert app.logger is log
        assert not app.scheduler
        assert (await app.call("dashscope_search", query="demo")).answer["content"] == "answer"
        (en,) = (await app.call("data_notes", provider="tushare")).answer
        (zh,) = (await app.call("data_notes", provider="tushare", language="zh")).answer
        assert en["language"] == "en"
        assert en["markdown"].startswith("# Tushare usage notes")
        assert zh["language"] == "zh"
        assert zh["markdown"] != en["markdown"]
        assert not (await app.call("data_notes", language="xx")).success
        assert api.await_args is not None
        assert "English" in api.await_args.kwargs["json"]["input"]["messages"][0]["content"]
        assert not (await app.call("data_notes", provider="../bad")).success
        assert not (await app.call("collect")).success
    assert not list(tmp_path.iterdir())
