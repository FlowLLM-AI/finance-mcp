# Domestic indices

[中文](../../zh/tushare/indices.md)

If one index is missing, inspect `empty_codes` for that batch. Keep the configured universe intact and distinguish the daily close from month-end weights.

## Choose the series for the question

Use `index_daily` for the close and `index_weight` for weights as of a specific month end. For historical industry members, keep the classification version and select the membership interval containing the session ([T19](pitfalls.md#t19-index-directories-industry-versions-and-membership)).

Maintain seven codes in [component configuration](../data.md). Keep polling `000906.SH` and record missing `index_dailybasic` results in `empty_codes`. Fetch full index histories and query weights for the most recent elapsed month-end session. Include both SW2014 and SW2021 and both historical and current constituents.

Index estimates based on month-end weights can diverge after rebalancing, dividends, halts or weight drift. Compare with published index closes and store estimates separately.

## Check archived files

Use a [service with queries enabled](overview.md) and substitute archived dates. `index_daily` stores the historical series as a single table. Omit `partition` for that table. For `index_weight` use the published `day` of the monthly weights.

```sh
finance-mcp tushare_coverage dataset=index_daily
finance-mcp tushare_coverage dataset=index_weight 'partition="20261130"'
```

## Datasets

| ID | API | Purpose |
| --- | --- | --- |
| 12 | [`index_daily`](https://tushare.pro/document/2?doc_id=95) | Index prices |
| 13 | [`index_dailybasic`](https://tushare.pro/document/2?doc_id=128) | Index indicators |
| 16 | [`index_classify`](https://tushare.pro/document/2?doc_id=181) | SW classifications |
| 17 | [`index_member_all`](https://tushare.pro/document/2?doc_id=335) | SW constituents |
| 18 | [`index_weight`](https://tushare.pro/document/2?doc_id=96) | Month-end weights |
| 19 | [`sw_daily`](https://tushare.pro/document/2?doc_id=327) | SW prices |

## Error when estimating returns from month-end weights

Replay results cover 14 sessions from December 1 through 18, 2026, using November 30 weights and published daily index returns as the reference. Fixed estimates keep the same weights. Rolling estimates adjust weights for each stock’s return and normalize after every close. A missing quote contributes zero return with its weight retained. Values are in basis points, each equal to 0.01 percentage points.

| Index | Mean absolute error, fixed | Mean absolute error, rolling | Max absolute error, rolling |
| --- | ---: | ---: | ---: |
| CSI 300 (two codes) | 4.70 | 2.43 | 10.38 |
| CSI 500 | 5.51 | 3.71 | 24.96 |
| CSI 1000 | 3.85 | 2.11 | 20.51 |
| SSE Composite | 2.50 | 1.67 | 8.13 |
| ChiNext | 6.58 | 1.48 | 5.42 |
| CSI 800 | 3.58 | 1.56 | 8.09 |

The replay omitted mid-month rebalancing, divisor adjustments and some corporate actions. Both CSI 300 codes shared the same weights. Use only weight revisions available before the decision. Closing errors cannot establish intraday accuracy.

In the December 20, 2026 proxy check, all seven individual `idx_mins` calls returned 40203. One combined `rt_idx_min` request returned seven December 18 bars stamped 15:00 with a maximum difference of 0.0003 index points from the daily close. `rt_idx_k` returned all seven codes too. These post-close samples cannot establish live latency. No extra intraday index poll is scheduled.
