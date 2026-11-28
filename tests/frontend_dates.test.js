const test = require("node:test");
const assert = require("node:assert/strict");
const { dateKey, daysBetween } = require("../web/date-utils.js");

test("preserves date-only values without timezone conversion", () => {
  assert.equal(dateKey("2026-11-28"), "2026-11-28");
  assert.equal(dateKey("2026-11-27T23:30:00Z"), "2026-11-28");
});

test("formats Date instances using local calendar date", () => {
  const d = new Date(2026, 10, 28, 12, 30);
  assert.equal(dateKey(d), "2026-11-28");
});

test("returns null for invalid dates", () => {
  assert.equal(dateKey("not-a-date"), null);
});

test("calculates calendar-day differences independent of timezone offsets", () => {
  assert.equal(daysBetween("2026-11-28", "2026-11-29"), 1);
  assert.equal(daysBetween("2026-02-28", "2026-03-01"), 1);
  assert.equal(daysBetween("2026-03-01", "2026-02-28"), -1);
  assert.equal(daysBetween("invalid", "2026-03-01"), null);
});
