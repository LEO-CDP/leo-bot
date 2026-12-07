(() => {
  "use strict";
  const form = document.getElementById("login-form");
  const alertBox = document.getElementById("login-alert");
  const button = document.getElementById("login-submit");

  document.querySelectorAll("[data-demo-username]").forEach(account => {
    account.addEventListener("click", () => {
      document.getElementById("login-username").value = account.dataset.demoUsername;
      document.getElementById("login-password").value = "Leo@2026";
      document.getElementById("login-password").focus();
    });
  });

  form.addEventListener("submit", async event => {
    event.preventDefault();
    alertBox.classList.add("d-none");
    button.disabled = true;
    try {
      const response = await fetch("/admin/login", {
        method: "POST",
        headers: {"Accept": "application/json", "Content-Type": "application/json"},
        body: JSON.stringify({
          tenant_id: document.getElementById("login-tenant").value,
          username: document.getElementById("login-username").value,
          password: document.getElementById("login-password").value
        })
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || "Unable to sign in.");
      window.location.assign(payload.redirect);
    } catch (error) {
      alertBox.textContent = error.message;
      alertBox.classList.remove("d-none");
    } finally {
      button.disabled = false;
    }
  });
})();
