const test = require("node:test");
const assert = require("node:assert/strict");
const { dateKey } = require("../web/date-utils.js");

test("preserves date-only values without timezone conversion", () => {
  assert.equal(dateKey("2026-11-28"), "2026-11-28");
  assert.equal(dateKey("2026-11-28T00:00:00"), "2026-11-28");
  assert.equal(dateKey("2026-11-28T00:00:00Z"), "2026-11-28");
});

test("formats Date instances using local calendar date", () => {
  const d = new Date(2026, 10, 28, 12, 30);
  assert.equal(dateKey(d), "2026-11-28");
});

test("returns null for invalid dates", () => {
  assert.equal(dateKey("not-a-date"), null);
});
