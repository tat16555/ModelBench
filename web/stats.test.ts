import { it, expect } from "vitest";
import { summarize, pairedScores } from "./stats";
it("separates transport and grading", () => {
  expect(
    summarize([
      { case: 0, model: 0, error: null, passed: false, latency_ms: 2 },
    ]),
  ).toMatchObject({ score: 0, success: 100, input: null, cost: null });
});
it("does not invent empty scores", () =>
  expect(summarize([]).score).toBeNull());

const row = {
  case: 1,
  model: 0,
  error: null,
  passed: true,
  latency_ms: 200,
  provider_ms: 3,
};
it("uses nearest ranks on successful attempts, retaining all total times", () => {
  const rows = Array.from({ length: 100 }, (_, i) => ({
    ...row,
    provider_ms: i + 1,
  }));
  expect(
    summarize([
      ...rows,
      { ...row, passed: false, error: "TimeoutError", provider_ms: null },
    ]),
  ).toMatchObject({
    samples: 100,
    ms: 50.5,
    p50: 50,
    p95: 95,
    p99: 99,
    total: 200,
  });
});
it("keeps old latency separate", () =>
  expect(summarize([{ ...row, provider_ms: undefined }])).toMatchObject({
    ms: null,
    p99: null,
    total: 200,
  }));
it("reports a grader problem without penalizing transport", () =>
  expect(
    summarize([{ ...row, passed: null, evaluation_error: "Error" }]),
  ).toMatchObject({ success: 100, score: null }));

it("pairs by case index even when rows finish out of order", () => {
  const results = [true, true, false, true, false, false]
    .map((passed, i) => ({ ...row, case: i, passed }))
    .reverse();
  expect(pairedScores(results, 6)).toEqual([1, 2, 1, 1]);
  expect(pairedScores(results.slice(1), 6)).toBeNull();
  expect(pairedScores([row, row], 2)).toBeNull();
});
