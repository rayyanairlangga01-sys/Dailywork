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

  const api = { dateKey };
  root.DailyworkDateUtils = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof window !== "undefined" ? window : globalThis);
