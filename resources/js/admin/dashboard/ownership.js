(() => {
  "use strict";

  class OwnershipController {
    constructor({state, api, translate}) {
      this.state = state;
      this.api = api;
      this.t = translate;
    }

    async ensureUsers() {
      if (this.state.users.length) return this.state.users;
      try {
        this.state.users = await this.api("/api/v1/dashboard-user-options");
      } catch (error) {
        console.warn("Unable to load dashboard users.", error);
        this.state.users = [];
      }
      return this.state.users;
    }

    matches(user, ownerSubject) {
      if (!user || ownerSubject == null) return false;
      const value = String(ownerSubject).trim();
      return [
        user.subject,
        String(user.id),
        `local:${user.id}`,
        user.username,
        user.display_name,
        user.email,
      ].filter(Boolean).some(candidate =>
        String(candidate).toLowerCase() === value.toLowerCase()
      );
    }

    labelForUser(user) {
      if (!user) return "";
      return `${user.display_name}${user.role ? ` · ${user.role}` : ""}`;
    }

    subjectLabel(ownerSubject) {
      if (!ownerSubject) return "";
      const user = this.state.users.find(item =>
        this.matches(item, ownerSubject)
      );
      return user ? this.labelForUser(user) : String(ownerSubject);
    }

    populateSelect(select, currentValue = "", required = false) {
      if (!select) return;
      select.replaceChildren();
      if (!required) {
        select.append(new Option(this.t("notSet"), ""));
      }
      const activeUsers = this.state.users
        .filter(user => user.is_active !== false)
        .sort((a, b) =>
          this.labelForUser(a).localeCompare(this.labelForUser(b))
        );
      activeUsers.forEach(user => {
        select.append(new Option(
          this.labelForUser(user),
          user.subject
        ));
      });
      if (currentValue) {
        const matched = this.state.users.find(user =>
          this.matches(user, currentValue)
        );
        const value = matched?.subject || String(currentValue);
        if (!activeUsers.some(user => user.subject === value)) {
          select.append(new Option(
            `${this.subjectLabel(currentValue)} (${this.t("existingValue")})`,
            value
          ));
        }
        select.value = value;
      } else if (!required) {
        select.value = "";
      }
    }
  }

  window.LeoDashboardOwnership = OwnershipController;
})();
