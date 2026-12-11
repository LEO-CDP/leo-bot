(() => {
  "use strict";

  class AdminDom {
    static byId(id) {
      return this.select(`#${this.escapeSelector(id)}`).get(0) || null;
    }

    static select(selector, context = document) {
      return window.jQuery(selector, context);
    }

    static all(selector, context = document) {
      return this.select(selector, context).toArray();
    }

    static one(selector, context = document) {
      return this.select(selector, context).first().get(0) || null;
    }

    static create(tagName, attributes = {}) {
      return window.jQuery(`<${tagName}>`).attr(attributes).get(0);
    }

    static escapeSelector(value) {
      if (window.CSS?.escape) return window.CSS.escape(String(value));
      return String(value).replace(/([ #;?%&,.+*~\\':"!^$[\]()=>|/@])/g, "\\$1");
    }
  }

  window.LeoAdminDom = Object.freeze(AdminDom);
})();
