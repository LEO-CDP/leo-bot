const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { test } = require("node:test");

const source = fs.readFileSync(
  path.join(__dirname, "../../resources/js/admin/dashboard/app.utils.js"),
  "utf8"
);

function loadUtils() {
  const window = {};
  vm.runInNewContext(source, {window, Intl, Date});
  return window.LeoDashboardUtils;
}

test("dashboard utilities escape HTML and humanize localized values", () => {
  const utils = loadUtils().create({
    getLanguage: () => "vi",
    getValueTexts: () => ({available_units: "Căn đang mở bán"}),
  });

  assert.equal(
    utils.escapeHtml('<span title="x">Tom & Jerry\'s</span>'),
    "&lt;span title=&quot;x&quot;&gt;Tom &amp; Jerry&#039;s&lt;/span&gt;"
  );
  assert.equal(utils.humanize("available_units"), "Căn đang mở bán");
  assert.equal(utils.humanize("pending_review"), "Pending Review");
  assert.equal(utils.locale(), "vi-VN");
});

test("dashboard utilities provide consistent display formatting", () => {
  const utils = loadUtils().create({
    getLanguage: () => "en",
    getMissingValue: () => "Not available",
  });

  assert.equal(utils.compactNumber(1234), "1,234");
  assert.equal(utils.formatDecimal(12.3456), "12.35");
  assert.equal(utils.formatArea(12.3456), "12.35 m²");
  assert.equal(utils.formatDateOnly(null), "—");
  assert.equal(utils.formatMoney(null), "Not available");
  assert.equal(utils.structuredIcon("updated_at"), "bi-calendar-event");
  assert.equal(utils.structuredIcon("total_price"), "bi-cash-coin");
  assert.equal(utils.structuredIcon("quality_status"), "bi-patch-check");
});
