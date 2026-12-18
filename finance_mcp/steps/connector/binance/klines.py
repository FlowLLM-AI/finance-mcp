"""Binance spot candles. Only closed minutes enter the UTC archive."""

from __future__ import annotations

import asyncio
import random
from datetime import UTC, datetime, time, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import TYPE_CHECKING

from flowllm import BaseStep, FlowError, register
from pydantic import Field

from ....utils.files import atomic, lock_directory
from ....utils.http import ProviderError, request
from ..date_range import DateRange

if TYPE_CHECKING:
    import pandas as pd

URL = "https://data-api.binance.vision/api/v3/klines"
MINUTE_MS = 60_000
SHANGHAI = timezone(timedelta(hours=8))
COLUMNS: tuple[str, ...] = (
    "open_time",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "quote_volume",
    "trade_count",
    "taker_buy_volume",
    "taker_buy_quote_volume",
)


class KlinesRequest(DateRange):
    symbol: str = Field(default="BTCUSDT", pattern=r"^[A-Z0-9]{2,32}$")


def _checked(path: Path) -> Path:
    if path.resolve() != path:
        raise FlowError("invalid_path")
    return path


def _latest(root: Path, end: datetime) -> datetime | None:
    import pandas as pd

    path = root / end.strftime("%Y/%m/%d.parquet")
    if not path.exists():
        path = max(root.glob("????/??/??.parquet"), default=None)
        if path is None:
            return None
    times = pd.read_parquet(_checked(path), columns=["open_time"])["open_time"]
    return times.max().to_pydatetime()


def _save(root: Path, frame: pd.DataFrame) -> list[str]:
    import pandas as pd
    import pyarrow as pa

    # Keep decimal precision identical across days, even when volumes vary widely.
    types = {"open_time": pa.timestamp("ms", tz="UTC"), "trade_count": pa.int64()}
    decimal = pa.decimal128(38, 16)
    schema = pa.schema([(name, types.get(name, decimal)) for name in COLUMNS])
    written = []
    with lock_directory(root):
        for day, batch in frame.groupby(frame["open_time"].dt.date):
            path = _checked(root / f"{day:%Y/%m/%d}.parquet")
            if path.exists():
                old = pd.read_parquet(path)
                # Match the stored timestamp resolution and UTC timezone before comparing rows.
                batch = batch.astype({"open_time": old["open_time"].dtype})
                batch = pd.concat([old, batch]).drop_duplicates("open_time", keep="last")
                batch = batch.sort_values("open_time", ignore_index=True)
                if batch.equals(old):
                    continue
            data = batch.to_parquet(
                index=False, engine="pyarrow", schema=schema, compression="zstd", compression_level=6
            )
            atomic(path, data)
            written.append(path.relative_to(root).as_posix())
    return written


def _candle(row, expected: int, duration_ms: int = MINUTE_MS) -> tuple:
    if not isinstance(row, list) or len(row) != 12:
        raise ProviderError("invalid_kline")
    if row[0] != expected or row[6] != expected + duration_ms - 1:
        raise ProviderError("incomplete_klines")
    trades = row[8]
    if type(trades) is not int or not 0 <= trades < 2**63:
        raise ProviderError("invalid_kline")
    # Skip close time (derived) and the final unused field.
    try:
        values = [Decimal(str(v)) for v in (*row[1:6], row[7], row[9], row[10])]
    except InvalidOperation as error:
        raise ProviderError("invalid_kline") from error
    if not all(v.is_finite() and v >= 0 for v in values):
        raise ProviderError("invalid_kline")
    opened, high, low, close, volume, quote, buy, buy_quote = values
    if not (low <= opened <= high and low <= close <= high):
        raise ProviderError("invalid_kline")
    return expected, opened, high, low, close, volume, quote, trades, buy, buy_quote


