import { it, expect } from "vitest";
import { summarize } from "./stats";
it("separates transport and grading", () => {
  expect(
    summarize([
      { case: 0, model: 0, error: null, passed: false, latency_ms: 2 },
    ]),
  ).toMatchObject({ score: 0, success: 100, input: null, cost: null });
});
it("does not invent empty scores", () =>
  expect(summarize([]).score).toBeNull());
