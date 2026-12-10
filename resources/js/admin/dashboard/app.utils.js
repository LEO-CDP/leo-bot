(() => {
  "use strict";

  const EMPTY_VALUE = "—";
  const HTML_ENTITIES = Object.freeze({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#039;",
  });

  function escapeHtml(value) {
    return String(value ?? "").replace(
      /[&<>"']/g,
      character => HTML_ENTITIES[character]
    );
  }

  function create({
    getLanguage = () => "en",
    getValueTexts = () => ({}),
    getMissingValue = () => EMPTY_VALUE,
  } = {}) {
    const locale = () => getLanguage() === "vi" ? "vi-VN" : "en-US";
    const humanize = value => {
      if (value == null) return EMPTY_VALUE;
      const raw = String(value);
      return getValueTexts()?.[raw]
        || raw.replaceAll("_", " ").replace(
          /\b\w/g,
          character => character.toUpperCase()
        );
    };
    const finiteNumber = value => {
      if (value == null || value === "") return null;
      const number = Number(value);
      return Number.isFinite(number) ? number : null;
    };
    const compactNumber = (value, fallback = "—") => {
      const number = finiteNumber(value);
      return number == null
        ? fallback
        : new Intl.NumberFormat(locale()).format(number);
    };
    const formatMoney = (value, currency = "VND") => {
      const number = finiteNumber(value);
      if (number == null) return getMissingValue();
      return new Intl.NumberFormat(locale(), {
        style: "currency",
        currency,
        maximumFractionDigits: 0,
      }).format(number);
    };
    const formatDate = value => value
      ? new Intl.DateTimeFormat(locale(), {
        dateStyle: "medium",
        timeStyle: "short",
      }).format(new Date(value))
      : EMPTY_VALUE;
    const formatDateOnly = value => value
      ? new Intl.DateTimeFormat(locale(), {
        dateStyle: "medium",
      }).format(new Date(value))
      : EMPTY_VALUE;
    const formatDecimal = (value, maximumFractionDigits = 2) => {
      const number = finiteNumber(value);
      return number == null
        ? getMissingValue()
        : new Intl.NumberFormat(locale(), {maximumFractionDigits}).format(number);
    };
    const formatArea = value => finiteNumber(value) == null
      ? getMissingValue()
      : `${formatDecimal(value)} m²`;
    const metricName = metric =>
      getValueTexts()?.[metric.metric_code]
      || metric.metric_name
      || humanize(metric.metric_code);
    const isMonetaryKey = key =>
      /(price|cost|value|revenue|receivable|cash|margin|budget)/i.test(key)
      && !/(pct|percent|percentage|version|id)/i.test(key);
    const isPercentKey = key =>
      /(pct|percent|percentage|rate|ratio)/i.test(key);
    const structuredIcon = key => {
      if (/date|time|at$/.test(key)) return "bi-calendar-event";
      if (isMonetaryKey(key)) return "bi-cash-coin";
      if (isPercentKey(key)) return "bi-percent";
      if (/area|m2/.test(key)) return "bi-bounding-box";
      if (/source|citation|record/.test(key)) return "bi-link-45deg";
      if (/owner|review|actor|approved/.test(key)) return "bi-person-check";
      if (/status|quality/.test(key)) return "bi-patch-check";
      return "bi-info-circle";
    };

    return Object.freeze({
      escapeHtml,
      locale,
      humanize,
      metricName,
      finiteNumber,
      compactNumber,
      formatMoney,
      formatDate,
      formatDateOnly,
      formatDecimal,
      formatArea,
      isMonetaryKey,
      isPercentKey,
      structuredIcon,
    });
  }

  window.LeoDashboardUtils = Object.freeze({create, escapeHtml});
})();