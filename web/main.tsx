import { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import Papa from "papaparse";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  Cell,
} from "recharts";
import { Result, summarize, pairedScores } from "./stats";
import "./style.css";
type Dataset = { name: string; count: number; revision: string };
type Model = {
  provider: string;
  model: string;
  temperature: number;
  stream: boolean;
  input_usd_per_million?: number;
  output_usd_per_million?: number;
};
type Run = {
  id: string;
  status: string;
  created: string;
  config: {
    models: Model[];
    revision: string;
    concurrency: number;
    timeout: number;
    retries: number;
  };
};
type Detail = Run & {
  dataset: {
    name: string;
    cases: {
      prompt: string;
      expected: string;
      metric: string;
      category?: string | null;
      language?: string | null;
    }[];
  };
  results: Result[];
};
async function api<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(
    "/api/" + path,
    body === undefined
      ? {}
      : {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        },
  );
  const data = await res.json();
  if (!res.ok) throw Error(JSON.stringify(data.detail).slice(0, 400));
  return data;
}
const colors = ["#5445dd", "#0c9985", "#ea8447", "#3482cd"];
function App() {
  const [sets, setSets] = useState<Dataset[]>([]),
    [revision, select] = useState(""),
    [runs, history] = useState<Run[]>([]),
    [id, open] = useState(""),
    [run, show] = useState<Detail>(),
    [err, error] = useState(""),
    [busy, lock] = useState(false);
  const [models, edit] = useState<Model[]>(
    ["extract", "echo"].map((model) => ({
      provider: "mock",
      model,
      temperature: 0,
      stream: false,
    })),
  );
  const [options, configure] = useState({
    concurrency: 4,
    timeout: 30,
    retries: 1,
  });
  const [source, type] = useState(""),
    [name, rename] = useState("Custom dataset");
  async function action(fn: () => Promise<void>) {
    lock(true);
    error("");
    try {
      await fn();
    } catch (e) {
      error(String(e));
    } finally {
      lock(false);
    }
  }
  useEffect(() => {
    action(async () => {
      const ds = await api<Dataset[]>("datasets");
      setSets(ds);
      select(ds[0].revision);
      const list = await api<Run[]>("runs");
      history(list);
      open(list[0]?.id || "");
    });
  }, []);
  useEffect(() => {
    show(undefined);
    if (!id) return;
    let stopped = false,
      timer: number;
    async function refresh() {
      try {
        const r = await api<Detail>("runs/" + id);
        if (stopped) return;
        show(r);
        if (r.status === "running") timer = window.setTimeout(refresh, 600);
        else history(await api<Run[]>("runs"));
      } catch (e) {
        error(String(e));
      }
    }
    refresh();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [id]);
  const stats =
    run?.config.models.map((m, i) => ({
      name: i + 1 + " · " + m.model,
      ...summarize(run.results.filter((r) => r.model === i)),
    })) || [];
  const categories = Array.from(
    new Set(run?.dataset.cases.map((c) => c.category).filter(Boolean)),
  );
  const paired =
    run?.status === "completed" &&
    run.dataset.cases.length > 0 &&
    run.dataset.cases.length % 2 === 0 &&
    run.dataset.cases.every(
      (c, i, list) =>
        c.language === (i % 2 ? "th" : "en") &&
        c.expected === list[i ^ 1].expected &&
        c.metric === list[i ^ 1].metric &&
        c.category === list[i ^ 1].category,
    );
  const running = run?.status === "running";
  return (
    <>
      <header className="bg-[#191c36] text-white">
        <div className="max-w-[1440px] mx-auto p-5 flex items-center gap-3">
          <b className="bg-indigo-500 px-2 py-1 rounded">▥</b>
          <strong className="text-xl">ModelBench</strong>
          <span className="text-indigo-200 ml-auto">Local workspace</span>
        </div>
      </header>
      <main className="max-w-[1440px] mx-auto p-5">
        {err && (
          <section role="alert" className="text-red-700">
            {err}
          </section>
        )}
        <div className="grid lg:grid-cols-[290px_minmax(0,1fr)] gap-5">
          <aside>
            <section>
              <h2>Benchmark setup</h2>
              <label>
                Dataset
                <select
                  value={revision}
                  onChange={(e) => select(e.target.value)}
                >
                  {sets.map((d) => (
                    <option key={d.revision} value={d.revision}>
                      {d.name} ({d.count}) · {d.revision.slice(0, 6)}
                    </option>
                  ))}
                </select>
              </label>
              <details className="mb-4">
                <summary>Import JSON / CSV</summary>
                <input
                  aria-label="Dataset name"
                  value={name}
                  onChange={(e) => rename(e.target.value)}
                />
                <input
                  type="file"
                  accept=".csv,.json"
                  onChange={(e) => {
                    const file = e.target.files?.[0];
                    if (file) action(async () => type(await file.text()));
                  }}
                />
                <textarea
                  aria-label="Cases"
                  placeholder="prompt,metric,expected"
                  value={source}
                  onChange={(e) => type(e.target.value)}
                />
                <button
                  disabled={busy}
                  onClick={() =>
                    action(async () => {
                      let payload;
                      if (/^[\[{]/.test(source.trim())) {
                        const parsed = JSON.parse(source);
                        payload = Array.isArray(parsed)
                          ? { name, cases: parsed }
                          : parsed;
                      } else {
                        const parsed = Papa.parse(source, {
                          header: true,
                          skipEmptyLines: true,
                        });
                        if (parsed.errors.length)
                          throw Error(parsed.errors[0].message);
                        payload = { name, cases: parsed.data };
                      }
                      const d = await api<Dataset>("datasets", payload);
                      setSets(await api("datasets"));
                      select(d.revision);
                      type("");
                    })
                  }
                >
                  Save dataset
                </button>
              </details>
              <h2>Models</h2>
              {models.map((m, i) => {
                const change = (patch: Partial<Model>) =>
                  edit(
                    models.map((x, j) => (j === i ? { ...x, ...patch } : x)),
                  );
                return (
                  <div className="mb-3" key={i}>
                    <div className="flex gap-1">
                      <select
                        aria-label="Provider"
                        value={m.provider}
                        onChange={(e) =>
                          change({
                            provider: e.target.value,
                            model: e.target.value === "mock" ? "echo" : "",
                          })
                        }
                      >
                        {["mock", "ollama", "openai"].map((p) => (
                          <option key={p}>{p}</option>
                        ))}
                      </select>
                      <input
                        aria-label="Model"
                        value={m.model}
                        onChange={(e) => change({ model: e.target.value })}
                      />
                      <button
                        aria-label="Remove"
                        disabled={models.length === 1}
                        onClick={() => edit(models.filter((_, j) => j !== i))}
                      >
                        ×
                      </button>
                    </div>
                    {m.provider !== "mock" && (
                      <details>
                        <summary>Parameters & pricing</summary>
                        {(
                          [
                            "temperature",
                            "input_usd_per_million",
                            "output_usd_per_million",
                          ] as const
                        ).map((k) => (
                          <label key={k}>
                            {k}
                            <input
                              type="number"
                              value={m[k] ?? ""}
                              onChange={(e) =>
                                change({
                                  [k]:
                                    e.target.value === ""
                                      ? undefined
                                      : +e.target.value,
                                })
                              }
                            />
                          </label>
                        ))}
                        <label>
                          Stream
                          <input
                            type="checkbox"
                            checked={m.stream}
                            onChange={(e) =>
                              change({ stream: e.target.checked })
                            }
                          />
                        </label>
                      </details>
                    )}
                  </div>
                );
              })}
              <button
                disabled={models.length >= 8}
                onClick={() => edit([...models, { ...models[0] }])}
              >
                + Add model
              </button>
              <div className="flex gap-1 my-4">
                {(Object.keys(options) as (keyof typeof options)[]).map((k) => (
                  <label key={k}>
                    {k === "timeout" ? "timeout (s)" : k}
                    <input
                      type="number"
                      value={options[k]}
                      onChange={(e) =>
                        configure({ ...options, [k]: +e.target.value })
                      }
                    />
                  </label>
                ))}
              </div>
              <button
                disabled={!revision || busy || running}
                className="w-full rounded-lg bg-indigo-600 text-white p-3"
                onClick={() =>
                  action(async () => {
                    if (
                      models.some((m) => m.provider !== "mock") &&
                      !confirm(
                        "Send prompts to configured providers? Charges may apply.",
                      )
                    )
                      return;
                    const r = await api<Run>("runs", {
                      revision,
                      models,
                      ...options,
                    });
                    open(r.id);
                    history(await api("runs"));
                  })
                }
              >
                Run benchmark
              </button>
            </section>
            <section>
              <h2>Run history</h2>
              {runs.map((r) => (
                <button
                  className="block py-2 text-xs"
                  key={r.id}
                  onClick={() => open(r.id)}
                >
                  {new Date(r.created).toLocaleString()} · {r.status}
                </button>
              ))}
            </section>
          </aside>
          <div>
            {!run ? (
              <section>
                <h2>Compare model performance</h2>Run the two local mocks to
                evaluate the selected dataset. No API key required.
              </section>
            ) : (
              <>
                <section>
                  <div className="flex flex-wrap items-center gap-4">
                    <h1 className="text-2xl font-bold mr-auto">
                      {run.dataset.name}
                    </h1>
                    {running && (
                      <button
                        onClick={() =>
                          action(async () => {
                            await api("runs/" + id + "/cancel", {});
                          })
                        }
                      >
                        Cancel
                      </button>
                    )}
                    {["csv", "json"].map((k) => (
                      <a key={k} href={"/api/runs/" + run.id + "/export/" + k}>
                        Export {k.toUpperCase()}
                      </a>
                    ))}
                  </div>
                  <p className="text-slate-500 my-2">
                    {run.status} · {run.results.length} /{" "}
                    {run.dataset.cases.length * stats.length} results · revision{" "}
                    {run.config.revision.slice(0, 10)}
                  </p>
                  <details>
                    <summary>Run configuration</summary>
                    <pre>{JSON.stringify(run.config, null, 2)}</pre>
                  </details>
                </section>
                <div className="grid md:grid-cols-2 gap-4">
                  {(["score", "ms"] as const).map((k) => (
                    <section key={k}>
                      <h2>
                        {k === "score"
                          ? "Pass rate (%)"
                          : "Mean provider latency (ms)"}
                      </h2>
                      <ResponsiveContainer width="100%" height={180}>
                        <BarChart data={stats}>
                          <CartesianGrid
                            vertical={false}
                            strokeDasharray="4 4"
                          />
                          <XAxis
                            dataKey="name"
                            fontSize={12}
                            interval={0}
                            tickFormatter={(value: string) =>
                              stats.length > 2
                                ? value.split("-")[0].slice(0, 13)
                                : value
                            }
                          />
                          <YAxis
                            width={40}
                            domain={[0, k === "score" ? 100 : "auto"]}
                            fontSize={12}
                          />
                          <Tooltip />
                          <Bar
                            dataKey={k}
                            maxBarSize={65}
                            radius={[6, 6, 0, 0]}
                          >
                            {stats.map((s, i) => (
                              <Cell key={i} fill={colors[i % 4]} />
                            ))}
                          </Bar>
                        </BarChart>
                      </ResponsiveContainer>
                    </section>
                  ))}
                </div>
                <section>
                  <h2>Model comparison</h2>
                  {(!run.results.length ||
                    run.status !== "completed" ||
                    run.results.length !==
                      run.dataset.cases.length * stats.length) && (
                    <p role="status" className="mb-3 text-amber-800">
                      Partial results — coverage may differ by model. Do not
                      compare these scores as a complete run.
                    </p>
                  )}
                  {run.results.some((r) => r.evaluation_error) && (
                    <p role="alert">
                      Grading failed. Affected pass rates are unavailable.
                    </p>
                  )}
                  <table>
                    <thead>
                      <tr>
                        {[
                          "Model",
                          "Pass %",
                          "Success %",
                          "Error %",
                          "Timed",
                          "Avg ms",
                          "P50",
                          "P95",
                          "P99",
                          "Total avg ms",
                          "TTFT ms",
                          "In",
                          "Out",
                          "Est. USD",
                        ].map((h) => (
                          <th key={h}>{h}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {stats.map((s) => (
                        <tr key={s.name}>
                          {Object.values(s).map((v, i) => (
                            <td key={i}>{v ?? "—"}</td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  <p className="text-xs text-slate-500 mt-3">
                    — Unavailable or incomplete. Avg and percentiles use
                    successful provider attempts only (ms). Total includes
                    failures, retries and grading. Mock timing includes
                    simulated delay.
                  </p>
                </section>
                <section>
                  {paired && (
                    <>
                      <h2>Paired language results</h2>
                      <table className="mb-4">
                        <thead>
                          <tr>
                            <th>Model</th>
                            <th>English</th>
                            <th>Thai</th>
                            <th>Both correct</th>
                            <th>Neither correct</th>
                          </tr>
                        </thead>
                        <tbody>
                          {stats.map((s, i) => {
                            const values = pairedScores(
                              run.results.filter((r) => r.model === i),
                              run.dataset.cases.length,
                            );
                            return (
                              <tr key={s.name}>
                                <td>{s.name}</td>
                                {values ? (
                                  values.map((v, j) => (
                                    <td key={j}>
                                      {v} / {run.dataset.cases.length / 2}
                                    </td>
                                  ))
                                ) : (
                                  <td colSpan={4}>Incomplete grading</td>
                                )}
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </>
                  )}
                  {categories.length > 0 && (
                    <>
                      <h2>Passes by category</h2>
                      <table className="mb-4">
                        <thead>
                          <tr>
                            <th>Category</th>
                            {stats.map((s) => (
                              <th key={s.name}>{s.name}</th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {categories.map((category) => (
                            <tr key={category}>
                              <td>{category}</td>
                              {stats.map((s, i) => {
                                const group = run.results.filter(
                                  (r) =>
                                    r.model === i &&
                                    run.dataset.cases[r.case].category ===
                                      category,
                                );
                                const score = summarize(group).score;
                                return (
                                  <td key={s.name}>
                                    {score === null
                                      ? "—"
                                      : group.filter((r) => r.passed).length +
                                        " / " +
                                        group.length +
                                        " (" +
                                        score +
                                        "%)"}
                                  </td>
                                );
                              })}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </>
                  )}
                  <h2>Case results</h2>
                  {run.dataset.cases.map((c, i) => (
                    <details key={i} className="border-t py-3">
                      <summary>
                        {i + 1}. {c.prompt}
                      </summary>
                      <p>
                        {[c.category, c.language, c.metric]
                          .filter(Boolean)
                          .join(" · ")}{" "}
                        · Expected {c.expected}
                      </p>
                      {run.results
                        .filter((r) => r.case === i)
                        .map((r) => (
                          <div key={r.model}>
                            <b>
                              {stats[r.model].name} ·{" "}
                              {r.error ||
                                (r.evaluation_error ? "Grading error" : null) ||
                                (r.passed ? "Pass" : "Fail")}
                            </b>
                            <pre>{JSON.stringify(r, null, 2)}</pre>
                          </div>
                        ))}
                    </details>
                  ))}
                </section>
              </>
            )}
          </div>
        </div>
      </main>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
