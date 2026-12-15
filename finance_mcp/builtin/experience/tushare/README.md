# Tushare usage notes

[中文](README_ZH.md)

Finance MCP treats a date range as start-inclusive and end-exclusive in Asia/Shanghai. Use the day after the last requested date as `end`.

For `daily`, a confirmed exchange holiday can have coverage with no saved file. An empty response on an open day leaves a gap. Check `collection_get` before interpreting missing rows. Use `data_read` with the entire saved key to retrieve the revision you inspected.
