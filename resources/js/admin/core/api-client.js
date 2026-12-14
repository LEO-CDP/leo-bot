(() => {
  "use strict";

  class AdminApiClient {
    constructor({sessionId = "", role = ""} = {}) {
      this.sessionId = sessionId;
      this.role = role;
    }

    url(path) {
      const url = new URL(path, window.location.origin);
      if (document.body.dataset.development === "true" && this.sessionId
          && this.sessionId !== "development") {
        url.searchParams.set("sid", this.sessionId);
      }
      return `${url.pathname}${url.search}`;
    }

    async request(path, options = {}, responseType = "json") {
      const response = await fetch(this.url(path), {
        cache: "no-store",
        ...options,
        headers: {
          Accept: responseType === "text" ? "text/markdown" : "application/json",
          "X-Dashboard-Role": this.role,
          ...(["POST", "PUT", "PATCH", "DELETE"].includes(
            String(options.method || "GET").toUpperCase()
          ) ? {"X-CSRF-Token": this.csrfToken()} : {}),
          ...(options.body && !(options.body instanceof FormData)
            ? {"Content-Type": "application/json"} : {}),
          ...(options.headers || {}),
        },
      });
      const payload = responseType === "text"
        ? await response.text()
        : await response.json().catch(() => ({}));
      if (!response.ok) {
        let message = payload.detail;
        if (Array.isArray(message)) {
          message = message
            .map(item => {
              const location = Array.isArray(item.loc)
                ? item.loc.filter(Boolean).join(".")
                : "";
              const detail = item.msg || item.message || String(item);
              return location ? `${location}: ${detail}` : detail;
            })
            .join("; ");
        } else if (message && typeof message === "object") {
          const detail = message.message || message.detail || "Invalid survey definition.";
          const location = Number.isInteger(message.line)
            ? `Line ${message.line}`
            : "";
          const source = message.line_text ? ` (${message.line_text})` : "";
          message = [location, detail].filter(Boolean).join(": ") + source;
        }
        throw new Error(
          typeof message === "string" && message
            ? message
            : `Request failed (${response.status}).`
        );
      }
      return payload;
    }

    csrfToken() {
      const match = document.cookie.match(
        /(?:^|;\s*)leobot_admin_csrf=([^;]+)/
      );
      return match ? decodeURIComponent(match[1]) : "";
    }
  }

  window.LeoAdminApiClient = AdminApiClient;
})();
