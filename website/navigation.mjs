// The order here sets the tab entry, local sidebar and previous/next links.
// File keys stay independent of navigation so moving a guide keeps its URL.
export function navigation(t) {
  return [
    ['start', t('Get started', '快速开始'), [
      [t('First steps', '第一次使用'), ['index.md', 'quickstart.md']],
      [t('Agent integration', '接入 Agent'), ['agents.md']],
    ]],
    ['guides', t('Data guides', '数据指南'), [
      [t('Find and verify', '查找与核对'), ['sources.md', 'field-notes.md']],
      [t('News and events', '消息与事件'), ['news.md', 'calendars.md']],
      [t('Market prices', '行情'), ['klines.md', 'commodities.md']],
    ]],
    ['tushare', 'Tushare', [
      [t('First query', '开始查询'), ['tushare/overview.md', 'tushare/catalog.md']],
      [t('Markets', '按市场查找'), ['tushare/stocks.md', 'tushare/etf.md', 'tushare/indices.md', 'tushare/hk.md', 'tushare/us-global.md']],
      [t('Collection', '采集与补缺'), ['tushare/schedule.md', 'tushare/limits.md', 'tushare/realtime.md']],
      [t('Storage and validation', '存储与核验'), ['tushare/workspace.md', 'tushare/storage.md', 'tushare/pitfalls.md']],
    ]],
    ['downloads', t('Downloads', '下载管理'), [
      [t('Collection and schedules', '采集与调度'), ['downloads.md', 'configuration.md']],
      [t('Operations', '部署与维护'), ['workspace.md', 'maintenance.md']],
    ]],
    ['reference', t('API reference', '接口参考'), [
      [t('Clients and parameters', '调用与参数'), ['api.md', 'tools.md']],
    ]],
    ['developers', t('Developers', '开发者'), [
      [t('Internals', '内部实现'), ['architecture.md', 'data.md']],
      [t('Community', '参与项目'), ['contributing.md', 'readme']],
    ]],
  ]
}
