"""Closed Binance spot candles, partitioned by symbol and UTC day."""

from __future__ import annotations

import asyncio
import random
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import TYPE_CHECKING

from flowllm import BaseStep, FlowError, Request, register
from pydantic import Field, model_validator

from ....utils.files import atomic, lock_directory
from ....utils.http import ProviderError, request

if TYPE_CHECKING:
    import pandas as pd

URL = "https://data-api.binance.vision/api/v3/klines"
MINUTE_MS = 60_000
COLUMNS = (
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


class KlinesRequest(Request):
    symbol: str = Field(default="BTCUSDT", pattern=r"^[A-Z0-9]{2,32}$")
    days: int | None = Field(
        default=None, gt=0, le=3660, description="Refresh the last N complete 24-hour periods."
    )
    start: date | None = Field(default=None, description="First UTC day, inclusive.")
    end: date | None = Field(default=None, description="End UTC day, exclusive.")

    @model_validator(mode="after")
    def check_range(self):
        if self.start is None and self.end is None:
            return self
        if self.days is not None or self.start is None or self.end is None or self.start >= self.end:
            raise ValueError("Use days or a complete [start, end) range")
        return self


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


def _candle(row, expected: int) -> tuple:
    if not isinstance(row, list) or len(row) != 12:
        raise ProviderError("invalid_kline")
    if row[0] != expected or row[6] != expected + MINUTE_MS - 1:
        raise ProviderError("incomplete_klines")
    # Skip close time (derived) and the final unused field.
    try:
        ohlcv = [Decimal(v) for v in row[1:6]]
        volumes = [Decimal(v) for v in (row[7], row[9], row[10])]
    except (InvalidOperation, TypeError) as error:
        raise ProviderError("invalid_kline") from error
    if not all(v.is_finite() for v in ohlcv + volumes) or not isinstance(row[8], int):
        raise ProviderError("invalid_kline")
    quote, buy, buy_quote = volumes
    return expected, *ohlcv, quote, row[8], buy, buy_quote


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
                raise FlowError(error.code, retryable=True) from error
            files.update(await asyncio.to_thread(_save, root, frame))
            rows += len(frame)
            start = stop
        ctx.response.answer = {"symbol": args.symbol, "interval": "1m", "rows": rows, "files": sorted(files)}
