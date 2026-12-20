# Quota and measurement

[中文](../../zh/tushare/limits.md)

Processes sharing the workspace and account share a request budget. The default is `TUSHARE_RPM=300`. Stock and ETF snapshots have minimum intervals of 3 and 1.5 seconds. Combined minute repairs allow 180 requests per minute. Pages and HTTP retries count. Split upstream capacity separately across workspaces.

On mainland trading days from 09:20 to 15:10, pause unrelated scheduled traffic. The designated premarket and auction requests still run. First observation records local availability only.

## Proxy sample · 2026-12-20

An isolated Sunday trial covered 54 entries, minute repairs, US financials, minute repairs again and a mixed evening batch. The 1,494 requests below plus seven snapshot comparisons returned no HTTP or business errors. US financials included 364 successful empty responses. Suspension events were sampled separately. This short test cannot establish sustained limits or opening performance.

| Target RPM | Requests | Actual RPM | P95 ms |
| --- | --- | --- | --- |
| 180 | 54 | 180.1 | 790 |
| 300 | 300 | 298.7 | 310 |
| 420 | 420 | 416.3 | 349 |
| 420 | 420 | 417.5 | 219 |
| 300 | 300 | 270.3 | 1310 |
