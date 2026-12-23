export type Result = {
  case: number;
  model: number;
  passed: boolean | null;
  provider_ms?: number | null;
  evaluation_error?: string | null;
  error: string | null;
  latency_ms: number;
  ttft_ms?: number | null;
  input_tokens?: number | null;
  output_tokens?: number | null;
  estimated_usd?: number | null;
  text?: string;
};
export function summarize(rows: Result[]) {
  const n = rows.length;
  const sum = (k: keyof Result) =>
    n && rows.every((r) => typeof r[k] === "number")
      ? rows.reduce((v, r) => v + Number(r[k]), 0)
      : null;
  const avg = (k: keyof Result) => {
    const total = sum(k);
    return total === null ? null : +(total / n).toFixed(1);
  };
  const valid = rows.filter((r) => !r.error);
  const times = valid
    .flatMap((r) => (typeof r.provider_ms === "number" ? [r.provider_ms] : []))
    .sort((a, b) => a - b);
  const complete = times.length > 0 && times.length === valid.length;
  const percentile = (p: number) =>
    complete ? +times[Math.ceil(p * times.length) - 1].toFixed(2) : null;
  const errors = rows.filter((r) => r.error).length;
  return {
    score:
      n && rows.every((r) => !r.evaluation_error)
        ? Math.round((rows.filter((r) => r.passed).length * 100) / n)
        : null,
    success: n ? Math.round(((n - errors) * 100) / n) : null,
    error: n ? Math.round((errors * 100) / n) : null,
    samples: times.length,
    ms: complete
      ? +(times.reduce((a, b) => a + b, 0) / times.length).toFixed(2)
      : null,
    p50: percentile(0.5),
    p95: percentile(0.95),
    p99: percentile(0.99),
    total: avg("latency_ms"),
    ttft: avg("ttft_ms"),
    input: sum("input_tokens"),
    output: sum("output_tokens"),
    cost: sum("estimated_usd"),
  };
}

export function pairedScores(rows: Result[], count: number) {
  const byCase = new Map(rows.map((r) => [r.case, r.passed]));
  if (!count || count % 2 || rows.length !== count || byCase.size !== count)
    return null;
  let en = 0,
    th = 0,
    both = 0,
    neither = 0;
  for (let i = 0; i < count; i += 2) {
    const a = byCase.get(i),
      b = byCase.get(i + 1);
    if (a == null || b == null) return null;
    en += Number(a);
    th += Number(b);
    both += Number(a && b);
    neither += Number(!a && !b);
  }
  return [en, th, both, neither];
}
