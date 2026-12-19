export type View = "online" | "comparison" | "backtest";
export type Entry = {
  source: string;
  view: View;
  batch: string;
  slot: string;
  day: string;
  version: string;
  pools: string[];
  emas: (number | null)[];
  tops: number[];
};
export type Filters = Record<string, string>;
export function resolve(items: Entry[], filters: Filters) {
  const model = (e: Entry) => e.source + "/" + e.batch;
  if (!items.length) return;
  const active =
    filters.model ||
    model(items.find((e) => e.view === filters.view) ?? items[0]);
  const matches = items.filter((e) => model(e) === active);
  const slot = filters.slot || matches[0]?.slot;
  const selected = matches.filter((e) => e.slot === slot);
  const available = selected
    .filter((e) => e.view === filters.view)
    .sort((a, b) => b.day.localeCompare(a.day));
  const day = filters.day || available[0]?.day;
  const item =
    filters.view === "backtest"
      ? available[0]
      : available.find((e) => e.day === day);
  const options = item || selected[0];
  if (!options) return;
  const pool =
    filters.pool ||
    (options.pools.includes("both10") ? "both10" : options.pools[0]);
  const top = Number(
    filters.top || (options.tops.includes(20) ? 20 : options.tops[0]),
  );
  const ema =
    options.emas[0] === null
      ? null
      : Number(
          filters.ema ?? (options.emas.includes(40) ? 40 : options.emas[0]),
        );
  return {
    item,
    options,
    pool,
    top,
    ema,
    day,
    slot,
    model: model(options),
    slots: [...new Set(matches.map((e) => e.slot))].sort(),
    days: [
      ...new Set(
        selected.flatMap((e) => (e.view === "backtest" ? [] : [e.day])),
      ),
    ]
      .sort()
      .reverse(),
  };
}
