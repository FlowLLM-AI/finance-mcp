# Tushare API catalog

[中文](../../zh/tushare/catalog.md)

Look up the logical name and accepted parameters, then check the collection group. A listed API can still require separate account privileges.

Of 55 dedicated datasets, 53 use 21 collection groups. Request `rt_k` and `rt_etf_k` manually. The other 231 entries accept parameterized requests without dedicated schedules. Provider access depends on the account. Expand an entry to inspect parameters and storage.

[Download the 18-column CSV (Chinese)](../../data/tushare.csv) · [Schedule](schedule.md) · [Parameter definitions](../../../finance_mcp/plugins/finance/resources/tushare/catalog.yaml)

## Find an API

`finance-mcp tushare_catalog` returns the [catalog packaged with the server](../../../finance_mcp/plugins/finance/steps/tushare/query.py) without an upstream token. It performs no entitlement check or local file scan. `live` selects the download mode and `params` lists accepted keys. VIP and frequency variants may share an upstream API.

`date` names the parameter filled from `day`. For example, `fina_indicator_vip` uses `ann_date`, while complete index histories have no automatic date filter. `endpoint` identifies the upstream API when its name differs from the catalog entry. `pages: true` enables automatic pagination. See [pagination and checks for all 25 datasets](limits.md).

For example, search for `daily` to find the scheduled daily bars. For `rt_k`, call `tushare_realtime` directly. To find a stored response to a custom request, use the [returned partition key](workspace.md).

## Choosing among 231 general calls

Each entry is counted once by its main request parameter. Check the allowed keys before calling. Publication times require separate observation.

| Lookup | Count | Examples |
| --- | ---: | --- |
| Live | 7 | `rt_cb_k`, `rt_etf_sz_iopv` |
| Session | 113 | `bc_bestotcqt`, `bc_otcqt` |
| Reporting period | 24 | `balancesheet`, `balancesheet_vip` |
| Announcement or publication | 18 | `anns_d`, `cb_call` |
| Week, month, quarter or year | 15 | `broker_recommend`, `cn_cpi` |
| Frequency | 5 | `ft_mins`, `hk_mins` |
| Date or range | 27 | `aichain_data`, `cctv_news` |
| Other filters | 22 | `aichain_ind`, `bse_mapping` |

## Candidates for future schedules

The first candidates are `etf_limit`, `stk_auction_o`, `stk_auction_c`, `dividend`, `disclosure_date` and `limit_list_d`. Earnings forecasts, preliminary results and announcements are deferred. These candidates add no dedicated schedules.
