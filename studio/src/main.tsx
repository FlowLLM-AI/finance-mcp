import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Activity,
  ChartNoAxesCombined,
  Columns2,
  RefreshCw,
  ArrowUpRight,
  Layers3,
} from "lucide-react";
import { resolve, type Entry, type Filters, type View } from "./selection";
import "./style.css";

const pages = {
  online: ["在线预测", Activity],
  comparison: ["晚间预测对比", Columns2],
  backtest: ["离线回测", ChartNoAxesCombined],
} as const;
const sources = (import.meta.env.VITE_SOURCES || "axon2,axonx").split(
  ",",
) as string[];
import { Select, Results, type Row, date } from "./results";
const time = (s: string) => s.slice(0, 2) + ":" + s.slice(2);
async function request(
  source: string,
  job: string,
  body: Row,
  signal: AbortSignal,
) {
  const response = await fetch("/api/" + source + "/" + job, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
  if (!response.ok) throw Error(source);
  const data = await response.json();
  if (!data.success) throw Error(source);
  return data.answer;
}
function App() {
  const [filters, set] = useState<Filters>(() =>
    Object.fromEntries(new URLSearchParams(location.search)),
  );
  const [entries, update] = useState<Entry[]>([]);
  const [failed, warn] = useState<string[]>([]);
  const [response, show] = useState<Row>();
  const [refresh, reload] = useState(0);
  const [loaded, done] = useState(false);
  const view = (
    Object.keys(pages).includes(filters.view)
      ? filters.view
      : sources.includes("axon2")
        ? "online"
        : "backtest"
  ) as View;
  const available = entries.filter(
    (e) => view === "backtest" || e.source === "axon2",
  );
  const selected = resolve(available, { ...filters, view });
  const item = selected?.item;
  function change(patch: Filters, clear: string[] = []) {
    const args: Filters = { ...filters, view, ...patch };
    clear.forEach((k) => delete args[k]);
    history.replaceState(null, "", "?" + new URLSearchParams(args));
    set(args);
  }
  function go(next: View) {
    if (
      selected &&
      !(next !== "backtest" && selected.options.source === "axonx")
    ) {
      const s = selected;
      change({
        view: next,
        model: s.model,
        slot: s.slot,
        day: s.day || s.options.day,
        pool: s.pool,
        top: String(s.top),
        ...(s.ema === null ? {} : { ema: String(s.ema) }),
      });
    } else
      change({ view: next }, ["model", "slot", "pool", "ema", "top", "day"]);
  }
  useEffect(() => {
    const ctrl = new AbortController();
    Promise.allSettled(
      sources.map(async (source) =>
        (await request(source, "result_catalog", {}, ctrl.signal)).map(
          (e: Entry) => ({ ...e, source }),
        ),
      ),
    ).then((res) => {
      if (ctrl.signal.aborted) return;
      warn(sources.filter((_, i) => res[i].status === "rejected"));
      update(res.flatMap((r) => (r.status === "fulfilled" ? r.value : [])));
      done(true);
    });
    return () => ctrl.abort();
  }, [refresh]);
  const key = JSON.stringify([item?.version, filters, view, refresh]);
  useEffect(() => {
    const ctrl = new AbortController();
    show(undefined);
    if (item && selected)
      request(
        item.source,
        view + "_result",
        {
          version: item.version,
          pool: selected.pool,
          top: selected.top,
          ema: selected.ema,
          day: selected.day || null,
        },
        ctrl.signal,
      )
        .then((r) => {
          if (!ctrl.signal.aborted) show({ key, data: r });
        })
        .catch(() => {
          if (!ctrl.signal.aborted) show({ key, data: { error: true } });
        });
    return () => ctrl.abort();
  }, [key]);
  const data = response?.key === key ? response?.data : undefined;
  const s = selected;
  return (
    <>
      <header>
        <section>
          <Layers3 size={25} />
          Finance Studio
        </section>
        <nav>
          {(Object.keys(pages) as View[])
            .filter((k) => k === "backtest" || sources.includes("axon2"))
            .map((k) => {
              const [label, Icon] = pages[k];
              return (
                <button
                  key={k}
                  className={k === view ? "active" : ""}
                  onClick={() => go(k)}
                >
                  <Icon size={16} />
                  {label}
                </button>
              );
            })}
        </nav>
      </header>
      <main>
        <div className="title">
          <div>
            <small>
              研究工作区　/　{view === "backtest" ? "组合表现" : "信号跟踪"}
            </small>
            <h1>{pages[view][0]}</h1>
          </div>
          <button onClick={() => reload(refresh + 1)}>
            <RefreshCw size={15} />
            刷新
          </button>
        </div>
        {failed.length > 0 && (
          <p role="status">暂时无法连接 {failed.join("、")}　请检查研究服务</p>
        )}
        {s && (
          <article className="filters">
            <Select
              label="模型批次"
              value={s.model}
              choices={[
                ...new Set(available.map((e) => e.source + "/" + e.batch)),
              ]}
              change={(model) =>
                change({ model }, ["slot", "top", "pool", "ema", "day"])
              }
            />
            {view !== "backtest" && (
              <Select
                label="交易日"
                value={s.day || s.options.day}
                choices={[...new Set([s.day || s.options.day, ...s.days])]}
                format={date}
                change={(day) => change({ day })}
              />
            )}
            <Select
              label="信号时点"
              value={s.slot}
              choices={s.slots}
              format={time}
              change={(slot) => change({ slot })}
            />
            <Select
              label="股票池"
              value={s.pool}
              choices={s.options.pools}
              change={(pool) => change({ pool })}
            />
            {s.ema !== null && (
              <Select
                label="EMA"
                value={s.ema}
                choices={s.options.emas as number[]}
                format={(n) => n + "%"}
                change={(ema) => change({ ema })}
              />
            )}
            <Select
              label="Top N"
              value={s.top}
              choices={s.options.tops}
              change={(top) => change({ top })}
            />
          </article>
        )}
        {!loaded ? (
          <article>正在读取研究目录…</article>
        ) : !item ? (
          <article>
            <h2>{s ? "所选时点尚未发布" : "暂无已发布结果"}</h2>
            <p>发布完成后，点击刷新查看。</p>
            {filters.model && (
              <button
                onClick={() =>
                  change(
                    {},
                    Object.keys(filters).filter((k) => k !== "view"),
                  )
                }
              >
                清除筛选
              </button>
            )}
          </article>
        ) : !data ? (
          <article>正在读取结果…</article>
        ) : data.error ? (
          <article>无法读取此版本，请刷新目录。</article>
        ) : (
          <>
            <Results
              view={view}
              data={data}
              change={(day) => change({ day })}
            />
            <footer>
              批次 {item.batch}　·　版本 {item.version.slice(0, 10)}{" "}
              {sources.includes("axon2") && (
                <button
                  onClick={() =>
                    go(
                      view === "online"
                        ? "comparison"
                        : view === "comparison"
                          ? "backtest"
                          : "online",
                    )
                  }
                >
                  {view === "online"
                    ? "查看晚间对比"
                    : view === "comparison"
                      ? "查看离线回测"
                      : "查看在线预测"}
                  <ArrowUpRight size={14} />
                </button>
              )}
            </footer>
          </>
        )}
      </main>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
