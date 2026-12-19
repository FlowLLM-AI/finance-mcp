import type { View } from "./selection";
const percent = (n: number) =>
  Number.isFinite(n) ? (100 * n).toFixed(2) + "%" : "—";
const decimal = (n: number) => (Number.isFinite(n) ? n.toFixed(4) : "—");
export const date = (d: string) =>
  [d.slice(0, 4), d.slice(4, 6), d.slice(6)].join("-");
export type Row = Record<string, any>;
export function Select({
  label,
  value,
  choices,
  change,
  format = String,
}: {
  label: string;
  value: string | number;
  choices: (string | number)[];
  change: (v: string) => void;
  format?: (s: string) => string;
}) {
  return (
    <label>
      {label}
      <select value={value} onChange={(e) => change(e.target.value)}>
        {choices.map((v) => (
          <option key={v} value={v}>
            {format(String(v))}
          </option>
        ))}
      </select>
    </label>
  );
}
function Table({ headers, rows }: { headers: string[]; rows: string[][] }) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            {headers.map((h) => (
              <th key={h}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              {r.map((v, j) => (
                <td key={j}>{v ?? "—"}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {!rows.length && <p>暂无记录</p>}
    </div>
  );
}
function Stats({ items }: { items: [string, string][] }) {
  return (
    <div className="stats">
      {items.map(([k, v]) => (
        <section key={k}>
          <small>{k}</small>
          <strong>{v}</strong>
        </section>
      ))}
    </div>
  );
}
function Chart({ daily }: { daily: Row[] }) {
  const vals = daily.map((d) => d.net_value as number),
    hi = Math.max(...vals, 1),
    lo = Math.min(...vals, 1);
  const points = vals
    .map((v, i) =>
      [
        (i * 920) / Math.max(1, vals.length - 1),
        195 - ((v - lo) * 170) / (hi - lo || 1),
      ].join(","),
    )
    .join(" ");
  return (
    <div className="chart">
      <svg
        viewBox="0 0 920 220"
        preserveAspectRatio="none"
        role="img"
        aria-label="累计净值"
      >
        <defs>
          <linearGradient id="fill" x1="0" y1="0" x2="0" y2="1">
            <stop stopColor="#09a582" stopOpacity=".2" />
            <stop offset="100%" stopColor="#09a582" stopOpacity="0" />
          </linearGradient>
        </defs>
        {[25, 82, 138, 195].map((y) => (
          <line
            key={y}
            x1="0"
            x2="920"
            y1={y}
            y2={y}
            stroke="#dce7e5"
            strokeDasharray="4 4"
          />
        ))}
        <polygon points={"0,220 " + points + " 920,220"} fill="url(#fill)" />
        <polyline
          points={points}
          fill="none"
          stroke="#00896b"
          strokeWidth="2.5"
          vectorEffect="non-scaling-stroke"
        />
      </svg>
      <div className="axis">
        <span>{date(daily[0].trade_date)}</span>
        <span>{date(daily.at(-1)!.trade_date)}</span>
      </div>
    </div>
  );
}
export function Results({
  view,
  data,
  change,
}: {
  view: View;
  data: Row;
  change: (v: string) => void;
}) {
  if (view === "backtest") {
    const daily: Row[] = data.daily;
    let peak = 1,
      dd = 0;
    for (const d of daily) {
      peak = Math.max(peak, d.net_value);
      dd = Math.min(dd, d.net_value / peak - 1);
    }
    const day = daily.find((d) => d.trade_date === data.day);
    const last = daily.at(-1)!;
    return (
      <>
        <Stats
          items={[
            ["累计净收益", percent(last.net_value - 1)],
            ["最大回撤", percent(dd)],
            [
              "日均双边换手",
              percent(daily.reduce((a, b) => a + b.turnover, 0) / daily.length),
            ],
            [
              "累计费用率（逐日相加）",
              percent(daily.reduce((a, b) => a + b.transaction_cost, 0)),
            ],
          ]}
        />
        <article>
          <h2>
            组合净值 <b>截至 {date(last.trade_date)}</b>
          </h2>
          <Chart daily={daily} />
        </article>
        <article>
          <h2>
            模拟持仓{" "}
            <Select
              label="交易日"
              value={data.day}
              choices={[...daily].reverse().map((d) => d.trade_date)}
              format={date}
              change={change}
            />
          </h2>
          {!day ? (
            <p>该日尚无回测结果，最近完成于 {date(last.trade_date)}</p>
          ) : (
            <>
              <p>
                净值 {decimal(day.net_value)}　现金占比{" "}
                {percent(day.cash_weight)}　持仓 {day.count} 只
              </p>
              <Table
                headers={["证券代码", "买入日期", "持仓市值", "权重"]}
                rows={data.positions.map((p: Row) => [
                  p.ts_code,
                  date(p.entry_date),
                  decimal(p.market_value),
                  percent(p.weight),
                ])}
              />
              <h2>交易明细</h2>
              <Table
                headers={["证券代码", "方向", "成交金额", "费用", "状态"]}
                rows={data.orders.map((o: Row) => [
                  o.ts_code,
                  o.side === "buy" ? "买入" : "卖出",
                  decimal(o.notional),
                  decimal(o.fee),
                  o.reason || "已成交",
                ])}
              />
            </>
          )}
        </article>
      </>
    );
  }
  const rows: Row[] = data.rows.sort((a: Row, b: Row) => a.rank - b.rank);
  if (view === "comparison") {
    const overlap = rows.filter(
      (r) => r.ts_code && rows.some((x) => x.ts_code_confirmed === r.ts_code),
    ).length;
    return (
      <>
        <Stats
          items={[
            ["同输入重放", data.summary.replay ? "通过" : "未通过"],
            ["名单重合", String(overlap)],
            [
              "名次变化",
              String(
                rows.filter((r) => r.ts_code !== r.ts_code_confirmed).length,
              ),
            ],
            ["特征差异单元", String(data.summary.changed_cells)],
          ]}
        />
        <article>
          <h2>盘中与盘后排名</h2>
          <Table
            headers={[
              "排名",
              "盘中代码",
              "盘中分数",
              "盘后代码",
              "盘后分数",
              "变化",
            ]}
            rows={rows.map((r) => [
              r.rank,
              r.ts_code,
              decimal(r.score),
              r.ts_code_confirmed,
              decimal(r.score_confirmed),
              r.ts_code === r.ts_code_confirmed ? "一致" : "有变化",
            ])}
          />
        </article>
      </>
    );
  }
  return (
    <article>
      <h2>
        目标名单 <b>{rows.length} 只 · 模型排名</b>
      </h2>
      <Table
        headers={[
          "排名",
          "证券代码",
          "模型原始分",
          "EMA 排序分",
          "上期名次",
          "上一期同点收益",
        ]}
        rows={rows.map((r) => [
          String(r.rank).padStart(2, "0"),
          r.ts_code,
          decimal(r.pred),
          decimal(r.score),
          r.previous_rank ?? "—",
          percent(r.previous_return),
        ])}
      />
    </article>
  );
}