@register("binance_klines_download_step")
class BinanceKlinesDownloadStep(BaseStep):
    input_model = KlinesRequest
    symbol = "BTCUSDT"
    initial_days = 1
    overlap_minutes = 5
    random_delay_seconds = 0

    @staticmethod
    async def download(symbol: str, start: datetime, end: datetime) -> pd.DataFrame:
        """Return a complete [start, end) frame of closed one-minute candles without touching disk."""
        import pandas as pd

        if start.utcoffset() is None or end.utcoffset() is None or start.timestamp() % 60:
            raise ValueError("Use timezone-aware datetimes and start on a minute boundary")
        first = int(start.timestamp()) * 1000
        stop = int(min(end, datetime.now(UTC)).timestamp()) // 60 * MINUTE_MS
        records = []
        for cursor in range(first, stop, 1000 * MINUTE_MS):
            count = min(1000, (stop - cursor) // MINUTE_MS)
            rows = await request(
                "GET",
                URL,
                params={
                    "symbol": symbol,
                    "interval": "1m",
                    "startTime": cursor,
                    "endTime": cursor + count * MINUTE_MS - 1,
                    "limit": count,
                },
            )
            if not isinstance(rows, list) or len(rows) != count:
                raise ProviderError("incomplete_klines")
            records.extend(_candle(row, cursor + i * MINUTE_MS) for i, row in enumerate(rows))
        frame = pd.DataFrame.from_records(records, columns=COLUMNS)
        frame["open_time"] = pd.to_datetime(frame["open_time"], unit="ms", utc=True)
        return frame

    @staticmethod
    async def download_daily(symbol: str = "BTCUSDT") -> dict[str, datetime | Decimal | int]:
        """Read today's UTC+8 candle with the latest price as its live close."""
        params = {
            "symbol": KlinesRequest(symbol=symbol).symbol,
            "interval": "1d",
            "timeZone": "8",
            "limit": 1,
        }
        rows = await request("GET", URL, params=params)
        if not isinstance(rows, list) or len(rows) != 1:
            raise ProviderError("incomplete_klines")
        midnight = datetime.now(SHANGHAI).replace(hour=0, minute=0, second=0, microsecond=0)
        values = _candle(rows[0], int(midnight.timestamp()) * 1000, duration_ms=86_400_000)
        candle = dict(zip(COLUMNS, (midnight, *values[1:]), strict=True))
        if candle["low"] == 0:
            raise ProviderError("invalid_kline")
        return candle

    async def execute(self):
        ctx = self.context
        args = ctx.request if isinstance(ctx.request, KlinesRequest) else KlinesRequest(symbol=self.symbol)
        if not ctx.caller.allows(ctx.execution["job"], target=args.symbol):
            raise FlowError("not_found")
        root = _checked(ctx.app.paths.workspace / "resource" / "binance_klines" / args.symbol)
        if self.random_delay_seconds:
            await asyncio.sleep(random.uniform(0, self.random_delay_seconds))

        end = datetime.now(UTC).replace(second=0, microsecond=0)
        if args.start and args.end:
            start = datetime.combine(args.start, time.min, UTC)
            end = min(end, datetime.combine(args.end, time.min, UTC))
        elif args.days:
            start = end - timedelta(days=args.days)
        else:
            latest = await asyncio.to_thread(_latest, root, end)
            if latest is None:
                start = end - timedelta(days=self.initial_days)
            else:
                next_minute = latest + timedelta(minutes=1)
                start = next_minute - timedelta(minutes=self.overlap_minutes)

        files = set()
        rows = 0
        # Keep long backfills bounded and commit earlier batches before continuing.
        while start < end:
            stop = min(end, start + timedelta(days=7))
            try:
                frame = await self.download(args.symbol, start, stop)
            except ProviderError as error:
                raise FlowError(error.code, retryable=error.retryable) from error
            files.update(await asyncio.to_thread(_save, root, frame))
            rows += len(frame)
            start = stop
        ctx.response.answer = {"symbol": args.symbol, "interval": "1m", "rows": rows, "files": sorted(files)}
