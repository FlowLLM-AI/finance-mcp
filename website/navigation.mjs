// The order here sets the tab entry, local sidebar and previous/next links.
// File keys stay independent of navigation so moving a guide keeps its URL.
export function navigation(t) {
  return [
    ['start', t('Start', '开始'), [
      [t('First steps', '第一次使用'), ['index.md', 'quickstart.md', 'replay.md']],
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
    ['downloads', t('Operations', '采集运维'), [
      [t('Access and collection', '授权与采集'), ['configuration.md', 'downloads.md']],
      [t('Operations', '部署与维护'), ['workspace.md', 'troubleshooting.md', 'maintenance.md']],
    ]],
    ['reference', t('Reference', '接口手册'), [
      [t('Clients and parameters', '调用与参数'), ['api.md', 'tools.md']],
    ]],
    ['developers', t('Developers', '开发者'), [
      [t('How it works', '工作原理'), ['lifecycle.md']],
      [t('Applications and plugins', '应用与插件'), ['architecture.md', 'data.md']],
      [t('Community', '参与项目'), ['contributing.md', 'readme']],
    ]],
  ]
}

// Link each guide to the implementation that decides its behavior.
const plugin = 'finance_mcp/plugins/finance/'
const tushare = plugin + 'data/tushare/'
export const implementation = {
  'index.md': 'finance_mcp/core/application.py',
  'quickstart.md': 'finance_mcp/__main__.py',
  'replay.md': plugin + 'data/news/store.py',
  'agents.md': 'finance_mcp/core/skill.py',
  'sources.md': 'website/sources.mjs',
  'field-notes.md': plugin + 'data/market/coverage.py',
  'news.md': plugin + 'steps/news/query.py',
  'calendars.md': plugin + 'providers/news/calendar.py',
  'klines.md': plugin + 'providers/market/binance.py',
  'commodities.md': plugin + 'providers/market/commodities.py',
  'tushare/overview.md': plugin + 'steps/tushare/query.py',
  'tushare/catalog.md': plugin + 'resources/tushare/catalog.yaml',
  'tushare/stocks.md': tushare + 'quality/aliases.py',
  'tushare/etf.md': tushare + 'quality/funds.py',
  'tushare/indices.md': tushare + 'collection/history.py',
  'tushare/hk.md': tushare + 'audit/checks.py',
  'tushare/us-global.md': tushare + 'query/views.py',
  'tushare/schedule.md': plugin + 'plugin.yaml',
  'tushare/limits.md': plugin + 'components/tushare/pro.py',
  'tushare/realtime.md': tushare + 'collection/realtime.py',
  'tushare/workspace.md': tushare + 'store.py',
  'tushare/storage.md': tushare + 'collection/publication.py',
  'tushare/pitfalls.md': tushare + 'audit/checks.py',
  'configuration.md': 'finance_mcp/builtin/config/default.yaml',
  'downloads.md': plugin + 'steps/collection.py',
  'workspace.md': 'finance_mcp/core/files.py',
  'troubleshooting.md': plugin + 'data/news/store.py',
  'maintenance.md': 'scripts/deploy/manage.sh',
  'api.md': 'finance_mcp/core/application.py',
  'tools.md': plugin + 'steps/tushare/base.py',
  'lifecycle.md': plugin + 'steps/news/download.py',
  'architecture.md': plugin + 'plugin.yaml',
  'data.md': plugin + 'components/tushare/pro.py',
  'contributing.md': '.github/scripts/check_examples.py',
  readme: 'finance_mcp/core/application.py',
}
