# Source adapters, historical coverage and anchors

[中文](../zh/sources.md)

[Data contract](data.md) · [Usage notes](experience.md) · [Configuration](../../finance_mcp/builtin/config/default.yaml)

Use an [authenticated collection service](collection.md) for the commands below.

## 1. Keep three kinds of progress

| Question | Evidence | Example |
| --- | --- | --- |
| What interval is complete? | Merged committed coverage and contiguous anchor | A missing Tuesday prevents advancing past Monday |
| Where does the next page start? | Window and continuation token | Resume one interrupted page without marking the window complete |
| Is this version already known? | `ResourceKey` and the committed item index | The same article in overlapping pages is reused |

Treat dates as half-open intervals. Inputs with no timezone use Asia/Shanghai. A backfill skips completed intervals unless `rescan=true`. Incremental collection starts from the last verified anchor minus an overlap. The provider may return a whole page again. Prevent duplicate local versions even when upstream rereads are necessary.

## 2. Tushare daily partitions

Use [Tushare](https://tushare.pro/document/1?doc_id=40) through the configured market provider. Set `TUSHARE_API_TOKEN` in the service environment. Query `trade_cal` for the exchange day. A verified closed session needs no data file. An indeterminate calendar or an empty open session leaves a gap.

Request `daily(trade_date="20261201")` for a trading day. Check that every record has the requested date, a distinct code and a close price. Reject unverified full-limit responses. Sort the rows by ticker and hash the canonical partition. Use `daily/20261201` as the source ID. A correction creates a new revision without changing the historical version.

```sh
finance-mcp collect connector=daily mode=backfill start=2026-12-01 end=2026-12-11 request_key="$(python -c 'import uuid; print(uuid.uuid4().hex)')"
```

The interval contains December 1 through 10. The local daily boundary excludes the current incomplete partition. Inspect coverage after a run. Missing data and exchange closures have different meanings.

## 3. Sixty days of Cailian Press news

The default connector uses [Tushare news](https://tushare.pro/document/2?doc_id=143) with `src="cls"`. News permissions and actual history availability depend on the account. A requested sixty-day interval is a goal. The result records verified coverage and gaps.

```sh
finance-mcp collect connector=cls mode=backfill days=60 request_key="$(python -c 'import uuid; print(uuid.uuid4().hex)')"
finance-mcp collect connector=cls mode=incremental request_key="$(python -c 'import uuid; print(uuid.uuid4().hex)')"
```

The connector queries windows in local source time. A response at the 1,500-row limit or a provider truncation indicator triggers subdivision. An indivisible saturated second stays a gap. Bound the number of subrequests. Drop rows outside the half-open window, validate content and sort deterministically.

Use a stable upstream ID when present. Otherwise hash the source, timestamp, title and body to make a synthetic identity. Distinct articles can share a second. With a native ID a correction changes the revision. Without one, edited text can produce a new synthetic ID. The default two-hour overlap catches some late arrivals. A deliberate rescan covers older corrections.

## 4. Other sources

- `btc` uses [Binance klines](https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md#klinecandlestick-data) for BTCUSDT. Require closed one-hour bars. Identify each bar by symbol, interval and opening time. Treat missing bars as gaps.
- `gold` uses [Tushare sge_daily](https://tushare.pro/document/2?doc_id=285). It shares daily partition validation. An empty partition remains unconfirmed without a verified session calendar.
- A future social source should separate account scope, stable post ID, revision and public timestamp. Only read authorized data. Treat deleted or restricted originals conservatively. Keep credentials and private continuation tokens out of saved content.

For each new source, test a full response, a partial response, repeated pages, edits, cancellation, access failure and provider limits using synthetic fixtures. Confirm licensing and real account coverage before deploying a live schedule.
