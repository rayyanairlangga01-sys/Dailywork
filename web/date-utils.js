(function (root) {
  "use strict";

  function dateKey(value) {
    if (typeof value === "string" && value.length === 10 &&
        value[4] === "-" && value[7] === "-") {
      return value.slice(0, 10);
    }
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return null;
    return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
  }

  function daysBetween(first, second) {
    const a = dateKey(first);
    const b = dateKey(second);
    if (!a || !b) return null;
    return (Date.parse(b + "T00:00:00Z") - Date.parse(a + "T00:00:00Z")) / 86400000;
  }

  const api = { dateKey, daysBetween };
  root.DailyworkDateUtils = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof window !== "undefined" ? window : globalThis);
