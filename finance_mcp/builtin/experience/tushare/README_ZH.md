# Tushare 使用经验

[English](README.md)

Finance MCP 按上海时间处理日期，包含开始日，不包含结束日。将 `end` 设为所需最后一天的次日。

查询 `daily` 时，确认休市的日期可以有覆盖记录而没有行情文件。开市日返回空数据会留下缺口。遇到缺少的记录，先用 `collection_get` 检查采集结果。把完整的版本键交给 `data_read`，可重新读取当时查看的版本。
