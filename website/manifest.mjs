// The website and the service read the same collection schedule.
import { readFileSync } from 'node:fs'
import { parse } from 'yaml'

const path = new URL('../finance_mcp/plugins/finance/plugin.yaml', import.meta.url)
const { jobs, schedules } = parse(readFileSync(path, 'utf8'), { merge: true }).defaults

export function schedulesFor(...domains) {
  return Object.entries(schedules)
    .filter(([id, timer]) => timer.enabled !== false && domains.includes(id.split('_')[0]))
    .map(([id, timer]) => ({
      id, cron: timer.cron, timezone: timer.timezone,
      steps: jobs[timer.job].steps.map(step => step.settings),
    }))
}
