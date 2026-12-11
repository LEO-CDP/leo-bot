(() => {
  "use strict";

  class AdminApiClient {
    constructor({sessionId = "", role = ""} = {}) {
      this.sessionId = sessionId;
      this.role = role;
    }

    url(path) {
      const url = new URL(path, window.location.origin);
      if (this.sessionId && this.sessionId !== "development") {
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
          ...(options.body && !(options.body instanceof FormData)
            ? {"Content-Type": "application/json"} : {}),
          ...(options.headers || {}),
        },
      });
      const payload = responseType === "text"
        ? await response.text()
        : await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(payload.detail || `Request failed (${response.status}).`);
      }
      return payload;
    }
  }

  window.LeoAdminApiClient = AdminApiClient;
})();
