(() => {
  "use strict";

  class SidebarController {
    constructor({state, dom, translate, compactStorageKey}) {
      this.state = state;
      this.dom = dom;
      this.t = translate;
      this.compactStorageKey = compactStorageKey;
    }

    initializeTooltips() {
      if (typeof bootstrap === "undefined" || !bootstrap.Tooltip) return;
      jQuery(".sidebar [data-bs-toggle='tooltip']").each((_, element) => {
        const tooltipKey =
          element.dataset.tooltipI18n
          || (element.id === "sidebar-collapse"
            ? (this.state.sidebarCompact ? "expandSidebar" : "collapseSidebar")
            : null);
        const tooltipLabel = tooltipKey
          ? this.t(tooltipKey)
          : "";
        const label =
          tooltipLabel
          || element.querySelector("[data-i18n]")?.textContent.trim()
          || element.getAttribute("aria-label")
          || element.getAttribute("data-bs-title")
          || "";
        if (label) element.setAttribute("data-bs-title", label);
        element.removeAttribute("title");
        const existing = bootstrap.Tooltip.getInstance(element);
        if (existing) {
          if (label) existing.setContent({".tooltip-inner": label});
          return;
        }
        new bootstrap.Tooltip(element, {
          placement: "right",
          trigger: "hover focus",
          delay: {show: 300, hide: 100},
          offset: [0, 10],
          container: "body",
          customClass: "sidebar-tooltip",
          fallbackPlacements: ["right", "bottom", "top"],
        });
      });
    }

    refreshTooltipElements() {
      jQuery(
        ".sidebar .brand-link, .sidebar .sidebar-close, " +
        ".sidebar .sidebar-collapse, .sidebar .workspace-nav a, " +
        ".sidebar .workspace-nav-group"
      ).each(function () {
        this.setAttribute("data-bs-toggle", "tooltip");
        this.setAttribute("data-bs-placement", "right");
      });
      this.initializeTooltips();
    }

    setOpen(open) {
      this.dom.byId("sidebar").classList.toggle("show", open);
      this.dom.byId("sidebar-backdrop").classList.toggle("d-none", !open);
      this.dom.byId("sidebar-toggle").setAttribute("aria-expanded", open ? "true" : "false");
      document.body.classList.toggle("sidebar-open", open);
      if (open) this.dom.byId("sidebar-close").focus();
    }

    setCompact(compact, persist = true) {
      this.state.sidebarCompact = Boolean(compact);
      document.body.classList.toggle("sidebar-compact", this.state.sidebarCompact);
      const button = this.dom.byId("sidebar-collapse");
      button.setAttribute(
        "aria-expanded",
        this.state.sidebarCompact ? "false" : "true"
      );
      const labelKey = this.state.sidebarCompact
        ? "expandSidebar"
        : "collapseSidebar";
      const label = this.t(labelKey);
      button.setAttribute("aria-label", label);
      button.setAttribute("data-bs-title", label);
      button.dataset.tooltipI18n = labelKey;
      this.dom.one("i", button).className =
        `bi ${this.state.sidebarCompact
          ? "bi-chevron-double-right"
          : "bi-chevron-double-left"}`;
      if (persist) {
        try {
          window.localStorage.setItem(
            this.compactStorageKey,
            String(this.state.sidebarCompact)
          );
        } catch (error) {
          console.warn("Unable to save sidebar preference.", error);
        }
      }
      this.refreshTooltipElements();
    }

    syncNavigationGroups() {
      this.dom.all("[data-nav-toggle]").forEach(button => {
        const children = this.dom.byId(button.getAttribute("aria-controls"));
        button.classList.toggle(
          "active",
          Boolean(this.dom.one(".active", children))
        );
      });
    }

    renderConnectionState(online) {
      const stateElement = this.dom.byId("connection-state");
      stateElement.replaceChildren();
      const icon = document.createElement("i");
      icon.className =
        `bi bi-circle-fill me-1 ${online ? "text-success" : "text-danger"}`;
      icon.setAttribute("aria-hidden", "true");
      const label = document.createElement("span");
      label.className = "connection-label";
      label.textContent = this.t(online ? "online" : "offline");
      stateElement.append(icon, label);
    }
  }

  window.LeoDashboardSidebar = SidebarController;
})();
