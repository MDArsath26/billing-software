import test from "node:test";
import assert from "node:assert/strict";
import { formatLocalYyyyMmDd } from "./dateUtils.js";

test("formatLocalYyyyMmDd formats local calendar date without UTC day shift", () => {
  const localMidnightFirst = new Date(2026, 11, 1, 0, 15, 0);
  assert.equal(formatLocalYyyyMmDd(localMidnightFirst), "2026-12-01");

  const localLateNight = new Date(2026, 11, 31, 23, 59, 0);
  assert.equal(formatLocalYyyyMmDd(localLateNight), "2026-12-31");

  assert.equal(formatLocalYyyyMmDd("invalid-date"), "");
});
