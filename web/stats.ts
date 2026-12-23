export type Result = {
  case: number;
  model: number;
  passed: boolean;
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
  const errors = rows.filter((r) => r.error).length;
  return {
    score: n
      ? Math.round((rows.filter((r) => r.passed).length * 100) / n)
      : null,
    success: n ? Math.round(((n - errors) * 100) / n) : null,
    error: n ? Math.round((errors * 100) / n) : null,
    ms: avg("latency_ms"),
    ttft: avg("ttft_ms"),
    input: sum("input_tokens"),
    output: sum("output_tokens"),
    cost: sum("estimated_usd"),
  };
}
