(() => {
  "use strict";

  class DashboardI18n {
    constructor() {
      this.texts = Object.freeze({
        en: window.LeoDashboardTextsEn,
        vi: window.LeoDashboardTextsVi,
      });
      this.valueTexts = Object.freeze({
        en: window.LeoDashboardValueTextsEn,
        vi: window.LeoDashboardValueTextsVi,
      });
    }

    text(language, key, parameters = {}) {
      const value = this.texts[language]?.[key]
        || this.texts.en?.[key]
        || this.valueTexts[language]?.[key]
        || this.valueTexts.en?.[key]
        || key;
      return Object.entries(parameters).reduce(
        (result, [name, replacement]) =>
          result.replace(`{${name}}`, String(replacement)),
        value
      );
    }

    value(language, key, fallback = "") {
      return this.valueTexts[language]?.[key] || fallback;
    }
  }

  window.LeoDashboardI18n = Object.freeze(new DashboardI18n());
})();
