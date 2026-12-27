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
const news = 'finance_mcp/plugins/news/'
const market = 'finance_mcp/plugins/market/'
const tushare = 'finance_mcp/plugins/tushare/'
export const implementation = {
  'index.md': 'finance_mcp/core/application.py',
  'quickstart.md': 'finance_mcp/__main__.py',
  'replay.md': news + 'data/store.py',
  'agents.md': 'finance_mcp/builtin/skill.py',
  'sources.md': 'website/sources.mjs',
  'field-notes.md': market + 'data/coverage.py',
  'news.md': news + 'steps/query.py',
  'calendars.md': news + 'providers/calendar.py',
  'klines.md': market + 'providers/binance.py',
  'commodities.md': market + 'providers/commodities.py',
  'tushare/overview.md': tushare + 'steps/query.py',
  'tushare/catalog.md': tushare + 'resources/catalog.yaml',
  'tushare/stocks.md': tushare + 'quality/aliases.py',
  'tushare/etf.md': tushare + 'quality/funds.py',
  'tushare/indices.md': tushare + 'collection/history.py',
  'tushare/hk.md': tushare + 'audit/checks.py',
  'tushare/us-global.md': tushare + 'query/views.py',
  'tushare/schedule.md': tushare + 'plugin.yaml',
  'tushare/limits.md': tushare + 'components/pro.py',
  'tushare/realtime.md': tushare + 'collection/realtime.py',
  'tushare/workspace.md': tushare + 'data/store.py',
  'tushare/storage.md': tushare + 'collection/publication.py',
  'tushare/pitfalls.md': tushare + 'audit/checks.py',
  'configuration.md': 'finance_mcp/builtin/config/default.yaml',
  'downloads.md': 'finance_mcp/core/steps/collection.py',
  'workspace.md': 'finance_mcp/core/files.py',
  'troubleshooting.md': news + 'data/store.py',
  'maintenance.md': 'scripts/deploy/manage.sh',
  'api.md': 'finance_mcp/core/application.py',
  'tools.md': tushare + 'steps/base.py',
  'lifecycle.md': news + 'steps/download.py',
  'architecture.md': news + 'plugin.yaml',
  'data.md': tushare + 'components/pro.py',
  'contributing.md': '.github/scripts/check_examples.py',
  readme: 'finance_mcp/core/application.py',
}
