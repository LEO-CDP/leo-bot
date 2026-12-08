(() => {
  "use strict";

  class LoginController {
    constructor() {
      this.form = window.LeoAdminDom.select("#login-form");
      this.alertBox = window.LeoAdminDom.select("#login-alert");
      this.button = window.LeoAdminDom.select("#login-submit");
      this.api = new window.LeoAdminApiClient();
    }

    bind() {
      window.LeoAdminDom.select("[data-demo-username]").on("click", event => {
        this.fillDemoAccount(event.currentTarget.dataset.demoUsername);
      });
      this.form.on("submit", event => this.submit(event));
      return this;
    }

    fillDemoAccount(username) {
      window.LeoAdminDom.select("#login-username").val(username);
      window.LeoAdminDom.select("#login-password").val("Leo@2026").trigger("focus");
    }

    async submit(event) {
      event.preventDefault();
      this.alertBox.addClass("d-none").text("");
      this.button.prop("disabled", true);
      try {
        const payload = await this.api.request("/admin/login", {
          method: "POST",
          body: JSON.stringify({
            tenant_id: window.LeoAdminDom.select("#login-tenant").val(),
            username: window.LeoAdminDom.select("#login-username").val(),
            password: window.LeoAdminDom.select("#login-password").val(),
          }),
        });
        window.location.assign(payload.redirect);
      } catch (error) {
        this.alertBox.text(error.message).removeClass("d-none");
      } finally {
        this.button.prop("disabled", false);
      }
    }
  }

  window.LeoLoginController = LoginController;
  window.jQuery(() => new LoginController().bind());
})();
