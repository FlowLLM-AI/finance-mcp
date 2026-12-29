# Tushare 接口清单

[English](../../en/tushare/catalog.md)

先查逻辑名称和可用参数，再看是否属于下载组。目录中能搜到的接口，也可能需要单独开通上游权限。

55 项专用数据集中，53 项分成 21 个下载组，`rt_k` 和 `rt_etf_k` 仅主动查询。其余 231 项支持按参数请求，不安排专用定时任务。点开接口查看请求字段和存储路径。

[下载完整 CSV · 18 列](../../data/tushare.csv) · [执行时间线](schedule.md) · [上游参数定义](../../../finance_mcp/plugins/finance/resources/tushare/catalog.yaml)

## 接口查询

`finance-mcp tushare_catalog` 返回服务所安装版本的[内置目录](../../../finance_mcp/plugins/finance/steps/tushare/query.py)，读取目录无需上游令牌。它不检查上游账号权限，也不扫描本地存档。`live` 决定使用实时或历史下载，`params` 列出允许的参数。不同频率和 VIP 变体可能共用一个上游接口。

`date` 是下载器根据 `day` 自动填写的日期参数。例如 `fina_indicator_vip` 使用 `ann_date`，整表下载的指数无需自动填日期。`endpoint` 指定与逻辑名称不同的上游接口。`pages: true` 表示由下载组件自动翻页。详见 [25 项分页规则与校验](limits.md)。

例如，搜 `daily` 可查定时下载的股票日线。搜 `rt_k` 后要主动调用 `tushare_realtime`。带参数请求写入后，用[实际返回的分区键](workspace.md)找文件。

## 231 项通用接口怎么选

按主要请求参数归类，每个接口只计一次。具体调用前查看允许参数，更新时点需另行观测。

| 查询方式 | 数量 | 示例 |
| --- | ---: | --- |
| 实时 | 7 | `rt_cb_k`、`rt_etf_sz_iopv` |
| 交易日 | 113 | `bc_bestotcqt`、`bc_otcqt` |
| 报告期 | 24 | `balancesheet`、`balancesheet_vip` |
| 公告或发布日 | 18 | `anns_d`、`cb_call` |
| 周月季年 | 15 | `broker_recommend`、`cn_cpi` |
| 频率 | 5 | `ft_mins`、`hk_mins` |
| 日期或区间 | 27 | `aichain_data`、`cctv_news` |
| 其他条件 | 22 | `aichain_ind`、`bse_mapping` |

## 后续候选

优先评估 `etf_limit`、`stk_auction_o`、`stk_auction_c`、`dividend`、`disclosure_date` 和 `limit_list_d`。业绩预告、快报和公告暂缓。候选项不增加专用下载组。
