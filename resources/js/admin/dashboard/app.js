(() => {
      "use strict";

      function refreshSidebarTooltipElements(translateText, sidebarCompact = false) {
        jQuery(
          ".sidebar .brand-link, .sidebar .sidebar-close, " +
          ".sidebar .sidebar-collapse, .sidebar .workspace-nav a, " +
          ".sidebar .workspace-nav-group"
        ).each(function () {
          this.setAttribute("data-bs-toggle", "tooltip");
          this.setAttribute("data-bs-placement", "right");
        });
        initializeSidebarTooltips(translateText, sidebarCompact);
      }

      function initializeSidebarTooltips(translateText, sidebarCompact = false) {
        if (
          typeof bootstrap === "undefined"
          || !bootstrap.Tooltip
        ) {
          return;
        }
        jQuery(
          '.sidebar [data-bs-toggle="tooltip"]'
        ).each(function () {
          const element = this;
          const tooltipKey =
            element.dataset.tooltipI18n
            || (
              element.id === "sidebar-collapse"
                ? (sidebarCompact ? "expandSidebar" : "collapseSidebar")
                : null
            );
          const tooltipLabel = tooltipKey && typeof translateText === "function"
            ? translateText(tooltipKey)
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
            delay: {
              show: 300,
              hide: 100
            },
            offset: [0, 10],
            container: "body",
            customClass: "sidebar-tooltip",
            fallbackPlacements: ["right", "bottom", "top"]
          });
        });
      }

      class DashboardApplication {
        start() {
      const LANGUAGE_STORAGE_KEY = "leobot_ui_language";
      const ROLE_STORAGE_KEY = "leobot_ui_role";
      const SIDEBAR_COMPACT_KEY = "leobot_sidebar_compact";
      const i18n = window.LeoDashboardI18n;
      const texts = i18n.texts;
      const valueTexts = i18n.valueTexts;

      function storedLanguage() {
        try {
          const stored = window.localStorage.getItem(LANGUAGE_STORAGE_KEY);
          if (stored === "en" || stored === "vi") return stored;
        } catch (error) {
          console.warn("Unable to read dashboard language preference.", error);
        }
        return navigator.language?.toLowerCase().startsWith("vi") ? "vi" : "en";
      }

      function t(key, params = {}) {
        let text = texts[state.language]?.[key] || texts.en[key] || key;
        Object.entries(params).forEach(([name, value]) => {
          text = text.replace(`{${name}}`, String(value));
        });
        return text;
      }

      const sessionId = document.body.dataset.sessionId;
      const apiBase = "/api/v1/tenant-knowledge";
      const initialView = new URLSearchParams(location.search).get("view") || "overview";
      const userRoles = (document.body.dataset.userRoles || "")
        .split(",")
        .filter(Boolean);
      const initialPermissions = (() => {
        try {
          return JSON.parse(document.body.dataset.userPermissions || "{}");
        } catch (error) {
          console.warn("Unable to read dashboard permissions.", error);
          return {};
        }
      })();
      const roleStorageKey = `${ROLE_STORAGE_KEY}:${sessionId || "current"}`;
      const storedRole = (() => {
        try {
          const role = window.localStorage.getItem(roleStorageKey);
          return userRoles.includes(role) ? role : null;
        } catch (error) {
          console.warn("Unable to read dashboard role preference.", error);
          return null;
        }
      })();
      const state = {
        view: initialView,
        page: 1,
        pageSize: 20,
        result: null,
        overview: null,
        knowledgeOverviewPromise: null,
        filters: {},
        quickFilters: {},
        users: [],
        permissions: initialPermissions,
        performanceProjectId: null,
        projectProfiles: {
          projectId: null,
          page: 1,
          pageSize: 20,
          search: "",
          profileKind: "",
        },
        customerProfiles: {
          page: 1,
          pageSize: 20,
          search: "",
          profileKind: "",
          profileStatus: "",
          result: null,
          selectedId: null,
          detail: null,
        },
        enterpriseKnowledge: {
          items: [],
          selectedIds: new Set(),
          draftIds: new Set(),
          loaded: false,
          loading: false,
          error: "",
        },
        recordDetail: null,
        recordEditorMode: "view",
        recordEditorImage: null,
        recordEditorImages: [],
        projectLookup: new Map(),
        sidebarCompact: (() => {
          try {
            return window.localStorage.getItem(SIDEBAR_COMPACT_KEY) === "true";
          } catch (error) {
            console.warn("Unable to read sidebar preference.", error);
            return false;
          }
        })(),
        language: storedLanguage(),
        role: storedRole || (userRoles.length ? document.body.dataset.activeRole : "CEO")
      };
      let listController;
      let customerProfilesController;
      let importContext = null;
      const dashboardConfig = new window.LeoDashboardConfig();
      const {
        roleCapabilities,
        permissionEntities,
        executiveConfig,
        moduleConfig,
        managementConfig,
        customerProfileFields,
      } = dashboardConfig;
      const rolePermissionPreset = (role) => Object.fromEntries(
        permissionEntities.map(([entity]) => {
          const view = roleCapabilities[role]?.views.includes(entity) ?? false;
          const manage = view && (
            (entity === "knowledge-sources" && ["CEO", "Director"].includes(role))
            || (entity === "surveys" && ["CEO", "Director"].includes(role))
            || (entity === "legal-entities" && role === "CEO")
            || (entity === "projects" && ["CEO", "Director", "Sales"].includes(role))
            || (entity === "units" && ["CEO", "Director", "Sales"].includes(role))
            || (entity === "opportunities" && ["CEO", "Director"].includes(role))
            || (entity === "customer-profiles" && ["CEO", "Director"].includes(role))
            || (entity === "user-management" && role === "CEO")
          );
          return [entity, {view, manage}];
        })
      );
      const effectivePermissions = () =>
        Object.keys(state.permissions).length
          ? state.permissions
          : rolePermissionPreset(state.role);
      const canAccessView = (view) =>
        effectivePermissions()[view]?.view ?? false;
      const canUseAgent = (agent) =>
        ({
          projects_inventory: "projects",
          investment_deals: "opportunities",
          legal_entities: "legal-entities",
          business_kpis: "metrics"
        }[agent] ? canAccessView({
          projects_inventory: "projects",
          investment_deals: "opportunities",
          legal_entities: "legal-entities",
          business_kpis: "metrics"
        }[agent]) : false);
      const canManageKnowledge = () =>
        effectivePermissions()["knowledge-sources"]?.manage === true;
      const canApproveKnowledge = () =>
        canManageKnowledge() && ["CEO", "Director"].includes(state.role);
      const canManageCustomerProfiles = () =>
        effectivePermissions()["customer-profiles"]?.manage === true;
      const canManageCurrentView = () =>
        effectivePermissions()[state.view]?.manage === true;
      const $ = window.LeoAdminDom.byId.bind(window.LeoAdminDom);
      const {
        escapeHtml,
        locale,
        humanize,
        metricName,
        compactNumber,
        formatMoney,
        formatDate,
        formatDateOnly,
        formatDecimal,
        formatArea,
        isMonetaryKey,
        isPercentKey,
        structuredIcon,
      } = window.LeoDashboardUtils.create({
        getLanguage: () => state.language,
        getValueTexts: () => valueTexts[state.language],
        getMissingValue: () => t("missingValue"),
      });
      const processingOperationName = (record) => {
        if (record.work_type === "knowledge_ingestion") {
          return t("knowledgeIndexingJob");
        }
        if (record.work_type === "executive_brief") {
          return t("executiveBriefJob");
        }
        if (record.work_type === "investment_analysis") {
          return t("investmentAnalysisJob");
        }
        if (record.work_type === "place_discovery") {
          return t("placeDiscoveryJob");
        }
        if (record.work_type) return humanize(record.work_type);
        return t("processingJob");
      };
      const moduleTitle = (config) => t(config.titleKey);
      const moduleDescription = (config) => t(config.descriptionKey);
      function applyStaticTranslations() {
        document.documentElement.lang = state.language;
        document.title = `${t("tenantKnowledgeManagement")} · LEO`;
        LeoAdminDom.all("[data-i18n]").forEach(element => {
          element.textContent = t(element.dataset.i18n);
        });
        [
          ["data-i18n-aria-label", "aria-label"],
          ["data-i18n-placeholder", "placeholder"],
          ["data-i18n-title", "title"]
        ].forEach(([dataset, attribute]) => {
          LeoAdminDom.all(`[${dataset}]`).forEach(element => {
            element.setAttribute(attribute, t(element.getAttribute(dataset)));
          });
        });
        $("dashboard-language").value = state.language;
        renderConnectionState(navigator.onLine);
        setSidebarCompact(state.sidebarCompact, false);
        refreshSidebarTooltipElements(t, state.sidebarCompact);
      }
      function applyRoleAccess() {
        LeoAdminDom.all("[data-agent-type]").forEach(group => {
          group.classList.toggle("d-none", !canUseAgent(group.dataset.agentType));
        });
        LeoAdminDom.all("[data-scope-agent]").forEach(scope => {
          scope.classList.toggle("d-none", !canUseAgent(scope.dataset.scopeAgent));
        });
        LeoAdminDom.all(
          "[data-view-link], [data-view], [data-go-view]"
        ).forEach(element => {
          const view = element.dataset.viewLink
            || element.dataset.view
            || element.dataset.goView;
          element.classList.toggle(
            "d-none",
            !canAccessView(view)
          );
        });
        LeoAdminDom.all("[data-current-user-role]").forEach(element => {
          element.textContent = state.role;
        });
        const knowledgeChatAccess = canAccessView("knowledge-sources");
        $("enterprise-source-toolbar").classList.toggle("d-none", !knowledgeChatAccess);
        $("enterprise-knowledge-summary-panel").classList.toggle("d-none", !knowledgeChatAccess);
        syncManagementControls();
        LeoAdminDom.all("[data-user-role-option]").forEach(option => {
          const active = option.dataset.userRoleOption === state.role;
          option.classList.toggle("is-active", active);
          option.setAttribute("aria-pressed", active ? "true" : "false");
        });
      }
      function setRole(role) {
        if (!userRoles.includes(role)) return;
        state.role = role;
        state.permissions = rolePermissionPreset(role);
        try {
          window.localStorage.setItem(roleStorageKey, role);
        } catch (error) {
          console.warn("Unable to save dashboard role preference.", error);
        }
        startNewEnterpriseChat();
        state.enterpriseKnowledge.loaded = false;
        state.enterpriseKnowledge.error = "";
        applyRoleAccess();
        showView(state.view);
        toast(t("switchedLoginRole", {role}));
      }
      async function setLanguage(language) {
        state.language = language === "vi" ? "vi" : "en";
        try {
          window.localStorage.setItem(LANGUAGE_STORAGE_KEY, state.language);
        } catch (error) {
          console.warn("Unable to save dashboard language preference.", error);
        }
        window.LEO_UI_LANGUAGE = state.language;
        applyStaticTranslations();
        if (state.view === "overview") {
          if (state.overview) renderOverview(state.overview);
          else await loadOverview();
        } else if (moduleConfig[state.view]) {
          const config = moduleConfig[state.view];
          $("topbar-title").textContent = moduleTitle(config);
          $("page-title").textContent = moduleTitle(config);
          $("page-description").textContent = moduleDescription(config);
          renderFilterControls(moduleConfig[state.view]);
          await loadList();
        } else if (executiveConfig[state.view]) {
          const config = executiveConfig[state.view];
          $("topbar-title").textContent = t(config.titleKey);
          $("page-title").textContent = t(config.titleKey);
          $("page-description").textContent = t(config.descriptionKey);
          await loadExecutiveWorkspace();
        } else if (state.view === "customer-profiles") {
          $("topbar-title").textContent = t("customerProfile");
          $("page-title").textContent = t("customerProfile");
          $("page-description").textContent = t("customerProfilesDescription");
          await loadCustomerProfiles();
        } else {
          showView(state.view);
        }
      }
      const appendSession = (url) => {
        const parsed = new URL(url, location.origin);
        if (sessionId && sessionId !== "development") parsed.searchParams.set("sid", sessionId);
        return parsed.pathname + parsed.search;
      };
      async function api(path, options = {}) {
        const response = await fetch(appendSession(path), {
          ...options,
          cache: "no-store",
          headers: {
            "Accept": "application/json",
            "X-Dashboard-Role": state.role,
            ...(options.body && !(options.body instanceof FormData)
              ? {"Content-Type":"application/json"} : {}),
            ...(options.headers || {})
          }
        });
        const payload = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(payload.detail || t("requestFailed", {status: response.status}));
        return payload;
      }
      function showError(message) {
        const box = $("page-error");
        box.textContent = message;
        box.classList.remove("d-none");
      }
      function clearError() { $("page-error").classList.add("d-none"); }
      const enterpriseChat = new window.LeoEnterpriseChatController({
        state,
        dom: window.LeoAdminDom,
        api,
        apiBase,
        userRoles,
        translate: t,
        humanize,
        clearError,
        showError,
      });
      const enterpriseSources = new window.LeoEnterpriseKnowledgeSourceController({
        state,
        dom: window.LeoAdminDom,
        api,
        apiBase,
        translate: t,
        escapeHtml,
        humanize,
        canAccess: () => canAccessView("knowledge-sources"),
      });
      const enterpriseSourceSubtitle = source => enterpriseSources.subtitle(source);
      const renderEnterpriseSourceSelection = () => enterpriseSources.renderSelection();
      const renderEnterpriseSourcePicker = () => enterpriseSources.renderPicker();
      const setEnterpriseSourcePicker = open => enterpriseSources.setPickerOpen(open);
      const loadEnterpriseKnowledgeSources = () => enterpriseSources.load();
      const sendEnterpriseQuestion = agentType => enterpriseChat.send(agentType);
      const startNewEnterpriseChat = () => enterpriseChat.startNew();
      async function loadDashboardUsers() {
        clearError();
        const status = $("user-management-state");
        const table = $("user-management-table-wrap");
        status.textContent = t("loadingRecords");
        status.classList.remove("d-none");
        table.classList.add("d-none");
        try {
          state.users = await api("/api/v1/dashboard-users");
          $("user-management-body").innerHTML = state.users.map(user => {
            const initials = user.display_name
              .split(/\s+/)
              .filter(Boolean)
              .slice(-2)
              .map(part => part[0])
              .join("")
              .toUpperCase();
            return `
            <tr>
              <td>
                <div class="user-management-person">
                  <span class="user-management-avatar" aria-hidden="true">${escapeHtml(initials || "—")}</span>
                  <div class="min-w-0">
                    <strong>${escapeHtml(user.display_name)}</strong>
                    <div class="small text-secondary text-truncate">${escapeHtml(user.email)}</div>
                  </div>
                </div>
              </td>
              <td><span class="user-management-username"><i class="bi bi-at" aria-hidden="true"></i>${escapeHtml(user.username)}</span></td>
              <td><span class="badge user-management-role"><i class="bi bi-person-badge me-1" aria-hidden="true"></i>${escapeHtml(user.role)}</span></td>
              <td>
                <span class="badge ${user.is_active ? "text-bg-success" : "text-bg-secondary"}">
                  <i class="bi ${user.is_active ? "bi-check-circle" : "bi-dash-circle"} me-1" aria-hidden="true"></i>
                  ${escapeHtml(t(user.is_active ? "active" : "inactive"))}
                </span>
              </td>
              <td class="text-end">
                <button class="btn btn-sm btn-outline-secondary user-management-edit" type="button"
                  data-edit-dashboard-user="${user.id}" title="${escapeHtml(t("editUser"))}">
                  <i class="bi bi-pencil-square me-1" aria-hidden="true"></i>${escapeHtml(t("editUser"))}
                </button>
              </td>
            </tr>`;
          }).join("");
          table.classList.remove("d-none");
          status.classList.add("d-none");
          LeoAdminDom.all("[data-edit-dashboard-user]", $("user-management-body"))
            .forEach(button => {
              button.addEventListener("click", () => {
                const user = state.users.find(item => item.id === Number(button.dataset.editDashboardUser));
                if (user) openDashboardUserModal(user);
              });
            });
        } catch (error) {
          status.textContent = t("userManagementFailed", {message: error.message});
          showError(status.textContent);
        }
      }
      function collectDashboardPermissions() {
        return Object.fromEntries(
          LeoAdminDom.all("[data-permission-view]", $("dashboard-user-permissions"))
            .map(viewCheckbox => {
              const entity = viewCheckbox.dataset.permissionView;
              const manageCheckbox = LeoAdminDom.one(
                `[data-permission-manage="${entity}"]`,
                $("dashboard-user-permissions")
              );
              const view = viewCheckbox.checked;
              return [entity, {view, manage: view && manageCheckbox.checked}];
            })
        );
      }
      function renderDashboardPermissions(permissions) {
        const normalized = Object.keys(permissions || {}).length
          ? permissions
          : rolePermissionPreset($("dashboard-user-role").value);
        $("dashboard-user-permissions").innerHTML = permissionEntities.map(
          ([entity, labelKey, icon]) => {
            const actions = normalized[entity] || {view: false, manage: false};
            const manageSupported = [
              "legal-entities", "projects", "units", "opportunities",
              "customer-profiles", "knowledge-sources", "user-management"
            ].includes(entity);
            return `
              <tr>
                <td>
                  <div class="permission-entity">
                    <span class="permission-entity-icon"><i class="bi ${icon}" aria-hidden="true"></i></span>
                    <span>${escapeHtml(t(labelKey))}</span>
                  </div>
                </td>
                <td class="text-center">
                  <div class="form-check form-switch permission-switch">
                    <input class="form-check-input" type="checkbox" role="switch"
                      data-permission-view="${entity}" ${actions.view ? "checked" : ""}
                      aria-label="${escapeHtml(`${t("viewAccess")}: ${t(labelKey)}`)}">
                  </div>
                </td>
                <td class="text-center">
                  <div class="form-check form-switch permission-switch">
                    <input class="form-check-input" type="checkbox" role="switch"
                      data-permission-manage="${entity}"
                      ${actions.manage ? "checked" : ""}
                      ${manageSupported ? "" : "disabled"}
                      aria-label="${escapeHtml(`${t("manageAccess")}: ${t(labelKey)}`)}">
                  </div>
                </td>
              </tr>`;
          }
        ).join("");
        LeoAdminDom.all("[data-permission-view]", $("dashboard-user-permissions"))
          .forEach(viewCheckbox => {
            viewCheckbox.addEventListener("change", () => {
              const manageCheckbox = LeoAdminDom.one(
                `[data-permission-manage="${viewCheckbox.dataset.permissionView}"]`,
                $("dashboard-user-permissions")
              );
              if (!viewCheckbox.checked) manageCheckbox.checked = false;
            });
          });
        LeoAdminDom.all("[data-permission-manage]", $("dashboard-user-permissions"))
          .forEach(manageCheckbox => {
            manageCheckbox.addEventListener("change", () => {
              if (!manageCheckbox.checked) return;
              const viewCheckbox = LeoAdminDom.one(
                `[data-permission-view="${manageCheckbox.dataset.permissionManage}"]`,
                $("dashboard-user-permissions")
              );
              viewCheckbox.checked = true;
            });
          });
      }
      function openDashboardUserModal(user = null) {
        const isEdit = Boolean(user);
        $("dashboard-user-id").value = user?.id || "";
        $("dashboard-user-name").value = user?.display_name || "";
        $("dashboard-user-email").value = user?.email || "";
        $("dashboard-user-username").value = user?.username || "";
        $("dashboard-user-username").disabled = isEdit;
        $("dashboard-user-role").value = user?.role || "Sales";
        $("dashboard-user-active").checked = user?.is_active ?? true;
        $("dashboard-user-active").disabled = !isEdit;
        $("dashboard-user-password").value = "";
        $("dashboard-user-password").required = !isEdit;
        $("dashboard-user-password-hint").textContent = isEdit
          ? t("passwordOptionalHint")
          : "";
        $("dashboard-user-modal-title").textContent = t(isEdit ? "editUser" : "addUser");
        renderDashboardPermissions(user?.permissions);
        bootstrap.Modal.getOrCreateInstance($("dashboard-user-modal")).show();
      }
      async function saveDashboardUser(event) {
        event.preventDefault();
        const id = $("dashboard-user-id").value;
        const password = $("dashboard-user-password").value;
        const payload = {
          display_name: $("dashboard-user-name").value,
          email: $("dashboard-user-email").value,
          role: $("dashboard-user-role").value,
          permissions: collectDashboardPermissions(),
        };
        if (id) {
          payload.is_active = $("dashboard-user-active").checked;
          if (password) payload.password = password;
        } else {
          payload.username = $("dashboard-user-username").value;
          payload.password = password;
        }
        const button = $("dashboard-user-save");
        button.disabled = true;
        try {
          await api(
            id ? `/api/v1/dashboard-users/${id}` : "/api/v1/dashboard-users",
            {method: id ? "PATCH" : "POST", body: JSON.stringify(payload)}
          );
          bootstrap.Modal.getInstance($("dashboard-user-modal"))?.hide();
          toast(t("userSaved"));
          await loadDashboardUsers();
        } catch (error) {
          showError(error.message);
        } finally {
          button.disabled = false;
        }
      }
      function toast(message, tone = "success") {
        const element = $("app-toast");
        element.classList.toggle("text-bg-danger", tone === "danger");
        element.classList.toggle("text-bg-success", tone === "success");
        $("app-toast-body").textContent = message;
        bootstrap.Toast.getOrCreateInstance(element, { delay: 4200 }).show();
      }
      function chip(value, tone) {
        const icon = statusIcon(value);
        return `<span class="badge rounded-pill ${tone || "text-bg-light"} border fw-normal status-icon"><i class="bi ${icon}" aria-hidden="true"></i>${escapeHtml(humanize(value))}</span>`;
      }
      function statusIcon(value) {
        if (["approved","active","completed","verified","fresh","selling"].includes(value)) return "bi-check-circle-fill";
        if (["pending","pending_review","processing","queued","screening","under_review","hold"].includes(value)) return "bi-hourglass-split";
        if (["rejected","failed","conflicting","withdrawn","expired"].includes(value)) return "bi-exclamation-circle-fill";
        return "bi-circle";
      }
      function statusTone(value) {
        if (["approved","active","completed","verified","fresh","selling"].includes(value)) return "green";
        if (["pending","pending_review","processing","queued","screening","under_review","hold"].includes(value)) return "amber";
        if (["rejected","failed","conflicting","withdrawn","expired"].includes(value)) return "red";
        return "blue";
      }

      function renderOverview(data) {
        state.overview = data;
        $("tenant-name-sidebar").textContent = data.tenant_name;
        $("overview-updated").textContent = t("liveAggregates", {
          date: formatDate(data.as_of)
        });
        const stats = [
          ["legal-entities", "bi-buildings", data.counts.legal_entities, t("legalEntities"), t("verifiedStructure"), "blue"],
          ["projects", "bi-buildings-fill", data.counts.projects, t("project"), t("portfolioProjects"), "violet"],
          ["units", "bi-houses", data.counts.active_units, `${t("unit")} (${humanize("active")})`, t("total", {count: compactNumber(data.counts.units)}), "cyan"],
          ["opportunities", "bi-bullseye", data.counts.investment_opportunities, t("investmentOpportunities"), t("investmentPipeline"), "amber"],
          ["knowledge-sources", "bi-journal-check", data.counts.knowledge_sources, t("knowledgeSources"), t("chunksCount", {count: compactNumber(data.counts.knowledge_chunks)}), "green"],
          ["customer-profiles", "bi-people", data.counts.customer_profiles, t("totalProfiles"), t("customerIntelligence"), "violet"],
          ["surveys", "bi-ui-checks-grid", data.counts.surveys, t("totalSurveys"), t("publishedAndDraftSurveys"), "cyan"]
        ].filter(([view]) => canAccessView(view));
        $("stat-cards").innerHTML = stats.map(([view, icon, rawValue, label, meta, tone]) => `
          <button class="overview-stat-card overview-stat-${tone}" type="button" data-go-view="${view}">
            <span class="overview-stat-icon"><i class="bi ${icon}" aria-hidden="true"></i></span>
            <span class="overview-stat-value">${compactNumber(rawValue)}</span>
            <span class="overview-stat-label">${escapeHtml(label)}</span>
            <span class="overview-stat-meta">${escapeHtml(meta || t("openWorkspace"))}</span>
            <i class="bi bi-arrow-up-right overview-stat-arrow" aria-hidden="true"></i>
          </button>`).join("");
        const sourceTotal = data.counts.knowledge_sources || 0;
        const indexed = data.governance.ingestion.active || 0;
        const processing = (data.governance.ingestion.pending || 0)
          + (data.governance.ingestion.processing || 0);
        const failed = data.governance.ingestion.failed || 0;
        const indexedRate = sourceTotal ? Math.round(indexed / sourceTotal * 100) : 0;
        const processingRate = sourceTotal ? processing / sourceTotal * 100 : 0;
        const failedRate = sourceTotal ? failed / sourceTotal * 100 : 0;
        const widthClass = (value) => `width-${Math.max(0, Math.min(100, Math.round(value / 10) * 10))}`;
        const modules = [
          ["legal-entities","bi-buildings",t("legalEntities"),t("legalEntitiesModuleDescription"),t("recordsCount", {count: compactNumber(data.counts.legal_entities)})],
          ["projects","bi-layers",t("projectsUnits"),t("projectsModuleDescription"),t("activeUnitsCount", {count: compactNumber(data.counts.active_units)})],
          ["units","bi-box-seam",t("unitInventory"),t("unitsDescription"),t("activeUnitsCount", {count: compactNumber(data.counts.active_units)})],
          ["opportunities","bi-bullseye",t("investmentOpportunities"),t("opportunitiesModuleDescription"),t("recordsCount", {count: compactNumber(data.counts.investment_opportunities)})],
          ["metrics","bi-bar-chart",t("kpiCatalog"),t("metricsModuleDescription"),t("sourceDrivenSnapshots")],
          ["knowledge-sources","bi-graph-up-arrow",t("knowledgeSourceAnalytics"),t("knowledgeSourceAnalyticsDescription"),t("knowledgeSourceAnalyticsSummary", {
            indexed: compactNumber(indexed),
            total: compactNumber(sourceTotal),
            chunks: compactNumber(data.counts.knowledge_chunks),
          }),"analytics",indexedRate]
        ].filter(([view]) => canAccessView(view));
        $("core-data-cards").innerHTML = modules.map(([view,icon,title,desc,meta,variant,rate]) => `
          <button class="overview-module-card ${variant ? `overview-module-${variant}` : ""}" type="button" data-go-view="${view}">
            <span class="module-icon"><i class="bi ${icon}" aria-hidden="true"></i></span>
            <span class="overview-module-card-body">
              <span class="overview-module-title"><span>${escapeHtml(title)}</span><i class="bi bi-arrow-up-right" aria-hidden="true"></i></span>
              <span class="overview-module-description">${escapeHtml(desc)}</span>
              <span class="overview-module-footer">
                <span class="overview-module-meta">${escapeHtml(meta)}</span>
                ${variant === "analytics"
                  ? `<span class="overview-module-rate">${compactNumber(rate)}%</span>`
                  : `<i class="bi bi-chevron-right" aria-hidden="true"></i>`}
              </span>
              ${variant === "analytics" ? `<span class="overview-module-progress" aria-label="${escapeHtml(t("indexedSourceRate", {rate}))}"><span class="${widthClass(rate)}"></span></span>` : ""}
            </span>
          </button>`).join("");
        $("governance-health").innerHTML = `
          <div class="governance-health-heading">
            <span class="governance-health-score">
              <i class="bi bi-search-heart" aria-hidden="true"></i>
              <span>
                <small>${escapeHtml(t("searchIndexHealth"))}</small>
                <strong>${indexedRate}%</strong>
              </span>
            </span>
            <span class="governance-health-status ${indexedRate === 100 ? "is-complete" : failed ? "is-attention" : "is-progress"}">
              ${escapeHtml(t(indexedRate === 100 ? "indexHealthy" : failed ? "indexNeedsAttention" : "indexUpdating"))}
            </span>
          </div>
          <div class="governance-health-track ${indexedRate === 100 ? "is-complete" : ""}" aria-label="${escapeHtml(t("indexedSourceRate", {rate: indexedRate}))}" role="img">
            <span class="governance-health-ready ${widthClass(indexedRate)}"></span>
            <span class="governance-health-processing ${widthClass(processingRate)}"></span>
            <span class="governance-health-failed ${widthClass(failedRate)}"></span>
          </div>
          <div class="governance-health-legend">
            <span><i class="bi bi-circle-fill text-success" aria-hidden="true"></i><span>${escapeHtml(t("indexedSources"))}</span><strong>${compactNumber(indexed)}</strong></span>
            <span><i class="bi bi-circle-fill text-warning" aria-hidden="true"></i><span>${escapeHtml(t("indexingInProgress"))}</span><strong>${compactNumber(processing)}</strong></span>
            <span><i class="bi bi-circle-fill text-danger" aria-hidden="true"></i><span>${escapeHtml(t("needsAttention"))}</span><strong>${compactNumber(failed)}</strong></span>
          </div>`;
        $("governance-totals").innerHTML = [
          [t("sources"),data.counts.knowledge_sources,"blue","bi-book"],
          [t("chunks"),data.counts.knowledge_chunks,"blue","bi-collection"]
        ].map(([label,value,tone,icon]) => `<div class="governance-summary-card" data-tone="${tone}">
          <i class="bi ${icon}" aria-hidden="true"></i><strong>${compactNumber(value)}</strong><small>${escapeHtml(label)}</small>
        </div>`).join("");
        const row = (label, icon, values) => `
          <div class="governance-row">
            <div class="governance-label fw-semibold small"><i class="bi ${icon} me-1 text-secondary" aria-hidden="true"></i>${label}</div>
            <div class="d-flex flex-wrap gap-1">${values.map(([value,count,filter,tone]) => `<button class="status-chip" data-go-filter="${filter}" data-tone="${tone}" type="button"><i class="bi ${statusIcon(value)}" aria-hidden="true"></i>${escapeHtml(humanize(value))} <strong>${compactNumber(count)}</strong></button>`).join("")}</div>
            <i class="bi bi-chevron-right text-secondary" aria-hidden="true"></i>
          </div>`;
        const dimension = (bucket, keys, name) => keys.map(key => [key, bucket[key] || 0, `${name}:${key}`, statusTone(key)]);
        $("governance-rows").innerHTML =
          row(t("visibility"),"bi-eye",dimension(data.governance.visibility,["internal","partner","public"],"visibility_scope")) +
          row(t("contentApproval"),"bi-clipboard-check",dimension(data.governance.approval,["draft","pending_review","approved","rejected","expired","withdrawn"],"approval_status")) +
          row(t("ingestion"),"bi-arrow-repeat",dimension(data.governance.ingestion,["pending","processing","active","failed","archived"],"status")) +
          row(t("qualityCompliance"),"bi-shield-check",[
            [t("versioning"),data.governance.versioned,"quality:versioning","blue"],
            [t("effectiveDates"),data.governance.effective_dated,"quality:effective-dated","blue"],
            [t("citations"),data.governance.with_citations,"quality:citations","blue"],
            [t("auditTrail"),data.governance.with_audit,"quality:audit","green"]
          ]);
        $("recent-activity").innerHTML = data.recent_activity.length ? data.recent_activity.map(item => `
          <div class="activity-item d-flex gap-3 align-items-start">
            <i class="bi bi-check-circle-fill text-success mt-1" aria-hidden="true"></i>
            <div class="min-w-0">
              <div class="small"><strong>${escapeHtml(item.actor_subject)}</strong> · ${escapeHtml(humanize(item.action))}</div>
              <div class="small text-secondary text-truncate">${escapeHtml(humanize(item.entity_type))} · ${formatDate(item.occurred_at)}</div>
            </div>
          </div>`).join("") : `<div class="py-4 text-center text-secondary"><i class="bi bi-clock d-block fs-3 mb-2" aria-hidden="true"></i>${escapeHtml(t("noAuditActivity"))}</div>`;
        bindViewActions();
        applyRoleAccess();
        $("overview-loading").classList.add("d-none");
        $("overview-content").classList.remove("d-none");
        LeoAdminDom.one(".hero + #page-error")?.scrollIntoView?.({block:"nearest"});
      }

      async function loadOverview({refresh = false} = {}) {
        clearError();
        try {
          renderOverview(await api(
            `${apiBase}/overview${refresh ? "?refresh=true" : ""}`
          ));
        }
        catch (error) {
          showError(t("unableOverview", {message: error.message}));
          $("overview-loading").innerHTML = `<div class="alert alert-warning m-4">${escapeHtml(t("noTenantData", {message: error.message}))}</div>`;
        }
      }

      function renderFilterControls(config) {
        $("list-filter-controls").innerHTML = config.filters.map(([key,labelKey,options]) => `
          <div class="record-list-filter">
            <i class="bi ${filterIcon(key)}" aria-hidden="true"></i>
            <label class="visually-hidden" for="filter-${key}">${escapeHtml(t(labelKey))}</label>
            <select id="filter-${key}" class="form-select" name="${escapeHtml(key)}" aria-label="${escapeHtml(t(labelKey))}">
              <option value="">${escapeHtml(state.view === "work-runs" && key === "status"
                ? t("allStatuses")
                : t("allFilters", {label: t(labelKey).toLocaleLowerCase(locale())}))}</option>
              ${options.map(v => `<option value="${escapeHtml(v)}" ${state.filters[key] === v || state.quickFilters[key] === v ? "selected" : ""}>${escapeHtml(humanize(v))}</option>`).join("")}
            </select>
          </div>`).join("");
      }
      function renderKnowledgeSourceSummary(data) {
        const ingestion = data.governance?.ingestion || {};
        const metrics = [
          {status: "all", icon: "bi-collection", tone: "blue", label: t("knowledgeSourcesTotal"), value: data.counts.knowledge_sources},
          {status: "active", icon: "bi-database-check", tone: "green", label: t("indexedSources"), value: ingestion.active || 0},
          {status: "processing", icon: "bi-arrow-repeat", tone: "cyan", label: t("indexingNow"), value: ingestion.processing || 0},
          {status: "pending", icon: "bi-hourglass-split", tone: "amber", label: t("waitingToIndex"), value: ingestion.pending || 0},
          {status: "failed", icon: "bi-exclamation-triangle", tone: "red", label: t("needsAttention"), value: ingestion.failed || 0},
          {status: null, icon: "bi-grid-3x3-gap", tone: "violet", label: t("indexedChunks"), value: data.counts.knowledge_chunks},
        ];
        const container = $("knowledge-source-metrics");
        container.innerHTML = metrics.map(metric => {
          const value = compactNumber(metric.value || 0);
          const content = `
            <span class="knowledge-source-metric-icon"><i class="bi ${metric.icon}" aria-hidden="true"></i></span>
            <span class="knowledge-source-metric-copy">
              <strong>${value}</strong>
              <small>${escapeHtml(metric.label)}</small>
            </span>`;
          return metric.status === null
            ? `<div class="knowledge-source-metric" data-tone="${metric.tone}">${content}</div>`
            : `<button class="knowledge-source-metric" data-tone="${metric.tone}" type="button"
                data-knowledge-status="${metric.status}"
                aria-label="${escapeHtml(t("filterKnowledgeSources", {label: metric.label, count: value}))}">
                ${content}<i class="bi bi-arrow-up-right knowledge-source-metric-arrow" aria-hidden="true"></i>
              </button>`;
        }).join("");
        LeoAdminDom.all("[data-knowledge-status]", container).forEach(button => {
          button.addEventListener("click", () => {
            state.page = 1;
            state.filters = {};
            state.quickFilters = button.dataset.knowledgeStatus === "all"
              ? {}
              : {status: button.dataset.knowledgeStatus};
            loadList();
          });
        });
        $("knowledge-source-workspace").setAttribute("aria-busy", "false");
        bindViewActions();
        applyRoleAccess();
      }
      async function loadKnowledgeSourceSummary() {
        const workspace = $("knowledge-source-workspace");
        workspace.classList.remove("d-none");
        workspace.setAttribute("aria-busy", "true");
        try {
          if (!state.knowledgeOverviewPromise && !state.overview) {
            state.knowledgeOverviewPromise = api(`${apiBase}/overview`).then(data => {
              state.overview = data;
              return data;
            }).finally(() => {
              state.knowledgeOverviewPromise = null;
            });
          }
          const data = state.overview || await state.knowledgeOverviewPromise;
          if (state.view === "knowledge-sources") {
            renderKnowledgeSourceSummary(data);
          }
        } catch (error) {
          if (state.view !== "knowledge-sources") return;
          workspace.setAttribute("aria-busy", "false");
          $("knowledge-source-metrics").innerHTML = `
            <div class="alert alert-warning mb-0 knowledge-source-metrics-error" role="alert">
              <i class="bi bi-exclamation-circle me-1" aria-hidden="true"></i>
              ${escapeHtml(t("knowledgeMetricsUnavailable", {message: error.message}))}
            </div>`;
        }
      }
      function renderProcessingJobSummary(result) {
        const counts = {
          all: result.total || 0,
          queued: 0,
          running: 0,
          completed: 0,
          failed: 0,
        };
        (result.items || []).forEach(job => {
          if (Object.prototype.hasOwnProperty.call(counts, job.status)) {
            counts[job.status] += 1;
          }
        });
        const metrics = [
          {status: "all", icon: "bi-list-check", tone: "blue", label: t("allProcessingJobs"), value: counts.all},
          {status: "queued", icon: "bi-hourglass-split", tone: "amber", label: t("queuedJobs"), value: counts.queued},
          {status: "running", icon: "bi-arrow-repeat", tone: "blue", label: t("runningJobs"), value: counts.running},
          {status: "completed", icon: "bi-check-circle", tone: "green", label: t("completedJobs"), value: counts.completed},
          {status: "failed", icon: "bi-exclamation-triangle", tone: "red", label: t("failedJobs"), value: counts.failed},
        ];
        $("processing-job-metrics").innerHTML = metrics.map(metric => `
          <button class="processing-job-metric" data-tone="${metric.tone}" type="button"
            data-processing-status="${metric.status}"
            aria-label="${escapeHtml(t("filterProcessingJobs", {label: metric.label, count: compactNumber(metric.value)}))}">
            <span class="processing-job-metric-icon"><i class="bi ${metric.icon}" aria-hidden="true"></i></span>
            <span class="processing-job-metric-copy">
              <strong>${compactNumber(metric.value)}</strong>
              <small>${escapeHtml(metric.label)}</small>
            </span>
          </button>`).join("");
        LeoAdminDom.all("[data-processing-status]", $("processing-job-metrics")).forEach(button => {
          button.addEventListener("click", () => {
            state.page = 1;
            state.filters = {};
            state.quickFilters = button.dataset.processingStatus === "all"
              ? {}
              : {status: button.dataset.processingStatus};
            loadList();
          });
        });
        $("processing-jobs-workspace").setAttribute("aria-busy", "false");
        bindViewActions();
        applyRoleAccess();
      }
      async function loadProcessingJobsSummary() {
        const workspace = $("processing-jobs-workspace");
        workspace.classList.remove("d-none");
        workspace.setAttribute("aria-busy", "true");
        try {
          const result = await api(`${apiBase}/resources/work-runs?page=1&page_size=100`);
          if (state.view === "work-runs") {
            renderProcessingJobSummary(result);
          }
        } catch (error) {
          if (state.view !== "work-runs") return;
          workspace.setAttribute("aria-busy", "false");
          $("processing-job-metrics").innerHTML = `
            <div class="alert alert-warning mb-0" role="alert">
              <i class="bi bi-exclamation-circle me-1" aria-hidden="true"></i>
              ${escapeHtml(t("processingMetricsUnavailable", {message: error.message}))}
            </div>`;
        }
      }
      function filterIcon(key) {
        if (key.includes("approval") || key.includes("verification")) return "bi-shield-check";
        if (key.includes("visibility") || key === "is_public") return "bi-eye";
        if (key.includes("inventory")) return "bi-box-seam";
        if (key.includes("status")) return "bi-circle-half";
        return "bi-funnel";
      }
      function columnIcon(key) {
        if (key.includes("updated") || key.endsWith("_at")) return "bi-clock-history";
        if (key.includes("status") || key.includes("approval")) return "bi-circle-half";
        if (key.includes("version") || key.includes("count") || key.includes("chunks")) return "bi-hash";
        if (key.includes("price") || key.includes("currency")) return "bi-currency-exchange";
        if (key.includes("location") || key === "city") return "bi-geo-alt";
        if (key.includes("type") || key.includes("category")) return "bi-tag";
        if (key.includes("code")) return "bi-upc-scan";
        if (key.includes("entity") || key.includes("owner")) return "bi-buildings";
        return "bi-grid";
      }
      function recordIdentity(config, record, value, index) {
        const secondaryKey = config.columns[1]?.[0];
        let secondary = secondaryKey ? record[secondaryKey] : "";
        if (state.view === "work-runs") {
          secondary = record.work_type === "knowledge_ingestion"
            ? (record.source_file_name || "")
            : humanize(record.work_type);
          value = record.work_type === "knowledge_ingestion"
            ? (record.source_name || record.source_file_name || processingOperationName(record))
            : processingOperationName(record);
        } else if (state.view === "units") {
          secondary = unitProjectLabel(record);
        }
        return `
          <button class="record-identity" type="button" data-record-index="${index}"
            aria-label="${escapeHtml(t("viewRecord", {record: value || t("record")}))}">
            ${recordImage(record)
              ? `<span class="record-avatar record-avatar-image"><img src="${escapeHtml(recordImage(record))}" alt="" loading="lazy"></span>`
              : `<span class="record-avatar"><i class="bi ${config.icon || "bi-file-earmark-text"}" aria-hidden="true"></i></span>`}
            <span class="min-w-0">
              <strong>${escapeHtml(value == null || value === "" ? "—" : value)}</strong>
              <small>${escapeHtml(secondary == null || secondary === "" ? moduleTitle(config) : secondary)}</small>
            </span>
          </button>`;
      }
      function cellValue(key, value) {
        if (key.endsWith("_at") || key === "occurred_at") return escapeHtml(formatDate(value));
        if (key.includes("status") || key === "status") return chip(value);
        if (typeof value === "boolean") return escapeHtml(humanize(String(value)));
        if (typeof value === "number" || ["value","asking_price"].includes(key)) return escapeHtml(compactNumber(value));
        if (Array.isArray(value)) return `<span class="badge text-bg-light border"><i class="bi bi-list-ul me-1" aria-hidden="true"></i>${compactNumber(value.length)} ${escapeHtml(t("items"))}</span>`;
        if (value && typeof value === "object") {
          const count = Object.keys(value).length;
          return `<span class="badge text-bg-light border"><i class="bi bi-layout-text-window-reverse me-1" aria-hidden="true"></i>${compactNumber(count)} ${escapeHtml(t("fields"))}</span>`;
        }
        return escapeHtml(value == null || value === "" ? "—" : value);
      }
      function unitProjectLabel(record) {
        const project = state.projectLookup.get(String(record.project_id));
        return project?.project_code
          ? `${project.project_code} · ${project.name || ""}`.trim()
          : project?.name || record.project_name || t("unknownProject");
      }
      function unitChoiceLabel(key, value) {
        if (value == null || value === "") return t("missingValue");
        const translationKey = `${key}Option_${value}`;
        const translated = t(translationKey);
        return translated === translationKey ? humanize(value) : translated;
      }
      function unitInventoryStatusChip(value) {
        const labels = {
          draft: ["unitStatus_draft", "bi-pencil"],
          available: ["unitStatus_available", "bi-circle-fill"],
          hold: ["unitStatus_hold", "bi-pause-circle-fill"],
          reserved: ["unitStatus_reserved", "bi-bookmark-check-fill"],
          booking: ["unitStatus_booking", "bi-calendar-check-fill"],
          contracted: ["unitStatus_contracted", "bi-file-earmark-check-fill"],
          sold: ["unitStatus_sold", "bi-circle-fill"],
          blocked: ["unitStatus_blocked", "bi-slash-circle-fill"],
          withdrawn: ["unitStatus_withdrawn", "bi-arrow-counterclockwise"],
        };
        const [labelKey, icon] = labels[value] || [value, "bi-circle"];
        return `<span class="unit-status-chip unit-status-${escapeHtml(value || "draft")}"><i class="bi ${icon}" aria-hidden="true"></i>${escapeHtml(t(labelKey))}</span>`;
      }
      function unitCellValue(key, value, record) {
        if (key === "project_id") {
          return `<span class="unit-project-name">${escapeHtml(unitProjectLabel(record))}</span>`;
        }
        if (key === "unit_type") {
          return `<span class="unit-type-label">${escapeHtml(unitChoiceLabel("unit_type", value))}</span>`;
        }
        if (key === "inventory_status") return unitInventoryStatusChip(value);
        if (key === "list_price") {
          return `<span class="unit-price">${escapeHtml(formatMoney(value, record.currency || "VND"))}</span>`;
        }
        if (key === "status_as_of") {
          return `<span class="unit-status-date"><i class="bi bi-calendar3" aria-hidden="true"></i>${escapeHtml(formatDate(value))}</span>`;
        }
        if (key === "version") {
          return `<span class="unit-version"><i class="bi bi-layers" aria-hidden="true"></i>${escapeHtml(value ?? 1)}</span>`;
        }
        if (key === "block_code") {
          return `<span class="unit-block-code">${escapeHtml(value || "—")}</span>`;
        }
        return cellValue(key, value);
      }
      async function loadProjectLookup(signal) {
        if (state.projectLookup.size) return state.projectLookup;
        const response = await api(`${apiBase}/resources/projects?page=1&page_size=100`, {
          signal,
        });
        state.projectLookup = new Map(
          response.items.map(project => [String(project.id), project])
        );
        return state.projectLookup;
      }
      function syncManagementControls() {
        const manageable = Boolean(managementConfig[state.view] && canManageCurrentView());
        const knowledgeSources = state.view === "knowledge-sources";
        $("new-record").classList.toggle("d-none", !manageable);
        $("import-records").classList.toggle("d-none", !manageable);
        LeoAdminDom.one("span", $("import-records")).textContent = t(
          knowledgeSources ? "uploadKnowledgeDocument" : "importData"
        );
        LeoAdminDom.one("span", $("new-record")).textContent = t(
          knowledgeSources ? "addKnowledgeSource" : "addRecord"
        );
        LeoAdminDom.one("i", $("import-records")).className =
          `bi ${knowledgeSources ? "bi-cloud-arrow-up" : "bi-upload"} me-1`;
        $("import-records").classList.toggle("btn-primary", knowledgeSources);
        $("import-records").classList.toggle("btn-outline-primary", !knowledgeSources);
        $("new-record").classList.toggle("btn-primary", !knowledgeSources);
        $("new-record").classList.toggle("btn-outline-primary", knowledgeSources);
        const profileManage = canManageCustomerProfiles();
        $("customer-profiles-new").classList.toggle("d-none", !profileManage);
        $("customer-profiles-import").classList.toggle("d-none", !profileManage);
      }
      function formValue(value) {
        if (value == null) return "";
        if (typeof value === "object") return JSON.stringify(value, null, 2);
        return String(value);
      }
      function recordImage(record) {
        return recordImages(record)[0] || "";
      }
      function recordImages(record) {
        const attributes = record?.attributes;
        const candidates = attributes && typeof attributes === "object"
          ? [...(Array.isArray(attributes.image_gallery) ? attributes.image_gallery : []), attributes.image_data_url]
          : [];
        return [...new Set(candidates.filter(value =>
          typeof value === "string"
          && /^data:image\/(?:png|jpeg|webp);base64,/i.test(value)
        ))].slice(0, 8);
      }
      function attributesWithoutImage(attributes) {
        if (!attributes || typeof attributes !== "object") return attributes || {};
        const value = {...attributes};
        delete value.image_data_url;
        delete value.image_gallery;
        return value;
      }
      function formDateTimeValue(value) {
        if (!value) return "";
        const date = new Date(value);
        if (Number.isNaN(date.valueOf())) return "";
        const local = new Date(date.valueOf() - date.getTimezoneOffset() * 60000);
        return local.toISOString().slice(0, 16);
      }
      function relationDefinition(view, field) {
        if (field === "project_id") {
          return {
            resource: "projects",
            value: "id",
            label: record => record.project_code
              ? `${record.project_code} · ${record.name}`
              : record.name,
          };
        }
        if (field === "opportunity_id") {
          return {
            resource: "opportunities",
            value: "id",
            label: record => record.opportunity_code
              ? `${record.opportunity_code} · ${record.name}`
              : record.name,
          };
        }
        if (field === "legal_entity_code" || field === "parent_legal_entity_code") {
          return {
            resource: "legal-entities",
            value: "legal_entity_code",
            label: record => `${record.legal_entity_code} · ${record.legal_name}`,
          };
        }
        return null;
      }
      async function formRelationOptions(view, fields) {
        const definitions = fields
          .map(([, , type], index) => {
            if (type !== "relation") return null;
            return [fields[index][0], relationDefinition(view, fields[index][0])];
          })
          .filter((entry) => entry?.[1]);
        const options = {};
        await Promise.all(definitions.map(async ([field, definition]) => {
          try {
            const data = await api(
              `${apiBase}/resources/${definition.resource}?page=1&page_size=100`
            );
            options[field] = data.items.map(record => ({
              value: record[definition.value],
              label: definition.label(record),
            }));
          } catch (error) {
            options[field] = null;
            toast(
              t("relationLookupUnavailable", {
                field: t(field === "project_id" ? "project" : "legalEntity"),
                message: error.message,
              }),
              "danger"
            );
          }
        }));
        return options;
      }
      function renderRecordFormField(view, field, value, relationOptions, prefix = "record") {
        const [key, labelKey, type, required, defaultValue, choices] = field;
        const id = `${prefix}-${key}`;
        const current = value !== undefined && value !== null
          ? value
          : type === "datetime" && key === "status_as_of"
            ? new Date().toISOString()
            : defaultValue;
        const label = t(labelKey);
        const requiredAttribute = required ? "required" : "";
        if (type === "boolean") {
          return `<div class="col-md-6">
            <div class="data-form-check form-check form-switch">
              <input id="${id}" class="form-check-input" name="${key}" type="checkbox"
                role="switch" ${Boolean(current) ? "checked" : ""}>
              <label class="form-check-label" for="${id}">${escapeHtml(label)}</label>
            </div>
          </div>`;
        }
        let control;
        if (type === "select") {
          const hasLegacyValue = current != null
            && current !== ""
            && !choices.includes(String(current));
          const optionLabel = choice => {
            const translationKey = `${key}Option_${choice}`;
            const translated = t(translationKey);
            return translated === translationKey ? humanize(choice) : translated;
          };
          const renderChoice = choice =>
            `<option value="${escapeHtml(choice)}" ${String(current ?? "") === choice ? "selected" : ""}>${escapeHtml(optionLabel(choice))}</option>`;
          const options = key === "unit_type"
            ? [
                ["residentialUnits", ["apartment", "studio", "serviced_apartment", "duplex", "penthouse", "condotel", "townhouse", "semi_detached_house", "villa", "shophouse"]],
                ["commercialUnits", ["office", "retail_space", "restaurant"]],
                ["hospitalityIndustrialUnits", ["hotel_room", "warehouse", "factory"]],
                ["landUnits", ["land_plot"]],
              ].map(([groupKey, groupChoices]) =>
                `<optgroup label="${escapeHtml(t(groupKey))}">${groupChoices.filter(choice => choices.includes(choice)).map(renderChoice).join("")}</optgroup>`
              ).join("")
            : choices.map(renderChoice).join("");
          control = `<select id="${id}" class="form-select" name="${key}" ${requiredAttribute}>
            ${required ? "" : `<option value="">${escapeHtml(t("notSet"))}</option>`}
            ${hasLegacyValue
              ? `<option value="${escapeHtml(current)}" selected>${escapeHtml(optionLabel(current))} (${escapeHtml(t("existingValue"))})</option>`
              : ""}
            ${options}
          </select>`;
        } else if (type === "relation") {
          control = Array.isArray(relationOptions[key])
            ? `<select id="${id}" class="form-select" name="${key}" ${requiredAttribute}>
                <option value="">${escapeHtml(required ? t("selectOption") : t("notSet"))}</option>
                ${relationOptions[key].map(option =>
                  `<option value="${escapeHtml(option.value)}" ${String(current ?? "") === String(option.value) ? "selected" : ""}>${escapeHtml(option.label)}</option>`
                ).join("")}
              </select>`
            : `<input id="${id}" class="form-control" name="${key}" type="text"
                value="${escapeHtml(formValue(current))}" ${requiredAttribute}
                placeholder="${escapeHtml(t(field[0] === "project_id" ? "projectId" : "code"))}"
                maxlength="100">`;
        } else if (type === "textarea" || type === "json") {
          const jsonValue = type === "json" && (current == null || current === "")
            ? "{}"
            : formValue(current);
          control = `<textarea id="${id}" class="form-control ${type === "json" ? "font-monospace data-json-input" : ""}"
            name="${key}" rows="${type === "json" ? 5 : 3}" ${requiredAttribute}
            ${type === "json" ? 'spellcheck="false"' : ""}>${escapeHtml(jsonValue)}</textarea>`;
        } else {
          const inputType = type === "datetime" ? "datetime-local" : type;
          const inputValue = type === "datetime"
            ? formDateTimeValue(current)
            : formValue(current);
          control = `<input id="${id}" class="form-control" name="${key}" type="${inputType}"
            value="${escapeHtml(inputValue)}" ${requiredAttribute}
            ${type === "number" ? 'step="any"' : ""}
            ${key === "age" ? 'min="0" max="130"' : ""}
            maxlength="255">`;
        }
        const fullWidth = ["textarea", "json", "address"].includes(type);
        return `<div class="${fullWidth ? "col-12" : "col-md-6"}">
          <label class="form-label" for="${id}">${escapeHtml(label)}${required ? ' <span class="text-danger">*</span>' : ""}</label>
          ${control}
          ${key === "unit_type" ? `<div class="form-text">${escapeHtml(t("unitTypeHint"))}</div>` : ""}
          ${key === "orientation" ? `<div class="form-text">${escapeHtml(t("orientationHint"))}</div>` : ""}
        </div>`;
      }
      function recordEditorSections(view, fields) {
        const definitions = view === "projects"
          ? [
              ["projectBasics", "bi-building", ["project_code", "name", "legal_entity_code", "project_type"]],
              ["projectLifecycle", "bi-signpost-split", ["status", "sales_approval_status", "published_at"]],
              ["locationDetails", "bi-geo-alt", ["address", "district", "city", "region_id", "latitude", "longitude"]],
              ["projectStory", "bi-card-text", ["description"]],
              ["integrationDetails", "bi-diagram-3", ["source_system", "source_record_id", "source_updated_at"], true],
              ["advancedMetadata", "bi-braces-asterisk", ["attributes"], true],
            ]
          : [
              ["unitBasics", "bi-box-seam", ["unit_code", "project_id", "block_code", "floor_number", "unit_type"]],
              ["propertyDetails", "bi-house-check", ["bedroom_count", "bathroom_count", "net_area_m2", "gross_area_m2", "orientation", "view_description"]],
              ["pricingAvailability", "bi-cash-coin", ["list_price", "currency", "price_version", "inventory_status", "status_as_of", "is_public"]],
              ["integrationDetails", "bi-diagram-3", ["source_system", "source_record_id", "source_updated_at"], true],
              ["advancedMetadata", "bi-braces-asterisk", ["attributes"], true],
            ];
        return definitions.map(([titleKey, icon, names, collapsible]) => {
          const sectionFields = names
            .map(name => fields.find(field => field[0] === name))
            .filter(Boolean);
          return {titleKey, icon, fields: sectionFields, collapsible: Boolean(collapsible)};
        }).filter(section => section.fields.length);
      }
      function renderRecordEditorSections(view, fields, record, relationOptions) {
        if (!["projects", "units"].includes(view)) {
          return `<div class="row g-3">${fields.map(field =>
            renderRecordFormField(view, field, record?.[field[0]], relationOptions)
          ).join("")}</div>`;
        }
        return `<div class="record-form-sections">
          ${recordEditorSections(view, fields).map(section => {
            const body = `<div class="row g-3">${section.fields.map(field => {
              const value = field[0] === "attributes"
                ? attributesWithoutImage(record?.attributes)
                : record?.[field[0]];
              return renderRecordFormField(view, field, value, relationOptions);
            }).join("")}</div>`;
            return section.collapsible
              ? `<details class="record-form-section record-form-section-collapsible">
                  <summary><span><i class="bi ${section.icon}" aria-hidden="true"></i>${escapeHtml(t(section.titleKey))}</span><i class="bi bi-chevron-down" aria-hidden="true"></i></summary>
                  <div class="record-form-section-body">${body}</div>
                </details>`
              : `<section class="record-form-section">
                  <div class="record-form-section-heading"><i class="bi ${section.icon}" aria-hidden="true"></i><h4>${escapeHtml(t(section.titleKey))}</h4></div>
                  <div class="record-form-section-body">${body}</div>
                </section>`;
          }).join("")}
        </div>`;
      }
      function renderRecordImageUploader(view, record) {
        if (!["projects", "units"].includes(view)) return "";
        const multiple = view === "units";
        const image = recordImage(record);
        const images = recordImages(record);
        state.recordEditorImage = image;
        state.recordEditorImages = images;
        return `<section class="record-image-editor ${multiple ? "record-gallery-editor" : ""}" aria-labelledby="record-image-title">
          <div class="record-image-editor-copy">
            <span class="record-image-kicker">${escapeHtml(t("optionalMedia"))}</span>
            <h4 id="record-image-title">${escapeHtml(t(multiple ? "unitImageGallery" : "projectCoverImage"))}</h4>
            <p>${escapeHtml(t(multiple ? "unitImageGalleryHint" : "recordImageHint"))}</p>
            <div class="record-image-actions">
              <button class="btn btn-sm btn-primary" id="record-image-choose" type="button"><i class="bi bi-upload me-1" aria-hidden="true"></i>${escapeHtml(t(multiple ? "addImages" : "chooseImage"))}</button>
              <button class="btn btn-sm btn-outline-secondary ${images.length ? "" : "d-none"}" id="record-image-remove-all" type="button"><i class="bi bi-trash3 me-1" aria-hidden="true"></i>${escapeHtml(t(multiple ? "removeAllImages" : "removeImage"))}</button>
            </div>
            ${multiple ? `<small class="record-image-count">${escapeHtml(t("imageGalleryLimit", {count: images.length, max: 8}))}</small>` : ""}
            <input id="record-image-input" class="visually-hidden" type="file" accept="image/png,image/jpeg,image/webp" ${multiple ? "multiple" : ""}>
          </div>
          <div class="record-image-upload-area">
          <button class="record-image-preview ${images.length ? "has-image" : ""}" id="record-image-dropzone" type="button" aria-label="${escapeHtml(t(multiple ? "addImages" : "chooseImage"))}">
            ${images[0]
              ? `<img src="${escapeHtml(images[0])}" alt="${escapeHtml(recordName(record) || t("recordImage"))}">${multiple ? `<span class="record-image-cover-badge"><i class="bi bi-star-fill me-1" aria-hidden="true"></i>${escapeHtml(t("coverImage"))}</span>` : ""}`
              : `<i class="bi bi-images" aria-hidden="true"></i><strong>${escapeHtml(t(multiple ? "dropImagesHere" : "dropImageHere"))}</strong><small>${escapeHtml(t("imageFormatsHint"))}</small>`}
          </button>
          ${multiple ? `<div id="record-image-gallery" class="record-image-gallery">${recordGalleryItems(images)}</div>` : ""}
          </div>
        </section>`;
      }
      function recordGalleryItems(images) {
        return images.map((image, index) => `
          <article class="record-gallery-item ${index === 0 ? "is-cover" : ""}">
            <img src="${escapeHtml(image)}" alt="${escapeHtml(t("unitImageNumber", {number: index + 1}))}">
            <div class="record-gallery-item-actions">
              ${index > 0 ? `<button type="button" data-record-image-cover="${index}" title="${escapeHtml(t("setCoverImage"))}" aria-label="${escapeHtml(t("setCoverImage"))}"><i class="bi bi-star" aria-hidden="true"></i></button>` : ""}
              <button type="button" data-record-image-remove="${index}" title="${escapeHtml(t("removeImage"))}" aria-label="${escapeHtml(t("removeImage"))}"><i class="bi bi-trash3" aria-hidden="true"></i></button>
            </div>
            ${index === 0 ? `<span class="record-gallery-cover"><i class="bi bi-star-fill me-1" aria-hidden="true"></i>${escapeHtml(t("cover"))}</span>` : ""}
          </article>`).join("");
      }
      async function prepareRecordImage(file) {
        if (!file) return;
        if (!["image/png", "image/jpeg", "image/webp"].includes(file.type)) {
          throw new Error(t("invalidImageType"));
        }
        if (file.size > 10 * 1024 * 1024) {
          throw new Error(t("imageTooLarge"));
        }
        const source = await new Promise((resolve, reject) => {
          const reader = new FileReader();
          reader.onload = () => resolve(reader.result);
          reader.onerror = () => reject(new Error(t("imageReadError")));
          reader.readAsDataURL(file);
        });
        const image = await new Promise((resolve, reject) => {
          const preview = new Image();
          preview.onload = () => resolve(preview);
          preview.onerror = () => reject(new Error(t("invalidImage")));
          preview.src = source;
        });
        const scale = Math.min(1, 1400 / image.naturalWidth, 1050 / image.naturalHeight);
        const canvas = document.createElement("canvas");
        canvas.width = Math.max(1, Math.round(image.naturalWidth * scale));
        canvas.height = Math.max(1, Math.round(image.naturalHeight * scale));
        const context = canvas.getContext("2d");
        if (!context) throw new Error(t("imageReadError"));
        context.fillStyle = "#ffffff";
        context.fillRect(0, 0, canvas.width, canvas.height);
        context.drawImage(image, 0, 0, canvas.width, canvas.height);
        const result = canvas.toDataURL("image/jpeg", 0.74);
        if (result.length > 1100000) throw new Error(t("imageTooLargeAfterProcessing"));
        return result;
      }
      async function bindRecordImageUploader(view) {
        const input = $("record-image-input");
        if (!input) return;
        const multiple = view === "units";
        const choose = () => input.click();
        $("record-image-choose").addEventListener("click", choose);
        $("record-image-dropzone").addEventListener("click", choose);
        const render = () => {
          const images = multiple ? state.recordEditorImages : state.recordEditorImage ? [state.recordEditorImage] : [];
          const image = images[0] || "";
          const dropzone = $("record-image-dropzone");
          dropzone.classList.toggle("has-image", Boolean(image));
          dropzone.innerHTML = image
            ? `<img src="${escapeHtml(image)}" alt="${escapeHtml(t("recordImage"))}">${multiple ? `<span class="record-image-cover-badge"><i class="bi bi-star-fill me-1" aria-hidden="true"></i>${escapeHtml(t("coverImage"))}</span>` : ""}`
            : `<i class="bi bi-images" aria-hidden="true"></i><strong>${escapeHtml(t(multiple ? "dropImagesHere" : "dropImageHere"))}</strong><small>${escapeHtml(t("imageFormatsHint"))}</small>`;
          $("record-image-remove-all").classList.toggle("d-none", !images.length);
          if (multiple) {
            const gallery = $("record-image-gallery");
            gallery.innerHTML = recordGalleryItems(images);
            gallery.querySelectorAll("[data-record-image-remove]").forEach(button => {
              button.addEventListener("click", () => {
                state.recordEditorImages.splice(Number(button.dataset.recordImageRemove), 1);
                state.recordEditorImage = state.recordEditorImages[0] || null;
                render();
              });
            });
            gallery.querySelectorAll("[data-record-image-cover]").forEach(button => {
              button.addEventListener("click", () => {
                const [selected] = state.recordEditorImages.splice(Number(button.dataset.recordImageCover), 1);
                state.recordEditorImages.unshift(selected);
                state.recordEditorImage = selected;
                render();
              });
            });
            LeoAdminDom.one(".record-image-count", $("record-editor-form")).textContent =
              t("imageGalleryLimit", {count: images.length, max: 8});
          }
        };
        const selectFiles = async files => {
          const selected = [...(files || [])];
          if (!selected.length) return;
          if (multiple && state.recordEditorImages.length + selected.length > 8) {
            toast(t("tooManyImages", {max: 8}), "danger");
            return;
          }
          const saveButton = $("record-editor-save");
          saveButton.disabled = true;
          try {
            const prepared = await Promise.all(selected.map(prepareRecordImage));
            if (multiple) {
              state.recordEditorImages.push(...prepared);
              state.recordEditorImage = state.recordEditorImages[0] || null;
            } else {
              state.recordEditorImage = prepared[0] || null;
            }
            render();
            toast(t(multiple ? "imagesReady" : "imageReady"));
          } catch (error) {
            toast(error.message, "danger");
          } finally {
            saveButton.disabled = false;
          }
        };
        input.addEventListener("change", () => {
          selectFiles(input.files);
          input.value = "";
        });
        $("record-image-remove-all").addEventListener("click", () => {
          state.recordEditorImage = null;
          state.recordEditorImages = [];
          render();
        });
        const dropzone = $("record-image-dropzone");
        ["dragenter", "dragover"].forEach(eventName => dropzone.addEventListener(eventName, event => {
          event.preventDefault();
          dropzone.classList.add("is-dragging");
        }));
        ["dragleave", "drop"].forEach(eventName => dropzone.addEventListener(eventName, event => {
          event.preventDefault();
          dropzone.classList.remove("is-dragging");
        }));
        dropzone.addEventListener("drop", event => selectFiles(event.dataTransfer?.files));
        render();
      }
      function collectRecordFormPayload(form, fields) {
        const payload = {};
        fields.forEach(([key, , type]) => {
          const control = form.elements.namedItem(key);
          if (!control || control.disabled) return;
          if (type === "boolean") {
            payload[key] = Boolean(control.checked);
            return;
          }
          const raw = String(control.value || "").trim();
          if (type === "json") {
            if (!raw) payload[key] = {};
            else {
              try {
                payload[key] = JSON.parse(raw);
              } catch {
                control.classList.add("is-invalid");
                throw new Error(t("invalidJsonField", {field: t(fields.find(([name]) => name === key)?.[1] || key)}));
              }
            }
            return;
          }
          if (!raw) {
            payload[key] = null;
            return;
          }
          if (type === "number") payload[key] = Number(raw);
          else if (type === "datetime") payload[key] = new Date(raw).toISOString();
          else payload[key] = raw;
        });
        return payload;
      }
      function recordName(record) {
        return record?.name
          || record?.legal_name
          || record?.unit_code
          || record?.metric_code
          || t("record");
      }
      async function openRecordEditor(record = null) {
        const view = state.view;
        const config = managementConfig[view];
        if (!config || !canManageCurrentView()) return;
        $("record-modal").classList.toggle("unit-inventory-modal", view === "units");
        state.recordDetail = record;
        state.recordEditorMode = record ? "edit" : "create";
        const title = record
          ? t("editRecord", {record: recordName(record)})
          : t("addModuleRecord", {module: moduleTitle(moduleConfig[view])});
        $("record-modal-title").textContent = title;
        $("record-modal-subtitle").textContent =
          t("organizationDataFormHint", {module: moduleTitle(moduleConfig[view])});
        $("record-modal-body").innerHTML =
          `<div class="py-5 text-center text-secondary"><div class="spinner-border text-primary mb-3" aria-hidden="true"></div><div>${escapeHtml(t("loadingForm"))}</div></div>`;
        $("record-modal-actions").innerHTML =
          `<button class="btn btn-light border" type="button" data-bs-dismiss="modal">${escapeHtml(t("close"))}</button>`;
        bootstrap.Modal.getOrCreateInstance($("record-modal")).show();
        try {
          const relationOptions = await formRelationOptions(view, config.fields);
          if (view === "legal-entities" && relationOptions.parent_legal_entity_code && record) {
            relationOptions.parent_legal_entity_code =
              relationOptions.parent_legal_entity_code.filter(
                option => option.value !== record.legal_entity_code
              );
          }
          $("record-modal-body").innerHTML = `
            <form id="record-editor-form" class="data-management-form" novalidate>
              <div class="customer-profile-edit-heading">
                <span class="data-management-avatar"><i class="bi ${moduleConfig[view].icon}" aria-hidden="true"></i></span>
                <div><h3 class="h5 mb-1">${escapeHtml(title)}</h3><p class="text-secondary mb-0">${escapeHtml(t("requiredFieldsHint"))}</p></div>
              </div>
              ${renderRecordImageUploader(view, record)}
              ${renderRecordEditorSections(view, config.fields, record, relationOptions)}
              ${view === "units" && record
                ? `<input type="hidden" id="record-version" name="version" value="${escapeHtml(record.version ?? 1)}">`
                : ""}
            </form>`;
          $("record-modal-actions").innerHTML = `
            <button class="btn btn-outline-secondary" id="record-editor-cancel" type="button">
              ${escapeHtml(t("cancel"))}
            </button>
            <button class="btn btn-primary" id="record-editor-save" type="submit" form="record-editor-form">
              <i class="bi bi-check2 me-1" aria-hidden="true"></i>${escapeHtml(record ? t("saveChanges") : t("createRecord"))}
            </button>`;
          $("record-editor-form").addEventListener("submit", saveRecordEditor);
          await bindRecordImageUploader(view);
          $("record-editor-cancel").addEventListener("click", () => {
            if (record) openRecord(record);
            else bootstrap.Modal.getOrCreateInstance($("record-modal")).hide();
          });
          LeoAdminDom.one("input, select, textarea", $("record-editor-form"))?.focus();
        } catch (error) {
          $("record-modal-body").innerHTML =
            `<div class="alert alert-danger m-0">${escapeHtml(error.message)}</div>`;
        }
      }
      async function saveRecordEditor(event) {
        event.preventDefault();
        const form = event.currentTarget;
        if (!form.reportValidity()) return;
        const view = state.view;
        const config = managementConfig[view];
        const record = state.recordDetail;
        const saveButton = $("record-editor-save");
        saveButton.disabled = true;
        saveButton.innerHTML =
          `<span class="spinner-border spinner-border-sm me-1" aria-hidden="true"></span>${escapeHtml(t("saving"))}`;
        try {
          const payload = collectRecordFormPayload(form, config.fields);
          if (["projects", "units"].includes(view)) {
            payload.attributes = {
              ...(payload.attributes && typeof payload.attributes === "object" ? payload.attributes : {}),
            };
            if (view === "units") {
              if (state.recordEditorImages.length) {
                payload.attributes.image_gallery = state.recordEditorImages;
                payload.attributes.image_data_url = state.recordEditorImages[0];
              } else {
                delete payload.attributes.image_gallery;
                delete payload.attributes.image_data_url;
              }
            } else if (state.recordEditorImage) {
              payload.attributes.image_data_url = state.recordEditorImage;
            } else {
              delete payload.attributes.image_data_url;
            }
          }
          if (view === "units" && record) {
            payload.version = Number($("record-version").value);
          }
          const resource = moduleConfig[view].resource;
          const path = `${apiBase}/resources/${resource}`;
          await api(record ? `${path}/${encodeURIComponent(record.id)}` : path, {
            method: record ? "PATCH" : "POST",
            body: JSON.stringify(payload),
          });
          bootstrap.Modal.getOrCreateInstance($("record-modal")).hide();
          state.overview = null;
          await loadList();
          toast(record ? t("recordUpdated") : t("recordCreated"));
        } catch (error) {
          toast(error.message, "danger");
        } finally {
          if (saveButton.isConnected) {
            saveButton.disabled = false;
            saveButton.innerHTML =
              `<i class="bi bi-check2 me-1" aria-hidden="true"></i>${escapeHtml(t(record ? "saveChanges" : "createRecord"))}`;
          }
        }
      }
      function openRecordDeleteModal() {
        const record = state.recordDetail;
        if (!record || !canManageCurrentView()) return;
        $("record-delete-description").textContent = t(
          "deleteRecordDescription",
          {record: recordName(record)}
        );
        $("record-delete-error").classList.add("d-none");
        bootstrap.Modal.getOrCreateInstance($("record-modal")).hide();
        bootstrap.Modal.getOrCreateInstance($("record-delete-modal")).show();
      }
      async function deleteManagedRecord(event) {
        event.preventDefault();
        const record = state.recordDetail;
        if (!record || !canManageCurrentView()) return;
        const button = $("record-delete-submit");
        button.disabled = true;
        try {
          await api(
            `${apiBase}/resources/${moduleConfig[state.view].resource}/${encodeURIComponent(record.id)}`,
            {method: "DELETE"}
          );
          bootstrap.Modal.getOrCreateInstance($("record-delete-modal")).hide();
          state.recordDetail = null;
          state.overview = null;
          await loadList();
          toast(t("recordDeleted"));
        } catch (error) {
          $("record-delete-error").textContent = error.message;
          $("record-delete-error").classList.remove("d-none");
        } finally {
          button.disabled = false;
        }
      }
      function importFieldsFor(view) {
        return view === "customer-profiles"
          ? customerProfileFields.map(field => field[0])
          : (managementConfig[view]?.fields || []).map(field => field[0]);
      }
      function openDataImport(view) {
        const config = view === "customer-profiles"
          ? null
          : managementConfig[view];
        const canManage = view === "customer-profiles"
          ? canManageCustomerProfiles()
          : config && effectivePermissions()[view]?.manage === true;
        if (!canManage) return;
        importContext = {
          view,
          fields: importFieldsFor(view),
          path: view === "customer-profiles"
            ? `${apiBase}/customer-profiles/import`
            : `${apiBase}/resources/${moduleConfig[view].resource}/import`,
          title: view === "customer-profiles"
            ? t("customerProfile")
            : moduleTitle(moduleConfig[view]),
        };
        $("data-import-title").textContent = t("importModuleData", {
          module: importContext.title
        });
        $("data-import-subtitle").textContent =
          t("importSupportsCsvExcel");
        $("data-import-columns").textContent =
          t("availableColumns", {count: importContext.fields.length});
        $("data-import-form").reset();
        $("data-import-result").className = "alert d-none mt-3 mb-0";
        $("data-import-result").textContent = "";
        bootstrap.Modal.getOrCreateInstance($("data-import-modal")).show();
      }
      function populateKnowledgeUploadRelations(field, records, definition) {
        const select = $(field);
        select.innerHTML = `<option value="">${escapeHtml(t("notSet"))}</option>` +
          records.map(record => `
            <option value="${escapeHtml(record[definition.value])}">
              ${escapeHtml(definition.label(record))}
            </option>`).join("");
      }
      async function openKnowledgeSourceUpload() {
        if (!canManageKnowledge()) return;
        $("knowledge-source-upload-form").reset();
        $("knowledge-source-upload-name").value = "";
        $("knowledge-source-upload-metadata").value = "{}";
        $("knowledge-source-upload-result").className =
          "knowledge-upload-result d-none mt-3 mb-0";
        resetKnowledgeUploadAction();
        $("knowledge-upload-progress-panel").classList.add("d-none");
        $("knowledge-upload-progress-panel").classList.remove("is-success", "is-error");
        updateKnowledgeUploadFileDisplay(null);
        const relationTargets = [
          ["knowledge-source-upload-entity", relationDefinition(
            "knowledge-sources", "legal_entity_code"
          )],
          ["knowledge-source-upload-project", relationDefinition(
            "knowledge-sources", "project_id"
          )],
          ["knowledge-source-upload-opportunity", relationDefinition(
            "knowledge-sources", "opportunity_id"
          )],
        ];
        relationTargets.forEach(([field]) => {
          $(field).innerHTML =
            `<option value="">${escapeHtml(t("loadingRecords"))}</option>`;
          $(field).disabled = true;
        });
        bootstrap.Modal.getOrCreateInstance(
          $("knowledge-source-upload-modal")
        ).show();
        await Promise.all(relationTargets.map(async ([field, definition]) => {
          try {
            const data = await api(
              `${apiBase}/resources/${definition.resource}?page=1&page_size=100`
            );
            populateKnowledgeUploadRelations(field, data.items, definition);
          } catch (error) {
            $(field).innerHTML =
              `<option value="">${escapeHtml(t("notSet"))}</option>`;
            $(field).insertAdjacentHTML(
              "afterend",
              `<small class="text-warning">${escapeHtml(
                t("relationManualEntryHint")
              )}</small>`
            );
          } finally {
            $(field).disabled = false;
          }
        }));
        $("knowledge-source-upload-name").focus();
      }
      function updateKnowledgeUploadProgress(percent, step, title) {
        const safePercent = Math.max(0, Math.min(100, Math.round(percent)));
        $("knowledge-upload-progress-panel").classList.remove("d-none");
        $("knowledge-upload-progress-title").textContent = title;
        $("knowledge-upload-progress-percent").textContent = `${safePercent}%`;
        const bar = $("knowledge-upload-progress-bar");
        const progressClass = `knowledge-upload-progress-${Math.floor(safePercent / 10) * 10}`;
        bar.className = `progress-bar progress-bar-striped progress-bar-animated ${progressClass}`;
        bar.parentElement.setAttribute("aria-valuenow", String(safePercent));
        const steps = ["upload", "extract", "embed", "index"];
        const activeIndex = Math.max(0, steps.indexOf(step));
        LeoAdminDom.all("[data-upload-step]").forEach(element => {
          const index = steps.indexOf(element.dataset.uploadStep);
          element.classList.toggle("is-active", safePercent < 100 && index === activeIndex);
          element.classList.toggle("is-complete", safePercent >= 100 || index < activeIndex);
        });
      }
      function resetKnowledgeUploadAction() {
        const button = $("knowledge-source-upload-submit");
        button.disabled = false;
        button.type = "submit";
        button.removeAttribute("data-bs-dismiss");
        button.innerHTML =
          `<i class="bi bi-cloud-arrow-up me-1" aria-hidden="true"></i><span>${escapeHtml(t("uploadAndIngest"))}</span>`;
        $("knowledge-source-upload-cancel").hidden = false;
        $("knowledge-source-upload-cancel").disabled = false;
        $("knowledge-source-upload-close").disabled = false;
      }
      function setKnowledgeUploadProcessing() {
        const button = $("knowledge-source-upload-submit");
        button.disabled = true;
        button.type = "submit";
        button.removeAttribute("data-bs-dismiss");
        $("knowledge-source-upload-cancel").hidden = true;
        $("knowledge-source-upload-close").disabled = true;
      }
      function setKnowledgeUploadComplete(succeeded) {
        const button = $("knowledge-source-upload-submit");
        button.disabled = false;
        button.type = "button";
        button.setAttribute("data-bs-dismiss", "modal");
        button.innerHTML =
          `<i class="bi bi-${succeeded ? "check2-circle" : "x-circle"} me-1" aria-hidden="true"></i><span>${escapeHtml(t("close"))}</span>`;
        $("knowledge-source-upload-cancel").hidden = true;
        $("knowledge-source-upload-close").disabled = false;
        const panel = $("knowledge-upload-progress-panel");
        panel.classList.toggle("is-success", succeeded);
        panel.classList.toggle("is-error", !succeeded);
      }
      function updateKnowledgeUploadFileDisplay(file) {
        const selected = $("knowledge-upload-selected");
        const copy = LeoAdminDom.one(".knowledge-upload-drop-copy");
        if (!file) {
          selected.classList.add("d-none");
          copy.classList.remove("d-none");
          $("knowledge-source-upload-file").value = "";
          return;
        }
        const extension = (file.name.split(".").pop() || "").toLowerCase();
        const allowed = new Set([
          "pdf", "docx", "xlsx", "pptx", "md", "markdown", "txt"
        ]);
        if (!allowed.has(extension) || file.size > 50 * 1024 * 1024) {
          updateKnowledgeUploadFileDisplay(null);
          toast(t("knowledgeUploadFileInvalid"), "danger");
          return;
        }
        $("knowledge-upload-file-name").textContent = file.name;
        $("knowledge-upload-file-meta").textContent =
          `${compactFileSize(file.size)} · ${humanize(
            (file.name.split(".").pop() || "").toUpperCase()
          )}`;
        selected.classList.remove("d-none");
        copy.classList.add("d-none");
        if (!$("knowledge-source-upload-name").value.trim()) {
          $("knowledge-source-upload-name").value =
            file.name.replace(/\.[^.]+$/, "");
        }
      }
      function compactFileSize(bytes) {
        if (!Number.isFinite(bytes) || bytes <= 0) return "0 B";
        const units = ["B", "KB", "MB", "GB"];
        const index = Math.min(
          Math.floor(Math.log(bytes) / Math.log(1024)),
          units.length - 1
        );
        return `${new Intl.NumberFormat(locale(), {
          maximumFractionDigits: 1,
        }).format(bytes / (1024 ** index))} ${units[index]}`;
      }
      function uploadKnowledgeSource(request, onProgress) {
        return new Promise((resolve, reject) => {
          const xhr = new XMLHttpRequest();
          xhr.open(
            "POST",
            appendSession(`${apiBase}/knowledge-sources/upload`),
            true
          );
          xhr.setRequestHeader("Accept", "application/json");
          xhr.setRequestHeader("X-Dashboard-Role", state.role);
          xhr.upload.addEventListener("progress", event => {
            if (event.lengthComputable) {
              onProgress(event.loaded / event.total * 100);
            }
          });
          xhr.addEventListener("load", () => {
            let payload = {};
            try { payload = JSON.parse(xhr.responseText || "{}"); } catch {}
            if (xhr.status >= 200 && xhr.status < 300) resolve(payload);
            else reject(new Error(payload.detail || t("requestFailed", {
              status: xhr.status
            })));
          });
          xhr.addEventListener("error", () =>
            reject(new Error(t("uploadConnectionFailed")))
          );
          xhr.addEventListener("abort", () =>
            reject(new Error(t("uploadCancelled")))
          );
          xhr.send(request);
        });
      }
      async function submitKnowledgeSourceUpload(event) {
        event.preventDefault();
        const form = event.currentTarget;
        if (!form.reportValidity()) return;
        const file = $("knowledge-source-upload-file").files[0];
        let metadata;
        try {
          metadata = JSON.parse(
            $("knowledge-source-upload-metadata").value || "{}"
          );
        } catch {
          toast(t("invalidJsonField", {field: t("metadata")}), "danger");
          return;
        }
        const fields = Object.fromEntries(new FormData(form).entries());
        delete fields.file;
        delete fields.metadata;
        fields.metadata = metadata;
        Object.keys(fields).forEach(field => {
          if (fields[field] === "") delete fields[field];
        });
        ["effective_from", "effective_until"].forEach(field => {
          if (fields[field]) fields[field] = new Date(fields[field]).toISOString();
        });
        const request = new FormData();
        request.append("file", file);
        request.append("metadata", JSON.stringify(fields));
        const button = $("knowledge-source-upload-submit");
        const resultBox = $("knowledge-source-upload-result");
        button.disabled = true;
        setKnowledgeUploadProcessing();
        button.innerHTML =
          `<span class="spinner-border spinner-border-sm me-1" aria-hidden="true"></span>${escapeHtml(t("uploadingAndIngesting"))}`;
        resultBox.className = "knowledge-upload-result is-info mt-3 mb-0";
        resultBox.textContent = t("processingKnowledgeSource");
        updateKnowledgeUploadProgress(
          0,
          "upload",
          t("uploadTransferring")
        );
        try {
          const source = await uploadKnowledgeSource(request, percent => {
            updateKnowledgeUploadProgress(
              Math.min(percent, 100),
              "upload",
              t("uploadTransferring")
            );
          });
          updateKnowledgeUploadProgress(
            100,
            "upload",
            t("uploadCompleteQueued")
          );
          const uploadedSource = source.source || source;
          resultBox.className = "knowledge-upload-result is-info mt-3 mb-0";
          resultBox.textContent = t(
            source.reused
              ? "knowledgeSourceReused"
              : "knowledgeSourceQueued",
            {name: uploadedSource.name || file.name}
          );
          state.overview = null;
          await loadList();
          await watchKnowledgeIngestion(
            uploadedSource.id,
            uploadedSource.name || file.name,
            resultBox
          );
        } catch (error) {
          resultBox.className = "knowledge-upload-result is-error mt-3 mb-0";
          resultBox.textContent = error.message;
          $("knowledge-upload-progress-panel").classList.add("d-none");
          setKnowledgeUploadComplete(false);
        }
      }
      async function watchKnowledgeIngestion(sourceId, name, resultBox) {
        const eventUrl = appendSession(
          `${apiBase}/knowledge-sources/${encodeURIComponent(sourceId)}/ingestion-events`
        );
        if ("EventSource" in window) {
          const eventResult = await new Promise(resolve => {
            const events = new EventSource(eventUrl);
            const timeout = setTimeout(() => {
              events.close();
              resolve(false);
            }, 120000);
            events.onmessage = event => {
              try {
                const status = JSON.parse(event.data);
                if (status.status === "processing") {
                  updateKnowledgeUploadProgress(
                    70,
                    "embed",
                    t("embeddingKnowledgeSource")
                  );
                  resultBox.textContent = t("knowledgeSourceProgress", {
                    name,
                    status: humanize(status.status),
                    progress: status.progress
                      ? compactNumber(status.progress)
                      : "10",
                  });
                }
                if (["active", "failed"].includes(status.status)) {
                  clearTimeout(timeout);
                  events.close();
                  resolve(status);
                }
              } catch (error) {
                console.warn(
                  "Unable to parse knowledge ingestion event.",
                  error
                );
              }
            };
            events.onerror = () => {
              clearTimeout(timeout);
              events.close();
              resolve(false);
            };
          });
          if (eventResult) {
            const succeeded = eventResult.status === "active";
            updateKnowledgeUploadProgress(
              100,
              "index",
              t(succeeded ? "indexingComplete" : "ingestionFailed")
            );
            resultBox.className =
              `knowledge-upload-result ${succeeded ? "is-success" : "is-error"} mt-3 mb-0`;
            resultBox.textContent = succeeded
              ? t("knowledgeSourceUploaded", {
                  name,
                  chunks: compactNumber(eventResult.chunk_count || 0),
                })
              : t("knowledgeSourceIngestionFailed", {
                  name,
                  message: eventResult.error || t("requestFailedFallback"),
                });
            setKnowledgeUploadComplete(succeeded);
            await loadList();
            state.overview = null;
            return;
          }
        }
        const terminal = new Set(["active", "failed", "archived"]);
        const deadline = Date.now() + 10 * 60 * 1000;
        while (Date.now() < deadline) {
          try {
            const status = await api(
              `${apiBase}/knowledge-sources/${encodeURIComponent(sourceId)}/ingestion-status`
            );
            if (terminal.has(status.status)) {
              const succeeded = status.status === "active";
              updateKnowledgeUploadProgress(
                100,
                "index",
                t(succeeded ? "indexingComplete" : "ingestionFailed")
              );
              resultBox.className =
                `knowledge-upload-result ${succeeded ? "is-success" : "is-error"} mt-3 mb-0`;
              resultBox.textContent = succeeded
                ? t("knowledgeSourceUploaded", {
                    name,
                    chunks: compactNumber(status.chunk_count || 0),
                  })
                : t("knowledgeSourceIngestionFailed", {
                    name,
                    message: status.latest_error || t("requestFailedFallback"),
                  });
              setKnowledgeUploadComplete(succeeded);
              await loadList();
              state.overview = null;
              return;
            }
            resultBox.textContent = t("knowledgeSourceProgress", {
              name,
              status: humanize(status.status),
              progress: compactNumber(status.work_run?.progress || 0),
            });
            updateKnowledgeUploadProgress(
              Math.max(
                35,
                Number(status.work_run?.progress || 0)
              ),
              "embed",
              t("embeddingKnowledgeSource")
            );
          } catch (error) {
            resultBox.className =
              "knowledge-upload-result is-warning mt-3 mb-0";
            resultBox.textContent = t("knowledgeSourceStatusUnavailable", {
              message: error.message,
            });
          }
          await new Promise(resolve => setTimeout(resolve, 2000));
        }
        resultBox.className = "knowledge-upload-result is-warning mt-3 mb-0";
        resultBox.textContent = t("knowledgeSourceStillProcessing", {name});
        setKnowledgeUploadComplete(false);
      }
      function downloadImportTemplate() {
        if (!importContext) return;
        const headers = importContext.fields;
        const csv = `\uFEFF${headers.join(",")}\r\n`;
        const blob = new Blob([csv], {type: "text/csv;charset=utf-8"});
        const url = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = url;
        link.download = `${importContext.view}-import-template.csv`;
        document.body.appendChild(link);
        link.click();
        link.remove();
        URL.revokeObjectURL(url);
      }
      async function submitDataImport(event) {
        event.preventDefault();
        const file = $("data-import-file").files[0];
        if (!file || !importContext) return;
        const submit = $("data-import-submit");
        submit.disabled = true;
        submit.innerHTML =
          `<span class="spinner-border spinner-border-sm me-1" aria-hidden="true"></span>${escapeHtml(t("importing"))}`;
        const resultBox = $("data-import-result");
        resultBox.className = "alert alert-info mt-3 mb-0";
        resultBox.textContent = t("validatingImport");
        try {
          const form = new FormData();
          form.append("file", file);
          const result = await api(importContext.path, {
            method: "POST",
            body: form,
          });
          const errors = result.errors || [];
          const summary = t("importSummary", {
            imported: compactNumber(result.imported || 0),
            failed: compactNumber(result.failed || errors.length || 0),
          });
          resultBox.className =
            `alert ${errors.length ? "alert-warning" : "alert-success"} mt-3 mb-0`;
          resultBox.textContent = errors.length
            ? `${summary} ${errors.slice(0, 3).map(item =>
              `${t("rowLabel", {row: item.row ?? "—"})}: ${item.error || item.message || humanize(item)}`
            ).join(" · ")}`
            : summary;
          if (importContext.view === "customer-profiles") {
            await loadCustomerProfiles();
          } else {
            await loadList();
          }
          state.overview = null;
        } catch (error) {
          resultBox.className = "alert alert-danger mt-3 mb-0";
          resultBox.textContent = error.message;
        } finally {
          submit.disabled = false;
          submit.innerHTML =
            `<i class="bi bi-upload me-1" aria-hidden="true"></i>${escapeHtml(t("startImport"))}`;
        }
      }
      async function loadList() {
        const config = moduleConfig[state.view];
        if (!config) return showView("overview");
        const knowledgeSources = state.view === "knowledge-sources";
        const processingJobs = state.view === "work-runs";
        $("knowledge-source-workspace").classList.toggle("d-none", !knowledgeSources);
        $("processing-jobs-workspace").classList.toggle("d-none", !processingJobs);
        if (knowledgeSources) void loadKnowledgeSourceSummary();
        if (processingJobs) void loadProcessingJobsSummary();
        listController?.abort();
        const requestController = new AbortController();
        listController = requestController;
        clearError();
        const title = moduleTitle(config);
        $("list-title").textContent = title;
        $("list-description").textContent = moduleDescription(config);
        $("list-heading-icon").className = `bi ${config.icon || "bi-grid"}`;
        $("list-search").placeholder = t(
          config.searchPlaceholderKey || "searchRecordsPlaceholder"
        );
        syncManagementControls();
        $("list-caption").textContent = t("currentTenant", {module: title});
        $("list-view").setAttribute("aria-busy", "true");
        $("list-state").classList.remove("d-none");
        $("list-table-wrap").classList.add("d-none");
        $("list-pagination").classList.add("d-none");
        $("list-state").innerHTML = `<div class="spinner-border text-primary mb-3" aria-hidden="true"></div><div>${escapeHtml(t("loadingModule", {module: title.toLocaleLowerCase(locale())}))}</div>`;
        renderFilterControls(config);
        const params = new URLSearchParams({page:String(state.page),page_size:String(state.pageSize)});
        const search = $("list-search").value.trim();
        if (search) params.set("search",search);
        config.filters.forEach(([key]) => {
          const value = $(`filter-${key}`).value;
          if (value) params.set(key,value);
        });
        Object.entries(state.quickFilters).forEach(([key,value]) => params.set(key,value));
        try {
          const result = await api(`${apiBase}/resources/${config.resource}?${params}`, {
            signal: requestController.signal
          });
          if (state.view === "units") {
            await loadProjectLookup(requestController.signal).catch(error => {
              if (error.name !== "AbortError") {
                console.warn("Unable to load unit project labels.", error);
              } else {
                throw error;
              }
            });
          }
          state.result = result;
          $("list-table-wrap").classList.toggle("unit-inventory-list", state.view === "units");
          $("list-head").innerHTML = `<tr>${config.columns.map(([key,labelKey]) => `<th scope="col"><i class="bi ${columnIcon(key)} me-1" aria-hidden="true"></i><span>${escapeHtml(t(labelKey))}</span></th>`).join("")}<th class="text-end">${state.view === "knowledge-sources" ? escapeHtml(t("actions")) : `<span class="visually-hidden">${escapeHtml(t("open"))}</span>`}</th></tr>`;
          $("list-body").innerHTML = result.items.length ? result.items.map((record,index) => `
            <tr class="${state.view === "units" ? "unit-inventory-row" : ""}">
              ${config.columns.map(([key],columnIndex) => {
                let displayValue = record[key];
                if (state.view === "work-runs" && key === "source_file_name") {
                  displayValue = record.source_file_name
                    || (record.work_type === "knowledge_ingestion" ? "—" : humanize(record.work_type));
                }
                const cell = state.view === "units"
                  ? unitCellValue(key, displayValue, record)
                  : cellValue(key, displayValue);
                return `<td class="truncate-cell unit-column-${key.replaceAll("_", "-")} ${columnIndex === 0 ? "record-identity-cell" : ""}" title="${escapeHtml(displayValue)}">${columnIndex === 0 ? recordIdentity(config, record, displayValue, index) : cell}</td>`;
              }).join("")}
              <td class="text-end"><button class="btn btn-sm btn-outline-primary record-open-button" type="button" data-record-index="${index}" aria-label="${escapeHtml(t("viewRecord", {record: record.name || record.legal_name || record.metric_code || t("record")}))}"><i class="bi bi-arrow-up-right" aria-hidden="true"></i></button></td>
            </tr>`).join("") : `<tr><td colspan="${config.columns.length+1}"><div class="py-5 text-center text-secondary"><i class="bi bi-inbox d-block fs-2 mb-2" aria-hidden="true"></i>${escapeHtml(t("noRecords"))}</div></td></tr>`;
          $("list-state").classList.add("d-none");
          $("list-table-wrap").classList.remove("d-none");
          $("list-pagination").classList.remove("d-none");
          const start = result.total ? ((result.page - 1) * result.page_size) + 1 : 0;
          const end = Math.min(result.page * result.page_size, result.total);
          $("list-count").textContent = t("rangeRecords", {
            start,
            end,
            total: compactNumber(result.total)
          });
          $("list-previous").disabled = result.page <= 1;
          $("list-next").disabled = !result.has_next;
          LeoAdminDom.all("[data-record-index]", $("list-body")).forEach(button => {
            button.addEventListener("click", () => openRecord(result.items[Number(button.dataset.recordIndex)]));
          });
        } catch (error) {
          if (error.name === "AbortError") return;
          $("list-table-wrap").classList.add("d-none");
          $("list-pagination").classList.add("d-none");
          $("list-state").classList.remove("d-none");
          $("list-state").innerHTML = `<div class="alert alert-danger d-inline-block">${escapeHtml(error.message)}</div>`;
          showError(t("unableModule", {
            module: title,
            message: error.message
          }));
        } finally {
          if (listController === requestController && !requestController.signal.aborted) {
            $("list-view").setAttribute("aria-busy", "false");
          }
        }
      }

      function profileInitials(name, profileId = "") {
        const source = name || profileId || "?";
        return source.split(/[\s_-]+/).filter(Boolean).slice(-2)
          .map(part => part[0]).join("").toUpperCase() || "?";
      }

      function profileKindIcon(kind) {
        return {
          customer: "bi-person-check",
          lead: "bi-megaphone",
          partner: "bi-building-check",
          employee: "bi-person-badge",
          anonymous: "bi-incognito",
        }[kind] || "bi-person";
      }

      function renderCustomerProfileSummary(data) {
        const counts = data.kind_counts || {};
        const kindTotal = Object.values(counts).reduce(
          (total, count) => total + Number(count || 0), 0
        );
        $("customer-profiles-total").textContent = compactNumber(kindTotal);
        $("customer-profiles-leads").textContent = compactNumber(counts.lead || 0);
        $("customer-profiles-customers").textContent = compactNumber(counts.customer || 0);
        $("customer-profiles-other").textContent = compactNumber(
          kindTotal - Number(counts.lead || 0) - Number(counts.customer || 0)
        );
      }

      async function loadCustomerProfiles() {
        customerProfilesController?.abort();
        const requestController = new AbortController();
        customerProfilesController = requestController;
        clearError();
        $("customer-profiles-state").classList.remove("d-none");
        $("customer-profiles-state").innerHTML =
          `<div class="spinner-border text-primary mb-3" aria-hidden="true"></div><div>${escapeHtml(t("loadingCustomerProfilesDirectory"))}</div>`;
        $("customer-profiles-table-wrap").classList.add("d-none");
        $("customer-profiles-pagination").classList.add("d-none");
        const params = new URLSearchParams({
          page: String(state.customerProfiles.page),
          page_size: String(state.customerProfiles.pageSize),
        });
        if (state.customerProfiles.search) {
          params.set("search", state.customerProfiles.search);
        }
        if (state.customerProfiles.profileKind) {
          params.set("profile_kind", state.customerProfiles.profileKind);
        }
        if (state.customerProfiles.profileStatus) {
          params.set("profile_status", state.customerProfiles.profileStatus);
        }
        try {
          const data = await api(`${apiBase}/customer-profiles?${params}`, {
            signal: requestController.signal,
          });
          state.customerProfiles.result = data;
          renderCustomerProfileSummary(data);
          $("customer-profiles-body").innerHTML = data.items.length
            ? data.items.map(profile => `
              <tr>
                <td>
                  <button class="customer-profile-identity" type="button"
                    data-customer-profile-id="${escapeHtml(profile.cdp_profile_id)}">
                    <span class="customer-profile-avatar">${escapeHtml(profileInitials(profile.full_name, profile.cdp_profile_id))}</span>
                    <span class="min-w-0">
                      <strong>${escapeHtml(profile.full_name || t("anonymousCustomer"))}</strong>
                      <small>${escapeHtml(profile.cdp_profile_id)}</small>
                    </span>
                  </button>
                </td>
                <td><span class="profile-kind-badge profile-kind-${escapeHtml(profile.profile_kind)}"><i class="bi ${profileKindIcon(profile.profile_kind)} me-1" aria-hidden="true"></i>${escapeHtml(humanize(profile.profile_kind))}</span></td>
                <td><div class="customer-profile-contact"><span>${escapeHtml(profile.email || "—")}</span><small>${escapeHtml(profile.phone || profile.preferred_language || "—")}</small></div></td>
                <td><span class="customer-profile-project">${escapeHtml(profile.project_name || "—")}</span></td>
                <td><div class="customer-profile-activity-summary"><strong>${escapeHtml(formatDate(profile.last_activity_at))}</strong><small>${compactNumber(profile.survey_count || 0)} ${escapeHtml(t("surveys").toLocaleLowerCase(locale()))} · ${compactNumber(profile.question_count || 0)} ${escapeHtml(t("questions").toLocaleLowerCase(locale()))}</small></div></td>
                <td>${chip(profile.profile_status)}</td>
                <td><button class="btn btn-sm btn-outline-primary" type="button"
                  data-customer-profile-id="${escapeHtml(profile.cdp_profile_id)}"
                  aria-label="${escapeHtml(t("viewProfile", {name: profile.full_name || profile.cdp_profile_id}))}">
                    <i class="bi bi-arrow-up-right" aria-hidden="true"></i>
                  </button></td>
              </tr>`).join("")
            : `<tr><td colspan="7"><div class="customer-profiles-empty"><i class="bi bi-person-x" aria-hidden="true"></i><span>${escapeHtml(t("noProfilesMatch"))}</span></div></td></tr>`;
          $("customer-profiles-state").classList.add("d-none");
          $("customer-profiles-table-wrap").classList.remove("d-none");
          $("customer-profiles-pagination").classList.remove("d-none");
          const start = data.total ? (data.page - 1) * data.page_size + 1 : 0;
          const end = Math.min(data.page * data.page_size, data.total);
          $("customer-profiles-count").textContent = t("rangeRecords", {
            start: compactNumber(start),
            end: compactNumber(end),
            total: compactNumber(data.total),
          });
          $("customer-profiles-previous").disabled = data.page <= 1;
          $("customer-profiles-next").disabled = !data.has_next;
          LeoAdminDom.all(
            "[data-customer-profile-id]",
            $("customer-profiles-body")
          ).forEach(button => {
            button.addEventListener("click", () =>
              openCustomerProfile(button.dataset.customerProfileId)
            );
          });
        } catch (error) {
          if (error.name === "AbortError") return;
          $("customer-profiles-state").classList.remove("d-none");
          $("customer-profiles-state").innerHTML =
            `<div class="alert alert-danger d-inline-block">${escapeHtml(error.message)}</div>`;
          showError(t("unableCustomerProfiles", {message: error.message}));
        }
      }

      function profileActivityLabel(type) {
        return {
          survey: t("surveySubmitted"),
          document_query: t("documentQuery"),
          knowledge_question: t("knowledgeQuestion"),
        }[type] || humanize(type);
      }

      function profileActivityIcon(type) {
        return {
          survey: "bi-ui-checks-grid",
          document_query: "bi-file-earmark-text",
          knowledge_question: "bi-chat-square-text",
        }[type] || "bi-clock-history";
      }

      function renderCustomerProfileDetail(data) {
        const profile = data.profile;
        state.customerProfiles.selectedId = profile.cdp_profile_id;
        state.customerProfiles.detail = data;
        const metadata = profile.metadata || {};
        const name = profile.full_name || t("anonymousCustomer");
        const recentActivity = data.recent_activity || [];
        $("customer-profile-modal-title").textContent = name;
        $("customer-profile-modal-subtitle").textContent =
          `${humanize(profile.profile_kind)} · ${profile.cdp_profile_id}`;
        $("customer-profile-modal-body").innerHTML = `
          <div class="customer-profile-detail-hero">
            <span class="customer-profile-detail-avatar">${escapeHtml(profileInitials(name, profile.cdp_profile_id))}</span>
            <div class="min-w-0">
              <div class="d-flex flex-wrap align-items-center gap-2">
                <h3 class="h4 mb-0">${escapeHtml(name)}</h3>
                ${chip(profile.profile_status)}
                <span class="profile-kind-badge profile-kind-${escapeHtml(profile.profile_kind)}"><i class="bi ${profileKindIcon(profile.profile_kind)} me-1" aria-hidden="true"></i>${escapeHtml(humanize(profile.profile_kind))}</span>
              </div>
              <p class="text-secondary mb-0 mt-1">${escapeHtml(profile.project_name || t("noLinkedProject"))}</p>
            </div>
          </div>
          <div class="customer-profile-detail-layout">
            <section class="customer-profile-detail-section">
              <div class="customer-profile-detail-heading"><i class="bi bi-person-lines-fill" aria-hidden="true"></i><h3>${escapeHtml(t("basicInformation"))}</h3></div>
              <div class="detail-grid">
                ${detailItem(t("email"), profile.email, "bi-envelope")}
                ${detailItem(t("phone"), profile.phone, "bi-telephone")}
                ${detailItem(t("country"), profile.country, "bi-globe2")}
                ${detailItem(t("age"), profile.age, "bi-calendar3")}
                ${detailItem(t("gender"), profile.gender, "bi-gender-ambiguous")}
                ${detailItem(t("language"), profile.preferred_language, "bi-translate")}
                ${detailItem(t("classification"), humanize(profile.data_classification), "bi-shield-lock")}
                ${detailItem(t("lastContact"), formatDate(profile.last_contact_at), "bi-clock")}
              </div>
              <div class="customer-profile-meta">
                <h4>${escapeHtml(t("profileContext"))}</h4>
                ${renderStructuredData(Object.fromEntries(Object.entries(metadata).filter(([key]) => !["synthetic", "survey_id", "survey_response_id"].includes(key))))}
              </div>
            </section>
            <section class="customer-profile-detail-section customer-profile-timeline-section">
              <div class="customer-profile-detail-heading">
                <i class="bi bi-clock-history" aria-hidden="true"></i>
                <h3>${escapeHtml(t("recentActivity"))}</h3>
                <span class="badge text-bg-light border ms-auto">${compactNumber(recentActivity.length)}</span>
              </div>
              <div class="customer-profile-timeline">
                ${recentActivity.length ? recentActivity.map(activity => `
                  <article class="customer-profile-activity customer-profile-activity-${escapeHtml(activity.event_type)}">
                    <span class="customer-profile-activity-icon"><i class="bi ${profileActivityIcon(activity.event_type)}" aria-hidden="true"></i></span>
                    <div class="min-w-0">
                      <div class="d-flex flex-wrap justify-content-between gap-2">
                        <strong>${escapeHtml(profileActivityLabel(activity.event_type))}</strong>
                        <time datetime="${escapeHtml(activity.occurred_at)}">${escapeHtml(formatDate(activity.occurred_at))}</time>
                      </div>
                      <p>${escapeHtml(activity.title || "—")}</p>
                      ${activity.description ? `<small>${escapeHtml(activity.description)}</small>` : ""}
                      ${activity.event_type === "survey"
                        && activity.metadata?.survey_id
                        && activity.metadata?.response_id
                        ? `<a class="customer-profile-activity-link" href="#survey-response-modal"
                            data-survey-id="${escapeHtml(activity.metadata.survey_id)}"
                            data-survey-response="${escapeHtml(activity.metadata.response_id)}">
                            ${escapeHtml(t("viewSurveyResponse"))}<i class="bi bi-arrow-up-right ms-1" aria-hidden="true"></i>
                          </a>`
                        : ""}
                    </div>
                  </article>`).join("") : `
                  <div class="customer-profile-no-activity">
                    <i class="bi bi-clock" aria-hidden="true"></i>
                    <span>${escapeHtml(t("noRecentProfileActivity"))}</span>
                  </div>`}
              </div>
            </section>
          </div>`;
        $("customer-profile-edit").classList.toggle(
          "d-none",
          !canManageCustomerProfiles()
        );
        $("customer-profile-delete").classList.toggle(
          "d-none",
          !canManageCustomerProfiles()
        );
        $("customer-profile-cancel-edit").classList.add("d-none");
        $("customer-profile-save-edit").classList.add("d-none");
        bindCustomerProfileActivityActions();
      }

      function bindCustomerProfileActivityActions() {
        LeoAdminDom.all(
          "[data-survey-response]",
          $("customer-profile-modal-body")
        ).forEach(link => {
          link.addEventListener("click", async event => {
            event.preventDefault();
            bootstrap.Modal.getOrCreateInstance(
              $("customer-profile-modal")
            ).hide();
            try {
              await window.LeoSurveyManagement?.openResponse({
                sessionId,
                role: state.role,
                tenantId: document.body.dataset.tenantId,
                language: state.language,
                surveyId: link.dataset.surveyId,
                responseId: link.dataset.surveyResponse,
              });
            } catch (error) {
              showError(error.message);
              toast(error.message, "danger");
            }
          });
        });
      }

      function beginCustomerProfileEdit(profile = null) {
        if (!canManageCustomerProfiles()) return;
        const isEdit = Boolean(profile?.cdp_profile_id);
        profile = profile || {};
        state.customerProfiles.selectedId = isEdit
          ? profile.cdp_profile_id
          : null;
        if (!isEdit) state.customerProfiles.detail = null;
        const fields = customerProfileFields.filter(([key]) =>
          isEdit ? key !== "cdp_profile_id" : true
        );
        const title = isEdit ? t("editProfile") : t("addProfile");
        $("customer-profile-modal-title").textContent = title;
        $("customer-profile-modal-subtitle").textContent = isEdit
          ? profile.cdp_profile_id
          : t("newCustomerProfileHint");
        $("customer-profile-modal-body").innerHTML = `
          <form id="customer-profile-edit-form" class="customer-profile-edit-form" novalidate>
            <div class="customer-profile-edit-heading">
              <span class="customer-profile-detail-avatar">${escapeHtml(profileInitials(profile.full_name, profile.cdp_profile_id))}</span>
              <div><h3 class="h5 mb-1">${escapeHtml(title)}</h3><p class="text-secondary mb-0">${escapeHtml(isEdit ? profile.cdp_profile_id : t("requiredFieldsHint"))}</p></div>
            </div>
            <div class="row g-3">
              ${fields.map(field =>
                renderRecordFormField(
                  "customer-profiles",
                  field,
                  profile[field[0]],
                  {},
                  "customer-profile"
                )
              ).join("")}
            </div>
          </form>`;
        $("customer-profile-edit").classList.add("d-none");
        $("customer-profile-delete").classList.add("d-none");
        $("customer-profile-cancel-edit").classList.remove("d-none");
        $("customer-profile-save-edit").classList.remove("d-none");
        $("customer-profile-save-edit").innerHTML =
          `<i class="bi bi-check2 me-1" aria-hidden="true"></i><span>${escapeHtml(t(isEdit ? "saveChanges" : "createProfile"))}</span>`;
        $("customer-profile-edit-form").addEventListener(
          "submit",
          saveCustomerProfileEdit
        );
        LeoAdminDom.one(
          "input, select, textarea",
          $("customer-profile-edit-form")
        )?.focus();
        if (!$("customer-profile-modal").classList.contains("show")) {
          bootstrap.Modal.getOrCreateInstance(
            $("customer-profile-modal")
          ).show();
        }
      }

      async function saveCustomerProfileEdit(event) {
        event.preventDefault();
        const form = event.currentTarget;
        if (!form.reportValidity()) return;
        const fields = customerProfileFields.filter(([key]) =>
          state.customerProfiles.selectedId
            ? key !== "cdp_profile_id"
            : true
        );
        const saveButton = $("customer-profile-save-edit");
        saveButton.disabled = true;
        saveButton.innerHTML =
          `<span class="spinner-border spinner-border-sm me-1" aria-hidden="true"></span>${escapeHtml(t("saving"))}`;
        try {
          const payload = collectRecordFormPayload(form, fields);
          const existingId = state.customerProfiles.selectedId;
          const saved = await api(
            existingId
              ? `${apiBase}/customer-profiles/${encodeURIComponent(existingId)}`
              : `${apiBase}/customer-profiles`,
            {
              method: existingId ? "PATCH" : "POST",
              body: JSON.stringify(payload),
            }
          );
          const savedId = existingId || saved.cdp_profile_id;
          const detail = await api(
            `${apiBase}/customer-profiles/${encodeURIComponent(savedId)}`
          );
          renderCustomerProfileDetail(detail);
          await loadCustomerProfiles();
          toast(t(existingId ? "profileUpdated" : "profileCreated"));
        } catch (error) {
          toast(error.message, "danger");
        } finally {
          saveButton.disabled = false;
          saveButton.innerHTML =
            `<i class="bi bi-check2 me-1" aria-hidden="true"></i><span>${escapeHtml(t("saveChanges"))}</span>`;
        }
      }

      async function openCustomerProfile(cdpProfileId) {
        state.customerProfiles.selectedId = cdpProfileId;
        const modal = bootstrap.Modal.getOrCreateInstance($("customer-profile-modal"));
        $("customer-profile-edit").classList.add("d-none");
        $("customer-profile-delete").classList.add("d-none");
        $("customer-profile-cancel-edit").classList.add("d-none");
        $("customer-profile-save-edit").classList.add("d-none");
        $("customer-profile-modal-body").innerHTML =
          `<div class="py-5 text-center text-secondary"><div class="spinner-border text-primary mb-3" aria-hidden="true"></div><div>${escapeHtml(t("loadingProfileDetails"))}</div></div>`;
        modal.show();
        try {
          const data = await api(
            `${apiBase}/customer-profiles/${encodeURIComponent(cdpProfileId)}`
          );
          renderCustomerProfileDetail(data);
        } catch (error) {
          $("customer-profile-modal-body").innerHTML =
            `<div class="alert alert-danger m-0">${escapeHtml(error.message)}</div>`;
          showError(error.message);
        }
      }

      function openCustomerProfileDeleteModal() {
        const profile = state.customerProfiles.detail?.profile;
        if (!profile || !canManageCustomerProfiles()) return;
        $("customer-profile-delete-description").textContent = t(
          "deleteCustomerProfileDescription",
          {name: profile.full_name || profile.cdp_profile_id}
        );
        $("customer-profile-delete-confirmation").value = "";
        $("customer-profile-delete-confirmation").classList.remove(
          "is-invalid"
        );
        $("customer-profile-delete-error").textContent = "";
        $("customer-profile-delete-submit").disabled = true;
        bootstrap.Modal.getOrCreateInstance(
          $("customer-profile-modal")
        ).hide();
        bootstrap.Modal.getOrCreateInstance(
          $("customer-profile-delete-modal")
        ).show();
      }

      async function deleteCustomerProfile(event) {
        event.preventDefault();
        const confirmation =
          $("customer-profile-delete-confirmation").value.trim();
        if (confirmation !== "delete") {
          $("customer-profile-delete-confirmation").classList.add("is-invalid");
          $("customer-profile-delete-error").textContent =
            t("typeDeleteExactly");
          return;
        }
        const submit = $("customer-profile-delete-submit");
        submit.disabled = true;
        submit.innerHTML =
          `<span class="spinner-border spinner-border-sm me-1" aria-hidden="true"></span>${escapeHtml(t("deleting"))}`;
        try {
          await api(
            `${apiBase}/customer-profiles/${encodeURIComponent(state.customerProfiles.selectedId)}`,
            {
              method: "DELETE",
              body: JSON.stringify({confirmation}),
            }
          );
          bootstrap.Modal.getOrCreateInstance(
            $("customer-profile-delete-modal")
          ).hide();
          state.customerProfiles.selectedId = null;
          state.customerProfiles.detail = null;
          await loadCustomerProfiles();
          toast(t("profileDeleted"));
        } catch (error) {
          toast(error.message, "danger");
        } finally {
          submit.disabled =
            $("customer-profile-delete-confirmation").value.trim() !== "delete";
          submit.innerHTML =
            `<i class="bi bi-trash3 me-1" aria-hidden="true"></i><span>${escapeHtml(t("deletePermanently"))}</span>`;
        }
      }

      function structuredValue(value, key = "") {
        if (value == null || value === "") return "—";
        if (key.endsWith("_at") || key.endsWith("_date")) return formatDate(value);
        if (key === "period_start" || key === "period_end") return formatDateOnly(value);
        if (isMonetaryKey(key)) {
          return formatMoney(value, "VND");
        }
        if (isPercentKey(key)) return `${formatDecimal(value)}%`;
        if (key.endsWith("_m2")) return formatArea(value);
        if (typeof value === "boolean") return humanize(String(value));
        if (["status", "approval_status", "visibility_scope", "inventory_status", "verification_status", "quality_status", "data_status"].includes(key)) {
          return humanize(value);
        }
        if (Array.isArray(value)) return value.map(item => humanize(item)).join(" · ");
        if (typeof value === "object") {
          return Object.entries(value)
            .map(([nestedKey, nestedValue]) => `${humanize(nestedKey)}: ${structuredValue(nestedValue, nestedKey)}`)
            .join(" · ");
        }
        return String(value);
      }

      function renderStructuredData(value) {
        if (!value || (typeof value === "object" && !Object.keys(value).length)) {
          return `<span class="text-secondary">—</span>`;
        }
        if (Array.isArray(value)) {
          return `<ul class="insight-list">${value.map((item, index) => `
            <li>
              <i class="bi bi-dot text-primary fs-4" aria-hidden="true"></i>
              <div>${typeof item === "object"
                ? renderStructuredData(item)
                : escapeHtml(structuredValue(item))
              }</div>
            </li>`).join("")}</ul>`;
        }
        if (typeof value !== "object") return escapeHtml(structuredValue(value));
        return `<div class="structured-grid">${Object.entries(value).map(([key, item]) => `
          <div class="structured-item">
            <div class="structured-item-label"><i class="bi ${structuredIcon(key)}" aria-hidden="true"></i>${escapeHtml(humanize(key))}</div>
            <div class="structured-item-value">${escapeHtml(structuredValue(item, key))}</div>
          </div>`).join("")}</div>`;
      }

      function detailItem(label, value, icon = "bi-info-circle") {
        return `<div class="detail-item">
          <span class="detail-item-label"><i class="bi ${icon} me-1" aria-hidden="true"></i>${escapeHtml(label)}</span>
          <div class="detail-item-value">${escapeHtml(value ?? "—")}</div>
        </div>`;
      }

      function renderKnowledgeMetadata(metadata) {
        if (!metadata || typeof metadata !== "object" || !Object.keys(metadata).length) {
          return `<div class="knowledge-metadata-empty"><i class="bi bi-layout-text-window-reverse" aria-hidden="true"></i><span>${escapeHtml(t("noMetadata"))}</span></div>`;
        }

        const documentMetadata = metadata.document;
        const embeddingMetadata = metadata.embedding && typeof metadata.embedding === "object"
          ? metadata.embedding
          : {
              provider: metadata.embedding_provider,
              model: metadata.embedding_model,
              dimensions: metadata.embedding_dimensions,
            };
        const hasEmbeddingMetadata = Boolean(
          embeddingMetadata.provider
          || embeddingMetadata.model
          || embeddingMetadata.dimensions != null
        );
        const additionalMetadata = Object.fromEntries(
          Object.entries(metadata).filter(([key]) => ![
            "document",
            "embedding",
            "embedding_provider",
            "embedding_model",
            "embedding_dimensions",
          ].includes(key))
        );
        const documentCard = documentMetadata && typeof documentMetadata === "object"
          ? `
            <section class="knowledge-metadata-card">
              <header class="knowledge-metadata-card-header">
                <span class="knowledge-metadata-card-icon"><i class="bi bi-file-earmark-text" aria-hidden="true"></i></span>
                <div><small>${escapeHtml(t("documentMetadata"))}</small><strong>${escapeHtml(t("documentMetadataSummary"))}</strong></div>
              </header>
              <div class="knowledge-metadata-fields">
                ${detailItem(t("fileName"), documentMetadata.file_name, "bi-file-earmark-arrow-down")}
                ${detailItem(t("size"), documentMetadata.byte_size != null ? compactFileSize(Number(documentMetadata.byte_size)) : "—", "bi-device-hdd")}
                ${detailItem(t("fileType"), documentMetadata.file_extension ? String(documentMetadata.file_extension).toUpperCase() : "—", "bi-file-earmark")}
                ${detailItem(t("mimeType"), documentMetadata.mime_type, "bi-code-square")}
                ${detailItem(t("extractedCharacters"), documentMetadata.extracted_characters != null ? compactNumber(documentMetadata.extracted_characters) : "—", "bi-textarea-t")}
                ${detailItem(t("knowledgeSections"), documentMetadata.chunk_count != null ? compactNumber(documentMetadata.chunk_count) : "—", "bi-columns-gap")}
              </div>
              ${renderKnowledgeMetadataTechnical("checksum", documentMetadata.checksum_sha256, "fingerprint")}
              ${renderKnowledgeMetadataTechnical("stagedPath", documentMetadata.staged_path, "folder2")}
            </section>`
          : "";

        const embeddingCard = hasEmbeddingMetadata
          ? `
            <section class="knowledge-metadata-card">
              <header class="knowledge-metadata-card-header">
                <span class="knowledge-metadata-card-icon embedding"><i class="bi bi-stars" aria-hidden="true"></i></span>
                <div><small>${escapeHtml(t("embeddingConfiguration"))}</small><strong>${escapeHtml(t("embeddingMetadataSummary"))}</strong></div>
              </header>
              <div class="knowledge-metadata-fields">
                ${detailItem(t("embeddingProvider"), embeddingMetadata.provider, "bi-cloud")}
                ${detailItem(t("embeddingModel"), embeddingMetadata.model, "bi-diagram-3")}
                ${detailItem(t("embeddingDimensions"), embeddingMetadata.dimensions != null ? compactNumber(embeddingMetadata.dimensions) : "—", "bi-rulers")}
              </div>
            </section>`
          : "";

        const additionalCard = Object.keys(additionalMetadata).length
          ? `
            <section class="knowledge-metadata-card knowledge-metadata-card-wide">
              <header class="knowledge-metadata-card-header">
                <span class="knowledge-metadata-card-icon neutral"><i class="bi bi-braces" aria-hidden="true"></i></span>
                <div><small>${escapeHtml(t("additionalMetadata"))}</small><strong>${compactNumber(Object.keys(additionalMetadata).length)} ${escapeHtml(t("fields"))}</strong></div>
              </header>
              ${renderStructuredData(additionalMetadata)}
            </section>`
          : "";

        return documentCard || embeddingCard || additionalCard
          ? `<div class="knowledge-metadata-layout">${documentCard}${embeddingCard}${additionalCard}</div>`
          : `<div class="knowledge-metadata-empty"><i class="bi bi-layout-text-window-reverse" aria-hidden="true"></i><span>${escapeHtml(t("noMetadata"))}</span></div>`;
      }

      function renderKnowledgeMetadataTechnical(key, value, icon) {
        if (!value) return "";
        const displayValue = key === "stagedPath"
          ? String(value).split(/[\\\\/]/).filter(Boolean).pop() || String(value)
          : String(value).length > 32
            ? `${String(value).slice(0, 16)}…${String(value).slice(-12)}`
            : String(value);
        const labelKey = key === "checksum" ? "checksum" : "stagedPath";
        return `
          <div class="knowledge-metadata-technical">
            <span><i class="bi bi-${icon} me-1" aria-hidden="true"></i>${escapeHtml(t(labelKey))}</span>
            <code title="${escapeHtml(String(value))}">${escapeHtml(displayValue)}</code>
            <button class="knowledge-metadata-copy" type="button" data-copy-value="${escapeHtml(String(value))}" aria-label="${escapeHtml(t("copyValue"))}" title="${escapeHtml(t("copyValue"))}">
              <i class="bi bi-copy" aria-hidden="true"></i>
            </button>
          </div>`;
      }

      function detailSection(title, icon, content, columns = "") {
        return `<section class="detail-section ${columns}">
          <div class="detail-section-header"><i class="bi ${icon} text-primary" aria-hidden="true"></i><h3 class="h6 mb-0">${escapeHtml(title)}</h3></div>
          <div class="detail-section-body">${content}</div>
        </section>`;
      }

      function renderExecutiveBrief(data) {
        if (!data.brief) {
          return `<div class="panel p-5 text-center"><i class="bi bi-journal-richtext fs-1 text-primary" aria-hidden="true"></i><h2 class="h4 mt-3">${escapeHtml(t("executiveBrief"))}</h2><p class="text-secondary">${escapeHtml(t("noExecutiveBrief"))}</p></div>`;
        }
        const brief = data.brief;
        const content = brief.content || {};
        const actionRows = data.actions.length ? data.actions.map(action => `
          <div class="executive-action d-flex flex-wrap align-items-start gap-3 py-3 border-bottom">
            <span class="stat-icon flex-shrink-0"><i class="bi bi-check2-square" aria-hidden="true"></i></span>
            <div class="flex-grow-1">
              <div class="d-flex flex-wrap justify-content-between gap-2">
                <strong>${escapeHtml(action.title)}</strong>
                ${chip(action.status, null)}
              </div>
              <p class="small text-secondary mb-2">${escapeHtml(action.description || "—")}</p>
              <div class="small text-secondary">
                ${escapeHtml(t("ownerUnit"))}: ${escapeHtml(action.owner_unit || action.owner_subject)}
                · ${escapeHtml(t("priority"))}: ${escapeHtml(humanize(action.priority))}
                · ${escapeHtml(t("due"))}: ${escapeHtml(formatDate(action.due_at))}
              </div>
            </div>
          </div>`).join("") : `<div class="py-4 text-secondary text-center">${escapeHtml(t("noManagementActions"))}</div>`;
        return `
          <div class="row g-4">
            <div class="col-12">
              <section class="panel executive-hero-card">
                <div class="panel-body">
                  <div class="d-flex flex-wrap justify-content-between align-items-start gap-3">
                    <div>
                      <div class="text-uppercase small fw-bold text-primary mb-1">${escapeHtml(t("latestBrief"))}</div>
                      <h2 class="h3 mb-2">${escapeHtml(brief.title)}</h2>
                      <p class="text-secondary mb-0">${escapeHtml(t("asOf"))} ${escapeHtml(formatDate(brief.generated_at || brief.created_at))}</p>
                    </div>
                    ${chip(brief.status, null)}
                  </div>
                  ${content.headline ? `<div class="alert alert-primary border-0 mt-4 mb-0"><i class="bi bi-stars me-2" aria-hidden="true"></i>${escapeHtml(content.headline)}</div>` : ""}
                </div>
              </section>
            </div>
            ${[
              ["materialChanges", "bi-graph-up-arrow", "material"],
              ["keyRisks", "bi-exclamation-triangle", "risk"],
              ["decisionsRequired", "bi-check2-square", "list"]
            ].map(([titleKey, icon, kind]) => `
              <div class="col-12 col-xl-4">
                <section class="panel h-100">
                  <div class="panel-header d-flex align-items-center gap-2">
                    <i class="bi ${icon} text-primary fs-5" aria-hidden="true"></i>
                    <h3 class="h6 mb-0">${escapeHtml(t(titleKey))}</h3>
                  </div>
                  <div class="panel-body executive-json-list">${renderExecutiveInsights(
                    titleKey === "materialChanges" ? content.material_changes
                      : titleKey === "keyRisks" ? content.risks
                      : content.decisions_required,
                    kind
                  )}</div>
                </section>
              </div>`).join("")}
            <div class="col-12">
              <section class="panel">
                <div class="panel-header d-flex align-items-center gap-2">
                  <i class="bi bi-clipboard-check text-primary fs-5" aria-hidden="true"></i>
                  <h3 class="h6 mb-0">${escapeHtml(t("managementActions"))}</h3>
                </div>
                <div class="panel-body py-0">${actionRows}</div>
              </section>
            </div>
          </div>`;
      }

      function renderExecutiveInsights(items, kind) {
        if (!Array.isArray(items) || !items.length) {
          return `<span class="text-secondary">—</span>`;
        }
        if (kind === "list") {
          return `<ul class="insight-list">${items.map(item => `
            <li><i class="bi bi-check2-circle text-primary mt-1" aria-hidden="true"></i><span>${escapeHtml(item)}</span></li>
          `).join("")}</ul>`;
        }
        return `<div class="d-flex flex-column gap-2">${items.map(item => {
          const isRisk = kind === "risk";
          const metricFormatter = (value) => {
            if (value == null) return t("missingValue");
            if (Math.abs(Number(value)) >= 1_000_000) return formatMoney(value, "VND");
            if (String(item.title || "").includes("%")) return `${formatDecimal(value)}%`;
            return compactNumber(value);
          };
          return `<div class="insight-card">
            <div class="d-flex align-items-start gap-2">
              <span class="insight-card-icon"><i class="bi ${isRisk ? "bi-shield-exclamation" : "bi-graph-up-arrow"}" aria-hidden="true"></i></span>
              <div class="min-w-0">
                <strong class="d-block">${escapeHtml(item.title)}</strong>
                ${isRisk
                  ? `<div class="mt-1">${chip(item.severity)}</div><div class="small text-secondary mt-2">${escapeHtml(t("ownerUnit"))}: ${escapeHtml(item.owner || "—")}</div>`
                  : `<div class="d-flex flex-wrap gap-2 mt-2">
                      <span class="badge text-bg-light border">${escapeHtml(t("actualValue"))}: ${escapeHtml(metricFormatter(item.value))}</span>
                      <span class="badge text-bg-light border">${escapeHtml(t("targetValue"))}: ${escapeHtml(metricFormatter(item.target))}</span>
                      <span class="badge ${Number(item.variance) >= 0 ? "text-bg-success" : "text-bg-danger"}">${Number(item.variance) >= 0 ? "+" : ""}${escapeHtml(metricFormatter(item.variance))}</span>
                    </div>`
                }
              </div>
            </div>
          </div>`;
        }).join("")}</div>`;
      }

      function renderInvestmentPipeline(data) {
        if (!data.opportunities.length) {
          return `<div class="panel p-5 text-center"><i class="bi bi-funnel fs-1 text-primary" aria-hidden="true"></i><p class="text-secondary mt-3">${escapeHtml(t("noOpportunities"))}</p></div>`;
        }
        return `
          <section class="panel">
            <div class="panel-header">
              <h2 class="h5 mb-1">${escapeHtml(t("opportunityPipeline"))}</h2>
              <p class="small text-secondary mb-0">${escapeHtml(t("investmentPipelineDescription"))}</p>
            </div>
            <div class="table-responsive">
              <table class="table table-hover align-middle mb-0 workspace-table">
                <thead class="table-light"><tr>
                  <th>${escapeHtml(t("opportunity"))}</th>
                  <th>${escapeHtml(t("legalEntity"))}</th>
                  <th>${escapeHtml(t("lifecycle"))}</th>
                  <th>${escapeHtml(t("verification"))}</th>
                  <th>${escapeHtml(t("askingPrice"))}</th>
                  <th>${escapeHtml(t("ownerUnit"))}</th>
                  <th>${escapeHtml(t("scenarios"))}/${escapeHtml(t("reports"))}</th>
                  <th><span class="visually-hidden">${escapeHtml(t("open"))}</span></th>
                </tr></thead>
                <tbody>${data.opportunities.map(opportunity => `
                  <tr>
                    <td>
                      <strong class="d-block">${escapeHtml(opportunity.name)}</strong>
                      <small class="text-secondary">${escapeHtml(opportunity.opportunity_code)}</small>
                    </td>
                    <td>${escapeHtml(opportunity.legal_entity_code)}</td>
                    <td>${chip(opportunity.status)}</td>
                    <td>${chip(opportunity.verification_status)}</td>
                    <td>${escapeHtml(formatMoney(opportunity.asking_price, opportunity.currency))}</td>
                    <td>${escapeHtml(opportunity.owner_unit)}</td>
                    <td><span class="badge text-bg-light border me-1">${compactNumber(opportunity.scenario_count)}</span><span class="badge text-bg-light border">${compactNumber(opportunity.report_count)}</span></td>
                    <td><button class="btn btn-sm btn-outline-primary" type="button" data-opportunity-id="${escapeHtml(opportunity.id)}" aria-label="${escapeHtml(t("viewAnalysis"))}"><i class="bi bi-eye" aria-hidden="true"></i></button></td>
                  </tr>`).join("")}</tbody>
              </table>
            </div>
          </section>`;
      }

      async function openOpportunityAnalysis(opportunityId) {
        try {
          const detail = await api(`${apiBase}/executive/investment-pipeline/${opportunityId}`);
          const opportunity = detail.opportunity;
          $("record-modal-title").textContent = opportunity.name;
          $("record-modal-subtitle").textContent = `${t("opportunityDetails")} · ${opportunity.opportunity_code}`;
          $("record-modal-body").innerHTML = `
            <div class="row g-4">
              <div class="col-12">
                <div class="d-flex flex-wrap gap-2">${chip(opportunity.status)}${chip(opportunity.verification_status)}</div>
                <p class="text-secondary mt-3 mb-0">${escapeHtml(opportunity.address)}</p>
                <div class="detail-grid mt-3">
                  ${detailItem(t("askingPrice"), formatMoney(opportunity.asking_price, opportunity.currency), "bi-cash-coin")}
                  ${detailItem(t("landArea"), formatArea(opportunity.land_area_m2), "bi-bounding-box")}
                  ${detailItem(t("legalEntity"), opportunity.legal_entity_code, "bi-buildings")}
                  ${detailItem(t("ownerUnit"), opportunity.owner_unit, "bi-people")}
                </div>
              </div>
              <div class="col-12">
                <ul class="nav nav-pills gap-2 mb-3" role="tablist">
                  <li class="nav-item" role="presentation">
                    <button class="nav-link active" type="button" role="tab" data-bs-toggle="tab" data-bs-target="#opportunity-scenarios" aria-selected="true">${escapeHtml(t("scenarios"))} <span class="badge text-bg-light ms-1">${detail.scenarios.length}</span></button>
                  </li>
                  <li class="nav-item" role="presentation">
                    <button class="nav-link" type="button" role="tab" data-bs-toggle="tab" data-bs-target="#opportunity-reports" aria-selected="false">${escapeHtml(t("reports"))} <span class="badge text-bg-light ms-1">${detail.reports.length}</span></button>
                  </li>
                </ul>
                <div class="tab-content">
                  <div id="opportunity-scenarios" class="tab-pane fade show active" role="tabpanel">
                    ${detail.scenarios.length ? detail.scenarios.map(scenario => `
                      <div class="card mb-3 border">
                        <div class="card-body">
                          <div class="d-flex justify-content-between gap-2">
                            <strong>${escapeHtml(scenario.scenario_code)} · v${compactNumber(scenario.version)}</strong>
                            ${chip(scenario.status)}
                          </div>
                          <div class="small text-secondary mb-3">
                            ${escapeHtml(t("calculationVersion"))}: ${escapeHtml(scenario.calculation_version)}
                            · ${escapeHtml(t("currency"))}: ${escapeHtml(scenario.currency)}
                            · ${escapeHtml(t("calculatedAt"))}: ${escapeHtml(formatDate(scenario.calculated_at))}
                          </div>
                          <div class="row g-3">
                            <div class="col-md-6"><h4 class="small fw-semibold">${escapeHtml(t("assumptions"))}</h4>${renderStructuredData(scenario.assumptions)}</div>
                            <div class="col-md-6"><h4 class="small fw-semibold">${escapeHtml(t("results"))}</h4>${renderStructuredData(scenario.results)}</div>
                          </div>
                        </div>
                      </div>`).join("") : `<p class="text-secondary">${escapeHtml(t("noScenarios"))}</p>`}
                  </div>
                  <div id="opportunity-reports" class="tab-pane fade" role="tabpanel">
                    ${detail.reports.length ? detail.reports.map(report => `
                      <div class="card mb-3 border">
                        <div class="card-body">
                          <div class="d-flex justify-content-between gap-2">
                            <strong>${escapeHtml(report.title)} · v${compactNumber(report.version)}</strong>
                            ${chip(report.status)}
                          </div>
                          <div class="small text-secondary my-2">
                            ${escapeHtml(t("calculatedAt"))}: ${escapeHtml(formatDate(report.generated_at))}
                            · ${escapeHtml(t("reviewer"))}: ${escapeHtml(report.reviewed_by || report.approved_by || report.submitted_by || "—")}
                          </div>
                          <h4 class="small fw-semibold">${escapeHtml(t("qualitySummary"))}</h4>
                          <div class="executive-json-list mb-3">${renderStructuredData(report.quality_summary)}</div>
                          <h4 class="small fw-semibold">${escapeHtml(t("sourceSnapshot"))}</h4>
                          <div class="executive-json-list mb-3">${renderStructuredData(report.source_snapshot)}</div>
                          <h4 class="small fw-semibold">${escapeHtml(t("citations"))}</h4>
                          <div class="d-grid gap-2">${(report.citation_ids || []).length
                            ? report.citation_ids.map((citation, index) => `
                              <div class="citation-card">
                                <i class="bi bi-link-45deg text-primary mt-1" aria-hidden="true"></i>
                                <div>
                                  <strong class="small d-block">${escapeHtml(t("sourceEvidence"))} ${index + 1}</strong>
                                  <span class="small text-secondary">${escapeHtml(citation)}</span>
                                </div>
                              </div>`).join("")
                            : `<span class="small text-secondary">—</span>`}</div>
                        </div>
                      </div>
                    `).join("") : `<p class="text-secondary">${escapeHtml(t("noReports"))}</p>`}
                  </div>
                </div>
              </div>
            </div>`;
          $("record-modal-actions").innerHTML = `<button class="btn btn-light border" type="button" data-bs-dismiss="modal">${escapeHtml(t("close"))}</button>`;
          bootstrap.Modal.getOrCreateInstance($("record-modal")).show();
        } catch (error) {
          toast(error.message, "danger");
        }
      }

      function renderProjectPerformance(data) {
        if (!data.projects.length) {
          return `<div class="panel p-5 text-center"><i class="bi bi-building fs-1 text-primary" aria-hidden="true"></i><p class="text-secondary mt-3">${escapeHtml(t("noProjects"))}</p></div>`;
        }
        const projectStats = data.projects.map(project => {
          const inventory = project.inventory_summary || {};
          const total = Object.values(inventory).reduce(
            (sum, value) => sum + Number(value || 0),
            0
          );
          const available = Number(inventory.available || 0);
          const reserved = ["reserved", "booking"].reduce(
            (sum, status) => sum + Number(inventory[status] || 0),
            0
          );
          const contracted = Number(inventory.contracted || 0);
          const sold = Number(inventory.sold || 0);
          const hold = Number(inventory.hold || 0);
          const committed = reserved + contracted + sold;
          return {
            project,
            inventory,
            total,
            available,
            reserved,
            contracted,
            sold,
            hold,
            committed,
            sellThrough: total ? sold / total * 100 : 0,
            commitmentRate: total ? committed / total * 100 : 0,
          };
        });
        const selectedStats = projectStats.find(
          item => String(item.project.id) === state.performanceProjectId
        ) || projectStats[0];
        state.performanceProjectId = String(selectedStats.project.id);
        const portfolio = projectStats.reduce((summary, item) => ({
          projects: summary.projects + 1,
          total: summary.total + item.total,
          available: summary.available + item.available,
          reserved: summary.reserved + item.reserved,
          contracted: summary.contracted + item.contracted,
          sold: summary.sold + item.sold,
          hold: summary.hold + item.hold,
        }), {projects: 0, total: 0, available: 0, reserved: 0, contracted: 0, sold: 0, hold: 0});
        portfolio.sellThrough = portfolio.total ? portfolio.sold / portfolio.total * 100 : 0;
        portfolio.committed = portfolio.reserved + portfolio.contracted + portfolio.sold;
        const selected = selectedStats.project;
        const inventoryRows = [
          ["available", selectedStats.available, "available"],
          ["reserved", selectedStats.reserved, "reserved"],
          ["contracted", selectedStats.contracted, "contracted"],
          ["sold", selectedStats.sold, "sold"],
          ["hold", selectedStats.hold, "hold"],
        ];
        const performanceTone = (metric) => {
          if (metric.target_value == null || metric.value == null) return "neutral";
          const actual = Number(metric.value);
          const target = Number(metric.target_value);
          return metric.direction === "lower"
            ? actual <= target ? "positive" : "warning"
            : metric.direction === "higher"
              ? actual >= target ? "positive" : "warning"
              : Math.abs(actual - target) <= Math.max(Math.abs(target) * 0.05, 1)
                ? "positive"
                : "warning";
        };
        const qualityIssueCount = selected.metrics.filter(
          metric => !["fresh", "final"].includes(metric.quality_status || metric.data_status)
        ).length;
        const actions = [
          selectedStats.available > 0 && selectedStats.sellThrough < 25
            ? t("performanceActionAvailability", {
                count: compactNumber(selectedStats.available)
              })
            : null,
          selectedStats.hold > 0
            ? t("performanceActionHold", {count: compactNumber(selectedStats.hold)})
            : null,
          selectedStats.reserved > 0
            ? t("performanceActionReserved", {count: compactNumber(selectedStats.reserved)})
            : null,
          qualityIssueCount > 0
            ? t("performanceActionQuality", {count: compactNumber(qualityIssueCount)})
            : null,
        ].filter(Boolean);
        return `
          <div class="performance-workspace">
            <div class="performance-summary-strip">
              ${[
                ["bi-buildings", compactNumber(portfolio.projects), t("activeProjects")],
                ["bi-houses", compactNumber(portfolio.total), t("totalUnits")],
                ["bi-house-check", compactNumber(portfolio.available), t("availableForSale")],
                ["bi-pencil-square", compactNumber(portfolio.committed), t("salesPipelineUnits")],
                ["bi-graph-up-arrow", `${formatDecimal(portfolio.sellThrough, 1)}%`, t("sellThroughRate")]
              ].map(([icon, value, label]) => `
                <div class="performance-summary-item">
                  <span class="performance-summary-icon"><i class="bi ${icon}" aria-hidden="true"></i></span>
                  <div><strong>${value}</strong><span>${escapeHtml(label)}</span></div>
                </div>`).join("")}
            </div>

            <div class="performance-layout">
              <section class="panel performance-main-card">
                <div class="performance-project-header">
                  <div>
                    <span class="performance-eyebrow"><i class="bi bi-geo-alt me-1" aria-hidden="true"></i>${escapeHtml(selected.city || t("projectPortfolio"))}</span>
                    <h2 class="h4 mb-1">${escapeHtml(selected.name)}</h2>
                    <p class="text-secondary small mb-0">${escapeHtml(selected.project_code)} · ${escapeHtml(t("performanceSnapshot", {date: formatDate(data.as_of)}))}</p>
                  </div>
                  <div class="performance-project-controls">
                    ${chip(selected.status)}
                    <button class="btn btn-sm btn-primary performance-view-profiles" type="button"
                      data-performance-project-profiles="${escapeHtml(selected.id)}">
                      <i class="bi bi-people me-1" aria-hidden="true"></i>
                      ${escapeHtml(t("viewCustomerProfiles"))}
                      <span class="badge text-bg-light ms-1">${compactNumber(selected.customer_profile_count || 0)}</span>
                    </button>
                    <label class="visually-hidden" for="performance-project-select">${escapeHtml(t("selectProject"))}</label>
                    <select id="performance-project-select" class="form-select form-select-sm">
                      ${projectStats.map(item => `<option value="${escapeHtml(item.project.id)}" ${String(item.project.id) === state.performanceProjectId ? "selected" : ""}>${escapeHtml(item.project.name)}</option>`).join("")}
                    </select>
                  </div>
                </div>
                <div class="performance-project-body">
                  <div class="performance-inventory-hero">
                    <div class="performance-inventory-ring" style="--sell-through:${selectedStats.sellThrough.toFixed(1)}%">
                      <div><strong>${formatDecimal(selectedStats.sellThrough, 1)}%</strong><span>${escapeHtml(t("soldUnits"))}</span></div>
                    </div>
                    <div class="performance-inventory-copy">
                      <div class="d-flex flex-wrap align-items-end justify-content-between gap-2">
                        <div>
                          <span class="text-secondary small">${escapeHtml(t("salesInventoryPosition"))}</span>
                          <h3 class="h2 mb-0">${compactNumber(selectedStats.total)} <small>${escapeHtml(t("units"))}</small></h3>
                        </div>
                        <span class="badge ${selectedStats.commitmentRate >= 50 ? "text-bg-success" : "text-bg-warning"}">
                          ${formatDecimal(selectedStats.commitmentRate, 1)}% ${escapeHtml(t("committed"))}
                        </span>
                      </div>
                      <div class="performance-inventory-bar" aria-label="${escapeHtml(t("inventorySummary"))}">
                        ${inventoryRows.filter(([, count]) => count > 0).map(([status, count]) => `
                          <span class="inventory-segment inventory-${status}"
                            style="width:${selectedStats.total ? count / selectedStats.total * 100 : 0}%"
                            title="${escapeHtml(`${t(status)}: ${compactNumber(count)}`)}"></span>`).join("")}
                      </div>
                      <div class="performance-inventory-legend">
                        ${inventoryRows.map(([status, count]) => `
                          <span><i class="inventory-dot inventory-${status}" aria-hidden="true"></i>${escapeHtml(t(status))} <strong>${compactNumber(count)}</strong></span>`).join("")}
                      </div>
                    </div>
                  </div>

                  <div class="performance-metric-grid">
                    ${(selected.metrics || []).map(metric => {
                      const tone = performanceTone(metric);
                      const variance = metric.target_value == null || metric.value == null
                        ? null
                        : Number(metric.value) - Number(metric.target_value);
                      return `
                        <article class="performance-metric-card performance-${tone}">
                          <div class="performance-metric-top">
                            <span title="${escapeHtml(metricName(metric))}">${escapeHtml(metricName(metric))}</span>
                            ${chip(metric.quality_status || metric.data_status)}
                          </div>
                          <div class="performance-metric-value">${escapeHtml(formatMetricValue(metric))}</div>
                          <div class="performance-metric-comparison">
                            <span>${escapeHtml(t("targetValue"))}: <strong>${escapeHtml(formatMetricValue(metric, "target_value"))}</strong></span>
                            ${variance != null ? `<span class="performance-variance"><i class="bi ${variance >= 0 ? "bi-arrow-up-right" : "bi-arrow-down-right"}" aria-hidden="true"></i>${escapeHtml(formatDecimal(Math.abs(variance), 1))}</span>` : ""}
                          </div>
                          <div class="performance-metric-meta">
                            <i class="bi bi-clock me-1" aria-hidden="true"></i>${escapeHtml(formatDate(metric.as_of))}
                            <span aria-hidden="true">·</span>
                            <i class="bi bi-database me-1" aria-hidden="true"></i>${escapeHtml(metric.source_system || "—")}
                          </div>
                        </article>`;
                    }).join("") || `<div class="performance-empty-metrics"><i class="bi bi-clipboard-data" aria-hidden="true"></i>${escapeHtml(t("noProjectKpis"))}</div>`}
                  </div>
                </div>
              </section>

              <aside class="performance-side-stack">
                <section class="panel performance-action-card">
                  <div class="panel-header">
                    <div><span class="performance-eyebrow">${escapeHtml(t("salesFocus"))}</span><h3 class="h6 mb-0">${escapeHtml(t("priorityActions"))}</h3></div>
                    <i class="bi bi-lightbulb text-warning fs-4" aria-hidden="true"></i>
                  </div>
                  <div class="panel-body">
                    ${actions.length ? actions.map(action => `<div class="performance-action-item"><i class="bi bi-arrow-up-right-circle" aria-hidden="true"></i><span>${escapeHtml(action)}</span></div>`).join("")
                      : `<div class="performance-all-clear"><i class="bi bi-check2-circle" aria-hidden="true"></i><span>${escapeHtml(t("performanceNoActions"))}</span></div>`}
                  </div>
                </section>
                <section class="panel">
                  <div class="panel-header"><h3 class="h6 mb-0">${escapeHtml(t("projectSalesFunnel"))}</h3></div>
                  <div class="panel-body performance-funnel">
                    ${[
                      ["available", selectedStats.available, "bi-house-door"],
                      ["reserved", selectedStats.reserved, "bi-bookmark-check"],
                      ["contracted", selectedStats.contracted, "bi-file-earmark-check"],
                      ["sold", selectedStats.sold, "bi-key"]
                    ].map(([status, count, icon], index) => `
                      <div class="performance-funnel-row">
                        <span class="performance-funnel-icon"><i class="bi ${icon}" aria-hidden="true"></i></span>
                        <div><span>${escapeHtml(t(status))}</span><strong>${compactNumber(count)}</strong></div>
                        <small>${selectedStats.total ? formatDecimal(count / selectedStats.total * 100, 1) : "0"}%</small>
                        ${index < 3 ? `<i class="bi bi-chevron-down performance-funnel-chevron" aria-hidden="true"></i>` : ""}
                      </div>`).join("")}
                  </div>
                </section>
              </aside>
            </div>

            <section class="panel performance-ranking-card">
              <div class="panel-header d-flex align-items-center justify-content-between gap-2">
                <div><h3 class="h6 mb-1">${escapeHtml(t("portfolioSalesRanking"))}</h3><small class="text-secondary">${escapeHtml(t("portfolioSalesRankingHint"))}</small></div>
                <span class="badge text-bg-light border">${compactNumber(projectStats.length)} ${escapeHtml(t("projects"))}</span>
              </div>
              <div class="table-responsive">
                <table class="table performance-ranking-table align-middle mb-0">
                  <thead><tr>
                    <th>${escapeHtml(t("project"))}</th><th>${escapeHtml(t("totalUnits"))}</th>
                    <th>${escapeHtml(t("available"))}</th><th>${escapeHtml(t("salesPipelineUnits"))}</th>
                    <th>${escapeHtml(t("sellThroughRate"))}</th><th>${escapeHtml(t("inventoryStatus"))}</th>
                  </tr></thead>
                  <tbody>${[...projectStats].sort((a, b) => b.sellThrough - a.sellThrough).map(item => `
                    <tr class="${String(item.project.id) === state.performanceProjectId ? "is-selected" : ""}">
                      <td>
                        <button class="performance-project-row" type="button"
                          data-performance-project-profiles="${escapeHtml(item.project.id)}">
                          <strong>${escapeHtml(item.project.name)}</strong>
                          <span>${escapeHtml(item.project.city || "—")} · ${compactNumber(item.project.customer_profile_count || 0)} ${escapeHtml(t("customerProfiles"))}</span>
                        </button>
                      </td>
                      <td>${compactNumber(item.total)}</td><td>${compactNumber(item.available)}</td>
                      <td>${compactNumber(item.committed)}</td>
                      <td><div class="performance-rate"><strong>${formatDecimal(item.sellThrough, 1)}%</strong><span><i style="width:${Math.min(item.sellThrough, 100)}%"></i></span></div></td>
                      <td>${chip(item.project.status)}</td>
                    </tr>`).join("")}</tbody>
                </table>
              </div>
            </section>
          </div>`;
      }

      function bindProjectPerformanceActions() {
        const select = $("performance-project-select");
        if (select) {
          select.addEventListener("change", () => {
            state.performanceProjectId = select.value;
            const content = $("executive-content");
            content.innerHTML = renderProjectPerformance(state.projectPerformance);
            bindProjectPerformanceActions();
          });
        }
        LeoAdminDom.all("[data-performance-project-profiles]").forEach(button => {
          button.addEventListener("click", () => {
            state.performanceProjectId = button.dataset.performanceProjectProfiles;
            openProjectProfiles(button.dataset.performanceProjectProfiles);
          });
        });
      }

      async function openProjectProfiles(projectId) {
        state.projectProfiles.projectId = projectId;
        state.projectProfiles.page = 1;
        state.projectProfiles.search = "";
        state.projectProfiles.profileKind = "";
        $("project-profiles-search").value = "";
        LeoAdminDom.all("[data-profile-kind]").forEach(button => {
          button.classList.toggle("active", button.dataset.profileKind === "");
        });
        bootstrap.Modal.getOrCreateInstance($("project-profiles-modal")).show();
        await loadProjectProfiles();
      }

      async function loadProjectProfiles() {
        const stateElement = $("project-profiles-state");
        const list = $("project-profiles-list");
        const pagination = $("project-profiles-pagination");
        stateElement.classList.remove("d-none");
        stateElement.innerHTML = `<div class="spinner-border text-primary" aria-hidden="true"></div><div class="mt-2">${escapeHtml(t("loadingCustomerProfiles"))}</div>`;
        list.classList.add("d-none");
        pagination.classList.add("d-none");
        try {
          const params = new URLSearchParams({
            page: String(state.projectProfiles.page),
            page_size: String(state.projectProfiles.pageSize),
          });
          if (state.projectProfiles.search) {
            params.set("search", state.projectProfiles.search);
          }
          if (state.projectProfiles.profileKind) {
            params.set("profile_kind", state.projectProfiles.profileKind);
          }
          const data = await api(
            `${apiBase}/executive/project-performance/${encodeURIComponent(state.projectProfiles.projectId)}/profiles?${params}`
          );
          $("project-profiles-title").textContent = data.project_name;
          $("project-profiles-subtitle").textContent = t("projectProfilesSubtitle", {
            count: compactNumber(data.total),
          });
          $("project-profiles-all-count").textContent = compactNumber(
            data.lead_count + data.customer_count
          );
          $("project-profiles-lead-count").textContent = compactNumber(data.lead_count);
          $("project-profiles-customer-count").textContent = compactNumber(data.customer_count);
          list.innerHTML = data.items.length ? data.items.map(profile => {
            const metadata = profile.metadata || {};
            const name = profile.full_name || t("anonymousCustomer");
            const initials = name.split(/\s+/).filter(Boolean).slice(-2).map(part => part[0]).join("").toUpperCase();
            const isCustomer = profile.profile_kind === "customer";
            const transaction = metadata.transaction || {};
            return `
              <article class="project-profile-card project-profile-${profile.profile_kind}">
                <div class="project-profile-card-top">
                  <span class="project-profile-avatar">${escapeHtml(initials || "—")}</span>
                  <div class="min-w-0">
                    <strong class="d-block text-truncate">${escapeHtml(name)}</strong>
                    <span class="project-profile-kind">
                      <i class="bi ${isCustomer ? "bi-key-fill" : "bi-megaphone"}" aria-hidden="true"></i>
                      ${escapeHtml(isCustomer ? t("realCustomer") : t("digitalLead"))}
                    </span>
                  </div>
                  ${chip(profile.profile_status)}
                </div>
                <dl class="project-profile-details">
                  <div><dt><i class="bi bi-envelope" aria-hidden="true"></i><span class="visually-hidden">${escapeHtml(t("email"))}</span></dt><dd>${escapeHtml(profile.email || "—")}</dd></div>
                  <div><dt><i class="bi bi-telephone" aria-hidden="true"></i><span class="visually-hidden">${escapeHtml(t("phone"))}</span></dt><dd>${escapeHtml(profile.phone || "—")}</dd></div>
                  <div><dt><i class="bi bi-cash-stack" aria-hidden="true"></i><span class="visually-hidden">${escapeHtml(t("budgetRange"))}</span></dt><dd>${escapeHtml(formatBudgetRange(metadata.budget_min_vnd, metadata.budget_max_vnd))}</dd></div>
                  <div><dt><i class="bi bi-house-door" aria-hidden="true"></i><span class="visually-hidden">${escapeHtml(t("bedroomPreference"))}</span></dt><dd>${metadata.preferred_bedrooms ? escapeHtml(t("bedroomCount", {count: compactNumber(metadata.preferred_bedrooms)})) : "—"}</dd></div>
                  <div><dt><i class="bi ${isCustomer ? "bi-receipt" : "bi-funnel"}" aria-hidden="true"></i><span class="visually-hidden">${escapeHtml(isCustomer ? t("transaction") : t("leadStage"))}</span></dt><dd>${escapeHtml(isCustomer
                    ? `${transaction.transaction_code || "—"} · ${formatMoney(transaction.amount_vnd)}`
                    : humanize(metadata.lead_stage))}</dd></div>
                </dl>
                <div class="project-profile-footer">
                  <span><i class="bi ${isCustomer ? "bi-check2-circle" : "bi-broadcast"} me-1" aria-hidden="true"></i>${escapeHtml(isCustomer
                    ? t("transactionVerified")
                    : humanize(metadata.acquisition_channel || "—"))}</span>
                  <span>${escapeHtml(profile.last_contact_at ? formatDate(profile.last_contact_at) : "—")}</span>
                </div>
              </article>`;
          }).join("") : `<div class="project-profiles-empty"><i class="bi bi-person-x" aria-hidden="true"></i><span>${escapeHtml(t("noCustomerProfiles"))}</span></div>`;
          stateElement.classList.add("d-none");
          list.classList.remove("d-none");
          pagination.classList.toggle("d-none", data.total <= data.page_size);
          const start = data.total ? (data.page - 1) * data.page_size + 1 : 0;
          const end = Math.min(data.page * data.page_size, data.total);
          $("project-profiles-count").textContent = t("profilePageRange", {
            start: compactNumber(start),
            end: compactNumber(end),
            total: compactNumber(data.total),
          });
          $("project-profiles-previous").disabled = data.page <= 1;
          $("project-profiles-next").disabled = !data.has_next;
        } catch (error) {
          stateElement.textContent = error.message;
          showError(error.message);
        }
      }

      function formatBudgetRange(min, max) {
        if (min == null && max == null) return "—";
        if (min == null) return `≤ ${formatMoney(max)}`;
        if (max == null) return `≥ ${formatMoney(min)}`;
        return `${compactNumber(Number(min) / 1_000_000)}–${compactNumber(Number(max) / 1_000_000)} ${t("millionVnd")}`;
      }

      function formatMetricValue(metric, field = "value") {
        const value = metric[field];
        if (value == null) return t("missingValue");
        if (metric.unit === "percent") return `${formatDecimal(value)}%`;
        if (metric.currency) return formatMoney(value, metric.currency);
        return `${formatDecimal(value)}${metric.unit && metric.unit !== "count" ? ` ${metric.unit}` : ""}`;
      }

      async function loadExecutiveWorkspace() {
        const config = executiveConfig[state.view];
        if (!config) return;
        clearError();
        $("executive-loading").classList.remove("d-none");
        $("executive-content").classList.add("d-none");
        try {
          const data = await api(`${apiBase}${config.endpoint}`);
          if (state.view === "project-performance") state.projectPerformance = data;
          const content = $("executive-content");
          if (state.view === "executive-brief") content.innerHTML = renderExecutiveBrief(data);
          if (state.view === "investment-pipeline") {
            content.innerHTML = renderInvestmentPipeline(data);
            LeoAdminDom.all("[data-opportunity-id]", content).forEach(button => {
              button.addEventListener("click", () => openOpportunityAnalysis(button.dataset.opportunityId));
            });
          }
          if (state.view === "project-performance") {
            content.innerHTML = renderProjectPerformance(data);
            bindProjectPerformanceActions();
          }
          $("executive-loading").classList.add("d-none");
          content.classList.remove("d-none");
        } catch (error) {
          $("executive-loading").innerHTML = `<div class="alert alert-warning">${escapeHtml(error.message)}</div>`;
          showError(error.message);
        }
      }

      function showView(view, options = {}) {
        const requestedView = (
          moduleConfig[view]
          || executiveConfig[view]
          || ["overview", "enterprise-chat", "user-management", "customer-profiles", "surveys"].includes(view)
        )
          ? view
          : "overview";
        state.view = requestedView;
        const accessAllowed = canAccessView(state.view);
        state.page = 1;
        state.filters = {};
        state.quickFilters = {};
        LeoAdminDom.all("[data-view]").forEach(button => {
          const active = button.dataset.view === state.view;
          button.classList.toggle("active", active);
          button.setAttribute("aria-selected", active ? "true" : "false");
          button.tabIndex = active ? 0 : -1;
        });
        LeoAdminDom.all("[data-view-link]").forEach(link => {
          const active = !link.dataset.navExclude && link.dataset.viewLink === state.view;
          link.classList.toggle("active", active);
          if (active) link.setAttribute("aria-current", "page");
          else link.removeAttribute("aria-current");
        });
        syncNavigationGroups();
        const isList = accessAllowed && Boolean(moduleConfig[state.view]);
        const isExecutive = accessAllowed && Boolean(executiveConfig[state.view]);
        const isEnterpriseChat = accessAllowed && state.view === "enterprise-chat";
        const isCustomerProfiles = accessAllowed && state.view === "customer-profiles";
        const isSurvey = accessAllowed && state.view === "surveys";
        document.body.classList.toggle("enterprise-chat-active", isEnterpriseChat);
        document.body.classList.toggle(
          "processing-jobs-active",
          accessAllowed && state.view === "work-runs"
        );
        $("user-management-view").classList.toggle(
          "d-none",
          !accessAllowed || state.view !== "user-management"
        );
        $("access-restricted-view").classList.toggle("d-none", accessAllowed);
        $("access-restricted-role").textContent = t("accessRestrictedRole", {role: state.role});
        $("linked-view").classList.toggle("d-none", !accessAllowed || state.view === "overview" || isList || isExecutive || isEnterpriseChat || isCustomerProfiles || isSurvey || state.view === "user-management");
        $("overview-view").classList.toggle("d-none", !accessAllowed || state.view !== "overview");
        $("list-view").classList.toggle("d-none", !isList);
        $("executive-view").classList.toggle("d-none", !isExecutive);
        $("enterprise-chat-view").classList.toggle("d-none", !isEnterpriseChat);
        $("customer-profiles-view").classList.toggle("d-none", !isCustomerProfiles);
        $("survey-management-view").classList.toggle("d-none", !isSurvey);
        const title = state.view === "overview"
          ? t("tenantKnowledge")
          : isEnterpriseChat
            ? t("aiAgents")
          : state.view === "user-management"
            ? t("userManagement")
          : isCustomerProfiles
            ? t("customerProfile")
          : isSurvey
            ? t("surveys")
          : (moduleConfig[state.view]
            ? moduleTitle(moduleConfig[state.view])
            : executiveConfig[state.view]
              ? t(executiveConfig[state.view].titleKey)
              : humanize(state.view));
        $("topbar-title").textContent = accessAllowed ? title : t("accessRestrictedTitle");
        $("page-title").textContent = !accessAllowed
          ? t("accessRestrictedTitle")
          : state.view === "overview" ? t("tenantKnowledgeManagement") : title;
        $("page-description").textContent = !accessAllowed
          ? t("accessRestrictedDescription")
          : state.view === "overview"
          ? t("tenantKnowledgeDescription")
          : isEnterpriseChat
            ? t("enterpriseChatDescription")
          : state.view === "user-management"
            ? t("userManagementDescription")
          : isCustomerProfiles
            ? t("customerProfilesDescription")
          : isSurvey
            ? t("surveysDescription")
          : (moduleConfig[state.view]
            ? moduleDescription(moduleConfig[state.view])
            : executiveConfig[state.view]
              ? t(executiveConfig[state.view].descriptionKey)
              : t("linkedWorkspaceDescription"));
        const url = new URL(location.href);
        url.searchParams.set("view", state.view);
        if (sessionId) url.searchParams.set("sid",sessionId);
        if (options.updateHistory !== false) {
          history.pushState({view: state.view}, "", url);
        } else if (options.replaceHistory) {
          history.replaceState({view: state.view}, "", url);
        }
        if (!accessAllowed) {
          clearError();
        } else if (state.view === "overview") {
          if (!state.overview) loadOverview();
        } else if (isList) {
          $("list-search").value = "";
          loadList();
        } else if (isExecutive) {
          loadExecutiveWorkspace();
        } else if (state.view === "user-management") {
          loadDashboardUsers();
        } else if (isCustomerProfiles) {
          loadCustomerProfiles();
        } else if (isSurvey) {
          window.LeoSurveyManagement?.show({
            sessionId,
            role: state.role,
            tenantId: document.body.dataset.tenantId,
            language: state.language,
            canManage: effectivePermissions().surveys?.manage === true,
          });
        } else if (isEnterpriseChat) {
          loadEnterpriseKnowledgeSources();
        } else if (!isEnterpriseChat) {
          $("linked-view-title").textContent = title;
          $("linked-view-description").textContent = t("linkedWorkspaceDescription");
        }
        setSidebarOpen(false);
      }

      function detailHero(record, icon, title, subtitle, badges = []) {
        const image = recordImage(record);
        return `<div class="detail-hero mb-4 ${image ? "detail-hero-with-image" : ""}">
          ${image ? `<img class="detail-hero-image" src="${escapeHtml(image)}" alt="${escapeHtml(title)}">` : ""}
          <div class="d-flex align-items-start gap-3">
            <span class="detail-summary-icon"><i class="bi ${icon}" aria-hidden="true"></i></span>
            <div class="min-w-0 flex-grow-1">
              <h2 class="h4 mb-1">${escapeHtml(title)}</h2>
              <p class="text-secondary mb-2">${escapeHtml(subtitle || "")}</p>
              <div class="d-flex flex-wrap gap-2">${badges.map(value => chip(value)).join("")}</div>
            </div>
          </div>
        </div>`;
      }

      function detailTabs(tabs) {
        const tabId = `detail-${Math.random().toString(36).slice(2)}`;
        return `<ul class="nav nav-pills record-nav-tabs flex-wrap gap-2 mb-3" role="tablist">
          ${tabs.map((tab, index) => `<li class="nav-item" role="presentation">
            <button class="nav-link ${index === 0 ? "active" : ""}" type="button" role="tab"
              data-bs-toggle="tab" data-bs-target="#${tabId}-${index}" aria-selected="${index === 0}">
              <i class="bi ${tab.icon}" aria-hidden="true"></i>${escapeHtml(tab.label)}
            </button>
          </li>`).join("")}
        </ul>
        <div class="tab-content">
          ${tabs.map((tab, index) => `<div id="${tabId}-${index}" class="tab-pane fade ${index === 0 ? "show active" : ""}" role="tabpanel">${tab.content}</div>`).join("")}
        </div>`;
      }

      async function copyMetadataValue(button) {
        const value = button.dataset.copyValue || "";
        if (!value) return;
        try {
          await navigator.clipboard.writeText(value);
        } catch {
          const textarea = document.createElement("textarea");
          textarea.value = value;
          textarea.setAttribute("readonly", "");
          textarea.style.position = "fixed";
          textarea.style.opacity = "0";
          document.body.append(textarea);
          textarea.select();
          document.execCommand("copy");
          textarea.remove();
        }
        button.innerHTML = '<i class="bi bi-check2" aria-hidden="true"></i>';
        toast(t("copied"));
        window.setTimeout(() => {
          button.innerHTML = '<i class="bi bi-copy" aria-hidden="true"></i>';
        }, 1600);
      }

      function bindKnowledgeMetadataCopyActions() {
        LeoAdminDom.all("[data-copy-value]", $("record-modal")).forEach(button => {
          button.addEventListener("click", () => copyMetadataValue(button));
        });
      }

      function renderLegalEntityDetail(record) {
        const relationships = record.relationships;
        return detailHero(
          record,
          "bi-buildings",
          record.legal_name,
          [record.trading_name, record.legal_entity_code].filter(Boolean).join(" · "),
          [record.status]
        ) + detailTabs([
          {
            label: t("overview"),
            icon: "bi-grid",
            content: `<div class="detail-grid">
              ${detailItem(t("registrationNumber"), record.registration_number, "bi-card-text")}
              ${detailItem(t("taxId"), record.tax_code, "bi-receipt")}
              ${detailItem(t("currency"), record.default_currency, "bi-cash-coin")}
              ${detailItem(t("timezone"), record.timezone, "bi-clock")}
              ${detailItem(t("country"), record.country, "bi-globe2")}
              ${detailItem(t("parent"), record.parent_legal_entity_code || "—", "bi-diagram-3")}
            </div>`
          },
          {
            label: t("relationships"),
            icon: "bi-diagram-3",
            content: renderLegalEntityRelationships(relationships),
          },
          {
            label: t("metadata"),
            icon: "bi-braces-asterisk",
            content: renderStructuredData(record.metadata)
          },
          {
            label: t("timeline"),
            icon: "bi-clock-history",
            content: `<div class="detail-grid">
              ${detailItem(t("created"), formatDate(record.created_at), "bi-calendar-plus")}
              ${detailItem(t("updated"), formatDate(record.updated_at), "bi-calendar-check")}
            </div>`
          }
        ]);
      }

      function renderUnitImageGallery(record) {
        const images = recordImages(record);
        if (!images.length) return "";
        return `<section class="unit-image-gallery" aria-label="${escapeHtml(t("unitImageGallery"))}">
          <div class="unit-image-gallery-heading">
            <div><span>${escapeHtml(t("propertyVisuals"))}</span><h3>${escapeHtml(t("unitImageGallery"))}</h3></div>
            <span class="badge text-bg-light border">${escapeHtml(t("imageCount", {count: images.length}))}</span>
          </div>
          <div class="unit-image-gallery-layout">
            <div class="unit-image-gallery-main">
              <img data-unit-gallery-main src="${escapeHtml(images[0])}" alt="${escapeHtml(recordName(record))}">
              <span>${escapeHtml(t("coverImage"))}</span>
            </div>
            <div class="unit-image-gallery-thumbnails">
              ${images.map((image, index) => `<button class="${index === 0 ? "active" : ""}" type="button" data-unit-gallery-image="${escapeHtml(image)}" aria-label="${escapeHtml(t("viewUnitImage", {number: index + 1}))}">
                <img src="${escapeHtml(image)}" alt="${escapeHtml(t("unitImageNumber", {number: index + 1}))}" loading="lazy">
              </button>`).join("")}
            </div>
          </div>
        </section>`;
      }

      function bindUnitGallery() {
        const main = LeoAdminDom.one("[data-unit-gallery-main]", $("record-modal"));
        if (!main) return;
        LeoAdminDom.all("[data-unit-gallery-image]", $("record-modal")).forEach(button => {
          button.addEventListener("click", () => {
            main.src = button.dataset.unitGalleryImage;
            LeoAdminDom.all("[data-unit-gallery-image]", $("record-modal")).forEach(item =>
              item.classList.toggle("active", item === button)
            );
          });
        });
      }

      function renderLegalEntityRelationships(data) {
        if (!data) {
          return `<div class="legal-relationship-loading"><div class="spinner-border spinner-border-sm text-primary" aria-hidden="true"></div><span>${escapeHtml(t("loadingRelationships"))}</span></div>`;
        }
        const metrics = data.metrics || {};
        const metricCards = [
          ["bi-diagram-2", "subsidiaryCount", metrics.subsidiary_count],
          ["bi-buildings", "projectCount", metrics.project_count],
          ["bi-houses", "unitCount", metrics.unit_count],
          ["bi-house-check", "availableUnits", metrics.available_units],
          ["bi-bullseye", "opportunityCount", metrics.opportunity_count],
          ["bi-cash-coin", "investmentExposure", metrics.opportunity_value],
        ];
        const projectRows = (data.projects || []).map(project => `
          <button class="legal-relationship-item" type="button"
            data-related-project="${escapeHtml(project.id)}">
            <span class="legal-relationship-item-icon"><i class="bi bi-buildings" aria-hidden="true"></i></span>
            <span class="min-w-0">
              <strong>${escapeHtml(project.name)}</strong>
              <small>${escapeHtml(project.project_code)} · ${escapeHtml(project.city || "—")}</small>
            </span>
            <span class="legal-relationship-item-meta">
              ${compactNumber(project.available_units || 0)} / ${compactNumber(project.unit_count || 0)}
              <small>${escapeHtml(t("availableInventory"))}</small>
            </span>
            <i class="bi bi-chevron-right text-secondary" aria-hidden="true"></i>
          </button>`).join("");
        const opportunityRows = (data.opportunities || []).map(opportunity => `
          <button class="legal-relationship-item" type="button"
            data-related-opportunity="${escapeHtml(opportunity.id)}">
            <span class="legal-relationship-item-icon opportunity"><i class="bi bi-bullseye" aria-hidden="true"></i></span>
            <span class="min-w-0">
              <strong>${escapeHtml(opportunity.name)}</strong>
              <small>${escapeHtml(opportunity.opportunity_code)} · ${escapeHtml(humanize(opportunity.verification_status))}</small>
            </span>
            <span class="legal-relationship-item-meta">
              ${escapeHtml(formatMoney(opportunity.asking_price, opportunity.currency || "VND"))}
              <small>${escapeHtml(humanize(opportunity.status))}</small>
            </span>
            <i class="bi bi-chevron-right text-secondary" aria-hidden="true"></i>
          </button>`).join("");
        return `
          <div class="legal-relationship-overview">
            <div class="legal-relationship-lineage">
              ${data.parent ? `<button class="lineage-node lineage-parent" type="button" data-related-entity="${escapeHtml(data.parent.id)}"><i class="bi bi-building-up" aria-hidden="true"></i><span><small>${escapeHtml(t("parentEntity"))}</small><strong>${escapeHtml(data.parent.legal_name)}</strong></span></button><i class="bi bi-arrow-down" aria-hidden="true"></i>` : ""}
              <div class="lineage-node lineage-current"><i class="bi bi-buildings" aria-hidden="true"></i><span><small>${escapeHtml(t("selectedEntity"))}</small><strong>${escapeHtml(data.entity.legal_name)}</strong></span></div>
              ${data.subsidiaries?.length ? `<i class="bi bi-arrow-down" aria-hidden="true"></i><div class="lineage-children">${data.subsidiaries.map(child => `<button class="lineage-child" type="button" data-related-entity="${escapeHtml(child.id)}"><i class="bi bi-building" aria-hidden="true"></i>${escapeHtml(child.trading_name || child.legal_name)}</button>`).join("")}</div>` : ""}
            </div>
            <div class="legal-relationship-metrics">
              ${metricCards.map(([icon, label, value]) => `
                <div><i class="bi ${icon}" aria-hidden="true"></i><strong>${label === "investmentExposure" ? escapeHtml(formatMoney(value)) : compactNumber(value || 0)}</strong><span>${escapeHtml(t(label))}</span></div>`).join("")}
            </div>
            <div class="legal-relationship-grid">
              <section>
                <div class="legal-relationship-section-title"><span><i class="bi bi-buildings me-1" aria-hidden="true"></i>${escapeHtml(t("projectsUnits"))}</span><span class="badge text-bg-light border">${compactNumber(metrics.project_count || 0)}</span></div>
                <div class="legal-relationship-list">${projectRows || `<div class="legal-relationship-empty">${escapeHtml(t("noProjects"))}</div>`}</div>
              </section>
              <section>
                <div class="legal-relationship-section-title"><span><i class="bi bi-bullseye me-1" aria-hidden="true"></i>${escapeHtml(t("investmentOpportunities"))}</span><span class="badge text-bg-light border">${compactNumber(metrics.opportunity_count || 0)}</span></div>
                <div class="legal-relationship-list">${opportunityRows || `<div class="legal-relationship-empty">${escapeHtml(t("noOpportunities"))}</div>`}</div>
              </section>
            </div>
          </div>`;
      }

      function renderProjectDetail(record) {
        return detailHero(
          record,
          "bi-building-check",
          record.name,
          [record.project_code, record.city, record.project_type].filter(Boolean).join(" · "),
          [record.status, record.sales_approval_status]
        ) + detailTabs([
          {
            label: t("projectOverview"),
            icon: "bi-building",
            content: `<div class="row g-3">
              <div class="col-lg-7">${detailSection(t("location"), "bi-geo-alt", `
                <div class="detail-grid">
                  ${detailItem(t("address"), record.address, "bi-pin-map")}
                  ${detailItem(t("district"), record.district, "bi-map")}
                  ${detailItem(t("city"), record.city, "bi-buildings")}
                  ${detailItem(t("region"), record.region_id, "bi-globe-asia-australia")}
                </div>`)}
              </div>
              <div class="col-lg-5">${detailSection(t("ownership"), "bi-shield-check", `
                <div class="detail-grid">
                  ${detailItem(t("legalEntity"), record.legal_entity_code, "bi-buildings")}
                  ${detailItem(t("publishedAt"), formatDate(record.published_at), "bi-calendar-check")}
                </div>`)}
              </div>
              <div class="col-12">${detailSection(t("description"), "bi-card-text", `<p class="mb-0">${escapeHtml(record.description || "—")}</p>`)}</div>
            </div>`
          },
          {
            label: t("attributes"),
            icon: "bi-sliders",
            content: renderStructuredData(attributesWithoutImage(record.attributes))
          },
          {
            label: t("sourceLineage"),
            icon: "bi-diagram-3",
            content: `<div class="detail-grid">
              ${detailItem(t("source"), record.source_system, "bi-database")}
              ${detailItem(t("sourceRecord"), record.source_record_id, "bi-file-earmark-text")}
              ${detailItem(t("sourceUpdated"), formatDate(record.source_updated_at), "bi-arrow-clockwise")}
            </div>`
          }
        ]);
      }

      function renderOpportunityDetail(record) {
        return detailHero(
          record,
          "bi-bullseye",
          record.name,
          [record.opportunity_code, record.address].filter(Boolean).join(" · "),
          [record.status, record.verification_status]
        ) + detailTabs([
          {
            label: t("investmentSnapshot"),
            icon: "bi-cash-stack",
            content: `<div class="detail-grid">
              ${detailItem(t("askingPrice"), formatMoney(record.asking_price, record.currency), "bi-cash-coin")}
              ${detailItem(t("landArea"), formatArea(record.land_area_m2), "bi-bounding-box")}
              ${detailItem(t("ownerUnit"), record.owner_unit, "bi-people")}
              ${detailItem(t("owner"), record.owner_subject, "bi-person-badge")}
              ${detailItem(t("legalEntity"), record.legal_entity_code, "bi-buildings")}
              ${detailItem(t("linkedProject"), record.project_id ? t("linked") : "—", "bi-link-45deg")}
            </div>`
          },
          {
            label: t("verificationDetails"),
            icon: "bi-patch-check",
            content: renderStructuredData(record.attributes)
          },
          {
            label: t("sourceLineage"),
            icon: "bi-diagram-3",
            content: `<div class="detail-grid">
              ${detailItem(t("source"), record.source_system, "bi-database")}
              ${detailItem(t("sourceRecord"), record.source_record_id, "bi-file-earmark-text")}
              ${detailItem(t("updated"), formatDate(record.updated_at), "bi-calendar-check")}
            </div>`
          }
        ]);
      }

      function renderKnowledgeSourceDetail(record) {
        const approvalIcon = record.approval_status === "approved"
          ? "bi-patch-check-fill"
          : record.approval_status === "pending_review"
            ? "bi-hourglass-split"
            : record.approval_status === "rejected"
              ? "bi-x-circle"
              : "bi-shield-lock";
        const sourceIcon = record.source_type === "uploaded_document"
          ? "bi-file-earmark-arrow-up"
          : record.source_type === "knowledge_base_article"
            ? "bi-journal-richtext"
            : record.source_type === "report_analytics"
              ? "bi-file-earmark-bar-graph"
              : record.source_type === "web_page"
                ? "bi-globe2"
                : "bi-file-earmark-richtext";
        return detailHero(
          record,
          sourceIcon,
          record.name,
          record.code_name || record.uri || "",
          [record.status, record.approval_status, record.visibility_scope]
        ) + `
          <div class="knowledge-source-summary-grid" aria-label="${escapeHtml(t("sourceSummary"))}">
            <article class="knowledge-source-summary-card">
              <span class="knowledge-source-summary-icon"><i class="bi ${approvalIcon}" aria-hidden="true"></i></span>
              <div><small>${escapeHtml(t("approval"))}</small><strong>${escapeHtml(humanize(record.approval_status))}</strong></div>
            </article>
            <article class="knowledge-source-summary-card">
              <span class="knowledge-source-summary-icon"><i class="bi ${record.status === "active" ? "bi-database-check" : "bi-arrow-repeat"}" aria-hidden="true"></i></span>
              <div><small>${escapeHtml(t("ingestion"))}</small><strong>${escapeHtml(humanize(record.status))}</strong></div>
            </article>
            <article class="knowledge-source-summary-card">
              <span class="knowledge-source-summary-icon"><i class="bi bi-eye" aria-hidden="true"></i></span>
              <div><small>${escapeHtml(t("visibility"))}</small><strong>${escapeHtml(humanize(record.visibility_scope))}</strong></div>
            </article>
            <article class="knowledge-source-summary-card">
              <span class="knowledge-source-summary-icon"><i class="bi bi-people" aria-hidden="true"></i></span>
              <div><small>${escapeHtml(t("responsibleTeam"))}</small><strong>${escapeHtml(record.owner_unit || "—")}</strong></div>
            </article>
          </div>
        ` + detailTabs([
          {
            label: t("governance"),
            icon: "bi-shield-check",
            content: `<div class="detail-grid">
              ${detailItem(t("approval"), humanize(record.approval_status), "bi-patch-check")}
              ${detailItem(t("visibility"), humanize(record.visibility_scope), "bi-eye")}
              ${detailItem(t("ingestion"), humanize(record.status), "bi-arrow-repeat")}
              ${detailItem(t("ownerUnit"), record.owner_unit, "bi-people")}
              ${detailItem(t("approvedBy"), record.approved_by, "bi-person-check")}
              ${detailItem(t("approvedAt"), formatDate(record.approved_at), "bi-calendar-check")}
              ${detailItem(t("effectiveFrom"), formatDate(record.effective_from), "bi-calendar-event")}
              ${detailItem(t("effectiveUntil"), formatDate(record.effective_until), "bi-calendar-x")}
            </div>`
          },
          {
            label: t("sourceDetails"),
            icon: "bi-file-text",
            content: `<div class="knowledge-source-details-intro">
                <div class="knowledge-source-details-intro-icon"><i class="bi bi-file-check" aria-hidden="true"></i></div>
                <div>
                  <strong>${escapeHtml(t("sourceDetailsOverview"))}</strong>
                  <span>${escapeHtml(t("sourceDetailsOverviewHint"))}</span>
                </div>
              </div>
              <div class="knowledge-source-core-details">
                ${detailItem(t("contentVersion"), `v${record.content_version}`, "bi-clock-history")}
                ${detailItem(t("uploader"), record.user_id, "bi-person")}
                ${detailItem(t("created"), formatDate(record.created_at), "bi-calendar-plus")}
                ${detailItem(t("updated"), formatDate(record.updated_at), "bi-calendar-check")}
                ${record.source_record_id ? detailItem(t("sourceRecord"), record.source_record_id, "bi-file-earmark-lock") : ""}
              </div>`
              + `<div class="knowledge-metadata-section-heading"><i class="bi bi-braces-asterisk" aria-hidden="true"></i><h3>${escapeHtml(t("technicalMetadata"))}</h3></div>`
              + renderKnowledgeMetadata(record.metadata)
          },
          {
            label: t("relationships"),
            icon: "bi-link-45deg",
            content: `<div class="detail-grid">
              ${detailItem(t("legalEntity"), record.legal_entity_code, "bi-buildings")}
              ${detailItem(t("linkedProject"), record.project_id ? t("linked") : "—", "bi-building")}
              ${detailItem(t("linkedOpportunity"), record.opportunity_id ? t("linked") : "—", "bi-bullseye")}
            </div>`
          }
        ]);
      }

      function renderUnitDetail(record) {
        const title = record.unit_code || t("unitInventory");
        const projectLabel = record.project_code || record.project_name || record.project_id || "";
        const subtitle = [projectLabel, record.block_code, record.unit_type]
          .filter(Boolean)
          .join(" · ");
        const summaryFields = [
          [t("inventory"), humanize(record.inventory_status), "bi-box-seam"],
          [t("listPrice"), record.list_price == null ? "—" : formatMoney(record.list_price, record.currency || "VND"), "bi-currency-exchange"],
          [t("netArea"), record.net_area_m2 == null ? "—" : formatArea(record.net_area_m2), "bi-rulers"],
          [t("grossArea"), record.gross_area_m2 == null ? "—" : formatArea(record.gross_area_m2), "bi-aspect-ratio"],
          [t("floor"), record.floor_number, "bi-layers"],
          [t("bedrooms"), record.bedroom_count, "bi-door-open"],
          [t("bathrooms"), record.bathroom_count, "bi-droplet"],
          [t("availability"), formatDate(record.status_as_of), "bi-calendar-check"],
        ];
        return detailHero(
          record,
          "bi-box-seam",
          title,
          subtitle,
          [record.inventory_status, record.is_public ? "public" : "internal"].filter(Boolean)
        ) + `
          <div class="unit-detail-summary">
            ${summaryFields.map(([label, value, icon]) => `
              <div class="unit-detail-stat">
                <span><i class="bi ${icon}" aria-hidden="true"></i></span>
                <div><small>${escapeHtml(label)}</small><strong>${escapeHtml(value ?? "—")}</strong></div>
              </div>`).join("")}
          </div>
          ${renderUnitImageGallery(record)}` + detailTabs([
          {
            label: t("overview"),
            icon: "bi-grid",
            content: `<div class="detail-grid">
              ${detailItem(t("unit"), record.unit_code, "bi-hash")}
              ${detailItem(t("project"), projectLabel || "—", "bi-building")}
              ${detailItem(t("block"), record.block_code, "bi-grid-3x3")}
              ${detailItem(t("type"), humanize(record.unit_type), "bi-tag")}
              ${detailItem(t("orientation"), humanize(record.orientation), "bi-compass")}
              ${detailItem(t("view"), humanize(record.view_description), "bi-binoculars")}
              ${detailItem(t("askingPrice"), record.asking_price == null ? "—" : formatMoney(record.asking_price, record.currency || "VND"), "bi-cash-stack")}
              ${detailItem(t("publicEligibility"), humanize(String(record.is_public)), "bi-eye")}
            </div>`
          },
          {
            label: t("pricing"),
            icon: "bi-currency-dollar",
            content: `<div class="detail-grid">
              ${detailItem(t("listPrice"), record.list_price == null ? "—" : formatMoney(record.list_price, record.currency || "VND"), "bi-currency-exchange")}
              ${detailItem(t("askingPrice"), record.asking_price == null ? "—" : formatMoney(record.asking_price, record.currency || "VND"), "bi-cash-stack")}
              ${detailItem(t("currency"), record.currency || "VND", "bi-globe")}
              ${detailItem(t("statusAsOf"), formatDate(record.status_as_of), "bi-calendar-check")}
            </div>`
          },
          {
            label: t("technicalDetails"),
            icon: "bi-rulers",
            content: `<div class="detail-grid">
              ${detailItem(t("netArea"), record.net_area_m2 == null ? "—" : formatArea(record.net_area_m2), "bi-rulers")}
              ${detailItem(t("grossArea"), record.gross_area_m2 == null ? "—" : formatArea(record.gross_area_m2), "bi-aspect-ratio")}
              ${detailItem(t("bedrooms"), record.bedroom_count, "bi-door-open")}
              ${detailItem(t("bathrooms"), record.bathroom_count, "bi-droplet")}
              ${detailItem(t("floor"), record.floor_number, "bi-layers")}
              ${detailItem(t("orientation"), humanize(record.orientation), "bi-compass")}
            </div>`
          },
          {
            label: t("metadata"),
            icon: "bi-layout-text-window-reverse",
            content: renderStructuredData(attributesWithoutImage(record.attributes))
          }
        ]);
      }

      function renderGenericDetail(record) {
        const title = record.name || record.metric_name || record.metric_code || humanize(record.action) || t("recordDetail");
        return detailHero(record, "bi-file-earmark-text", title, "", [record.status].filter(Boolean)) +
          renderStructuredData(record);
      }

      function processingDuration(record) {
        if (!record.started_at) return "—";
        const start = new Date(record.started_at);
        const end = record.completed_at ? new Date(record.completed_at) : new Date();
        if (Number.isNaN(start.valueOf()) || Number.isNaN(end.valueOf())) return "—";
        const seconds = Math.max(0, Math.round((end.valueOf() - start.valueOf()) / 1000));
        if (seconds < 60) return t("durationSeconds", {count: seconds});
        const minutes = Math.floor(seconds / 60);
        const remaining = seconds % 60;
        return remaining
          ? t("durationMinutesSeconds", {minutes, seconds: remaining})
          : t("durationMinutes", {minutes});
      }

      function renderWorkRunDetail(record) {
        const operation = processingOperationName(record);
        const sourceName = record.source_name || record.source_file_name || operation;
        const target = record.source_file_name
          ? record.source_file_name
          : record.resource_id;
        return detailHero(
          record,
          record.status === "failed" ? "bi-exclamation-triangle" : "bi-cpu",
          operation,
          sourceName,
          [record.status]
        ) + detailTabs([
          {
            label: t("jobOverview"),
            icon: "bi-activity",
            content: `<div class="detail-grid">
              ${detailItem(t("source"), sourceName, "bi-file-earmark-text")}
              ${detailItem(t("sourceFile"), record.source_file_name, "bi-file-earmark-arrow-down")}
              ${detailItem(t("targetResource"), target, "bi-bullseye")}
              ${detailItem(t("status"), humanize(record.status), "bi-circle-half")}
              ${detailItem(t("progress"), `${compactNumber(record.progress || 0)}%`, "bi-speedometer2")}
              ${detailItem(t("duration"), processingDuration(record), "bi-stopwatch")}
            </div>
            ${record.status === "failed" && (record.error_detail || record.error_code) ? `
              <div class="alert alert-danger mt-3 mb-0">
                <i class="bi bi-exclamation-circle me-2" aria-hidden="true"></i>
                <strong>${escapeHtml(record.error_code || t("processingFailed"))}</strong>
                ${record.error_detail ? `<div class="small mt-1">${escapeHtml(record.error_detail)}</div>` : ""}
              </div>` : ""}`
          },
          {
            label: t("executionDetails"),
            icon: "bi-terminal",
            content: `<div class="detail-grid">
              ${detailItem(t("jobType"), record.work_type, "bi-diagram-3")}
              ${detailItem(t("resourceType"), record.resource_type, "bi-box")}
              ${detailItem(t("resourceId"), record.resource_id, "bi-hash")}
              ${detailItem(t("externalRunId"), record.external_run_id, "bi-cloud")}
              ${detailItem(t("requestedBy"), record.requested_by, "bi-person")}
              ${detailItem(t("started"), formatDate(record.started_at), "bi-play-circle")}
              ${detailItem(t("completed"), formatDate(record.completed_at), "bi-check2-circle")}
              ${detailItem(t("updated"), formatDate(record.updated_at), "bi-arrow-clockwise")}
            </div>`
          }
        ]);
      }

      async function openRecord(record) {
        const config = moduleConfig[state.view];
        $("record-modal").classList.toggle("unit-inventory-modal", state.view === "units");
        state.recordEditorMode = "view";
        const renderers = {
          "legal-entities": renderLegalEntityDetail,
          "projects": renderProjectDetail,
          "units": renderUnitDetail,
          "opportunities": renderOpportunityDetail,
          "knowledge-sources": renderKnowledgeSourceDetail,
          "work-runs": renderWorkRunDetail
        };
        let recordTitle = record.name || record.legal_name || record.unit_code || record.metric_code || humanize(record.action) || t("recordDetail");
        if (state.view === "work-runs") {
          recordTitle = processingOperationName(record);
        }
        try {
          record = await api(
            `${apiBase}/resources/${config.resource}/${encodeURIComponent(record.id)}`
          );
          if (state.view === "work-runs") {
            recordTitle = processingOperationName(record);
          } else {
          recordTitle = record.name || record.legal_name || record.unit_code
            || record.metric_code || humanize(record.action)
            || t("recordDetail");
          }
        } catch (error) {
          showError(error.message);
        }
        state.recordDetail = record;
        $("record-modal-title").textContent = recordTitle;
        $("record-modal-subtitle").textContent = state.view === "work-runs"
          ? `${record.source_name || record.source_file_name || t("processingJob")} · ${humanize(record.status)} · ${compactNumber(record.progress || 0)}%`
          : `${moduleTitle(config)} · ${record.project_code || record.legal_entity_code || record.opportunity_code || record.code_name || record.block_code || ""}`;
        if (state.view === "legal-entities") {
          try {
            record.relationships = await api(
              `${apiBase}/legal-entities/${record.id}/relationships`
            );
          } catch (error) {
            showError(error.message);
            record.relationships = null;
          }
        }
        $("record-modal-body").innerHTML = (renderers[state.view] || renderGenericDetail)(record);
        bindLegalRelationshipActions();
        bindKnowledgeMetadataCopyActions();
        bindUnitGallery();
        const actions = $("record-modal-actions");
        window.jQuery(actions).empty();
        const appendAction = (className, icon, label, handler, options = {}, container = actions) => {
          const button = window.jQuery("<button>", {
            type: "button",
            class: `btn ${className}`,
          });
          if (options.disabled) button.prop("disabled", true);
          if (options.title) button.attr("title", options.title);
          button.html(
            `<i class="bi ${icon} me-1" aria-hidden="true"></i>${escapeHtml(label)}`
          );
          button.on("click", handler);
          window.jQuery(container).append(button);
        };
        let knowledgeFooter = null;
        if (state.view === "knowledge-sources" && canApproveKnowledge()) {
          knowledgeFooter = window.jQuery("<div>", {
            class: "knowledge-source-footer-actions",
          }).appendTo(actions);
          const governanceActions = window.jQuery("<div>", {
            class: "knowledge-source-governance-actions",
          }).appendTo(knowledgeFooter);
          const approval = record.approval_status;
          const governanceButtons = [
            ["withdraw","withdraw","btn-outline-secondary","bi-arrow-counterclockwise",["draft","pending_review","approved"].includes(approval)],
            ["reject","reject","btn-outline-danger","bi-x-circle",approval === "pending_review"],
            ["approve","approve","btn-success","bi-check2-circle",approval === "pending_review"],
            ["submit_review","submitReview","btn-outline-primary","bi-send",["draft","rejected"].includes(approval)],
            ["expire","expire","btn-outline-warning","bi-calendar-x",approval === "approved"],
          ].filter(([, , , , enabled]) => enabled);
          governanceButtons.forEach(([action, labelKey, style, icon]) => {
            appendAction(
              style,
              icon,
              t(labelKey),
              () => governanceAction(record, action),
              {},
              governanceActions
            );
          });
          if (record.status === "failed") {
            appendAction(
              "btn-outline-primary",
              "bi-arrow-clockwise",
              t("retryIngestion"),
              () => retryIngestion(record),
              {},
              governanceActions
            );
          }
          if (record.approval_status === "approved") {
            const audienceControl = window.jQuery("<div>", {
              class: "knowledge-source-audience-control",
            });
            audienceControl.append(window.jQuery("<label>", {
              text: t("knowledgeVisibility"),
              class: "knowledge-source-audience-label",
            }));
            const visibility = window.jQuery("<select>", {
              class: "form-select form-select-sm",
              "aria-label": t("knowledgeVisibility"),
            });
            visibility.html(["internal","partner","public"].map(value =>
              `<option value="${value}" ${record.visibility_scope === value ? "selected" : ""}>${escapeHtml(humanize(value))}</option>`
            ).join(""));
            audienceControl.append(visibility);
            knowledgeFooter.append(audienceControl);
            appendAction(
              "btn-primary",
              "bi-eye",
              t("setVisibility"),
              async () => {
              try {
                await api(`${apiBase}/knowledge-sources/${record.id}/governance`, {
                  method: "POST",
                  body: JSON.stringify({
                    action: "set_visibility",
                    visibility_scope: visibility.val(),
                    expected_updated_at: record.updated_at
                  })
                });
                toast(t("visibilityUpdated"));
                bootstrap.Modal.getOrCreateInstance($("record-modal")).hide();
                loadList();
                state.overview = null;
              } catch (error) { toast(error.message, "danger"); }
              },
              {},
              audienceControl
            );
          }
        }
        if (managementConfig[state.view] && canManageCurrentView()) {
          const approval = state.view === "knowledge-sources"
            ? record.approval_status
            : null;
          const governedSource = state.view === "knowledge-sources"
            && ["pending_review", "approved", "withdrawn", "expired"].includes(approval);
          if (!governedSource) {
            const recordActions = knowledgeFooter
              ? window.jQuery("<div>", {
                  class: "knowledge-source-record-actions",
                }).appendTo(knowledgeFooter)
              : actions;
            appendAction(
              "btn-outline-danger",
              "bi-trash3",
              t("deleteRecord"),
              openRecordDeleteModal,
              {},
              recordActions
            );
            appendAction(
              "btn-primary",
              "bi-pencil-square",
              t("editRecordAction"),
              () => openRecordEditor(record),
              {},
              recordActions
            );
          }
        }
        appendAction(
          "btn-light border",
          "bi-x-lg",
          t("close"),
          () => bootstrap.Modal.getOrCreateInstance($("record-modal")).hide(),
          {},
          actions
        );
        bootstrap.Modal.getOrCreateInstance($("record-modal")).show();
      }

      function bindLegalRelationshipActions() {
        LeoAdminDom.all("[data-related-project]", $("record-modal-body")).forEach(button => {
          button.addEventListener("click", () => openRelatedRecord("projects", button.dataset.relatedProject));
        });
        LeoAdminDom.all("[data-related-opportunity]", $("record-modal-body")).forEach(button => {
          button.addEventListener("click", () => openOpportunityAnalysis(button.dataset.relatedOpportunity));
        });
        LeoAdminDom.all("[data-related-entity]", $("record-modal-body")).forEach(button => {
          button.addEventListener("click", async () => {
            const response = await api(
              `${apiBase}/resources/legal-entities/${button.dataset.relatedEntity}`
            );
            await openRecord(response);
          });
        });
      }

      async function openRelatedRecord(view, id) {
        const currentView = state.view;
        state.view = view;
        try {
          const record = await api(`${apiBase}/resources/${moduleConfig[view].resource}/${id}`);
          await openRecord(record);
        } finally {
          state.view = currentView;
        }
      }
      async function governanceAction(record, action) {
        const confirmationKey = {
          approve: "approveConfirm",
          reject: "rejectConfirm",
          withdraw: "withdrawConfirm",
          expire: "expireConfirm",
        }[action];
        if (confirmationKey && !window.confirm(t(confirmationKey))) return;
        const reason = ["reject","withdraw","expire"].includes(action)
          ? window.prompt(`${t("reasonOptional")}:\n${t("decisionReason")}`)?.trim() || undefined
          : undefined;
        try {
          await api(`${apiBase}/knowledge-sources/${record.id}/governance`, {
            method:"POST",
            body:JSON.stringify({action, reason, expected_updated_at:record.updated_at})
          });
          toast(t("transitionCompleted", {
            action: humanize(action).toLocaleLowerCase(locale())
          }));
          bootstrap.Modal.getOrCreateInstance($("record-modal")).hide();
          loadList();
          state.overview = null;
        } catch (error) { toast(error.message,"danger"); }
      }
      async function retryIngestion(record) {
        try {
          await api(`${apiBase}/knowledge-sources/${record.id}/retry`, {method:"POST"});
          toast(t("ingestionQueued"));
          bootstrap.Modal.getOrCreateInstance($("record-modal")).hide();
          loadList();
        } catch (error) { toast(error.message,"danger"); }
      }

      function bindViewActions() {
        LeoAdminDom.all("[data-go-view]").forEach(element => {
          element.onclick = () => showView(element.dataset.goView);
        });
        LeoAdminDom.all("[data-go-filter]").forEach(element => {
          element.onclick = () => {
            const [name,value] = element.dataset.goFilter.split(":");
            showView("knowledge-sources");
            state.quickFilters = {[name]: value};
            loadList();
          };
        });
      }

      function setSidebarOpen(open) {
        $("sidebar").classList.toggle("show", open);
        $("sidebar-backdrop").classList.toggle("d-none", !open);
        $("sidebar-toggle").setAttribute("aria-expanded", open ? "true" : "false");
        document.body.classList.toggle("sidebar-open", open);
        if (open) $("sidebar-close").focus();
      }
      function setSidebarCompact(compact, persist = true) {
        state.sidebarCompact = Boolean(compact);
        document.body.classList.toggle(
          "sidebar-compact",
          state.sidebarCompact
        );
        const button = $("sidebar-collapse");
        button.setAttribute(
          "aria-expanded",
          state.sidebarCompact ? "false" : "true"
        );
        button.setAttribute(
          "aria-label",
          t(state.sidebarCompact ? "expandSidebar" : "collapseSidebar")
        );
        button.setAttribute(
          "data-bs-title",
          t(state.sidebarCompact ? "expandSidebar" : "collapseSidebar")
        );
        button.dataset.tooltipI18n =
          state.sidebarCompact ? "expandSidebar" : "collapseSidebar";
        LeoAdminDom.one("i", button).className =
          `bi ${state.sidebarCompact
            ? "bi-chevron-double-right"
            : "bi-chevron-double-left"}`;
        if (persist) {
          try {
            window.localStorage.setItem(
              SIDEBAR_COMPACT_KEY,
              String(state.sidebarCompact)
            );
          } catch (error) {
            console.warn("Unable to save sidebar preference.", error);
          }
        }
        refreshSidebarTooltipElements(t, state.sidebarCompact);
      }

      function syncNavigationGroups() {
        LeoAdminDom.all("[data-nav-toggle]").forEach(button => {
          const children = LeoAdminDom.byId(button.getAttribute("aria-controls"));
          button.classList.toggle(
            "active",
            Boolean(LeoAdminDom.one(".active", children))
          );
        });
      }

      function renderConnectionState(online) {
        const stateElement = $("connection-state");
        stateElement.replaceChildren();
        const icon = document.createElement("i");
        icon.className = `bi bi-circle-fill me-1 ${online ? "text-success" : "text-danger"}`;
        icon.setAttribute("aria-hidden", "true");
        const label = document.createElement("span");
        label.className = "connection-label";
        label.textContent = t(online ? "online" : "offline");
        stateElement.append(icon, label);
      }

      const on = (selector, eventName, handler) => jQuery(selector).on(eventName, handler);
      const resizeEnterpriseChatInput = () => {
        const input = $("enterprise-chat-input");
        if (!input) return;
        input.style.height = "auto";
        input.style.height = `${Math.min(
          Math.max(input.scrollHeight, 44),
          144
        )}px`;
        input.style.overflowY = input.scrollHeight > 144 ? "auto" : "hidden";
      };

      jQuery(document)
        .on("click", "[data-view]", function () {
          showView(this.dataset.view);
        })
        .on("click", "[data-view-link]", function (event) {
          event.preventDefault();
          showView(this.dataset.viewLink);
        });
      on("#dashboard-language", "change", event => setLanguage(event.target.value));
      on("#list-filter-form", "submit", event => {
        event.preventDefault();
        state.page = 1;
        state.filters = {};
        state.quickFilters = {};
        moduleConfig[state.view].filters.forEach(([key]) => {
          const value = $(`filter-${key}`).value;
          if (value) state.filters[key] = value;
        });
        loadList();
      });
      on("#refresh-list", "click", loadList);
      on("#list-previous", "click", () => {
        state.page = Math.max(1, state.page - 1);
        loadList();
      });
      on("#list-next", "click", () => {
        state.page += 1;
        loadList();
      });
      on("#customer-profiles-filter-form", "submit", event => {
        event.preventDefault();
        state.customerProfiles.page = 1;
        state.customerProfiles.search = $("customer-profiles-search").value.trim();
        state.customerProfiles.profileKind = $("customer-profiles-kind").value;
        state.customerProfiles.profileStatus = $("customer-profiles-status").value;
        loadCustomerProfiles();
      });
      on("#customer-profiles-refresh", "click", loadCustomerProfiles);
      on("#customer-profiles-previous", "click", () => {
        state.customerProfiles.page = Math.max(1, state.customerProfiles.page - 1);
        loadCustomerProfiles();
      });
      on("#customer-profiles-next", "click", () => {
        state.customerProfiles.page += 1;
        loadCustomerProfiles();
      });
      on("#customer-profile-edit", "click", () =>
        beginCustomerProfileEdit(state.customerProfiles.detail?.profile || null)
      );
      on("#customer-profile-cancel-edit", "click", () => {
        if (state.customerProfiles.detail) {
          renderCustomerProfileDetail(state.customerProfiles.detail);
        } else {
          bootstrap.Modal.getOrCreateInstance(
            $("customer-profile-modal")
          ).hide();
        }
      });
      on("#customer-profiles-new", "click", () => beginCustomerProfileEdit());
      on("#customer-profiles-import", "click", () => openDataImport("customer-profiles"));
      on("#new-record", "click", () => openRecordEditor());
      on("#import-records", "click", () =>
        state.view === "knowledge-sources"
          ? openKnowledgeSourceUpload()
          : openDataImport(state.view)
      );
      on("#knowledge-source-upload-form", "submit", submitKnowledgeSourceUpload);
      on("#knowledge-source-upload-file", "change", event => {
        const file = event.target.files[0];
        updateKnowledgeUploadFileDisplay(file || null);
      });
      on("#knowledge-upload-clear-file", "click", () => {
        updateKnowledgeUploadFileDisplay(null);
        $("knowledge-source-upload-file").focus();
      });
      ["dragenter", "dragover"].forEach(type =>
        on("#knowledge-upload-dropzone", type, event => {
          event.preventDefault();
          $("knowledge-upload-dropzone").classList.add("is-dragging");
        })
      );
      ["dragleave", "drop"].forEach(type =>
        on("#knowledge-upload-dropzone", type, event => {
          event.preventDefault();
          $("knowledge-upload-dropzone").classList.remove("is-dragging");
        })
      );
      on("#knowledge-upload-dropzone", "drop", event => {
        const file = (
          event.dataTransfer || event.originalEvent?.dataTransfer
        )?.files?.[0];
        if (!file) return;
        const transfer = new DataTransfer();
        transfer.items.add(file);
        $("knowledge-source-upload-file").files = transfer.files;
        updateKnowledgeUploadFileDisplay(file);
      });
      on("#record-delete-form", "submit", deleteManagedRecord);
      on("#data-import-form", "submit", submitDataImport);
      on("#data-import-template", "click", downloadImportTemplate);
      on("#customer-profile-delete", "click", openCustomerProfileDeleteModal);
      on("#customer-profile-delete-confirmation",
        "input",
        event => {
          const matches = event.target.value.trim() === "delete";
          $("customer-profile-delete-submit").disabled = !matches;
          event.target.classList.remove("is-invalid");
          $("customer-profile-delete-error").textContent = "";
        }
      );
      on("#customer-profile-delete-form", "submit", deleteCustomerProfile);
      jQuery("#customer-profile-delete-modal").on("shown.bs.modal", () => {
        $("customer-profile-delete-confirmation").focus();
      });
      on("#enterprise-chat-form", "submit", event => {
        event.preventDefault();
        sendEnterpriseQuestion();
      });
      on("#enterprise-chat-input", "input", resizeEnterpriseChatInput);
      on("#enterprise-chat-input", "keydown", event => {
        if (event.key === "Enter" && !event.shiftKey) {
          event.preventDefault();
          $("enterprise-chat-form").requestSubmit();
        }
      });
      on("#enterprise-chat-new", "click", startNewEnterpriseChat);
      on("#enterprise-source-toggle", "click", () => setEnterpriseSourcePicker());
      on("#enterprise-source-picker-close", "click", () => {
        setEnterpriseSourcePicker(false);
        $("enterprise-source-toggle").focus();
      });
      on("#enterprise-source-cancel", "click", () => {
        setEnterpriseSourcePicker(false);
        $("enterprise-source-toggle").focus();
      });
      on("#enterprise-source-apply", "click", () => {
        state.enterpriseKnowledge.selectedIds = new Set(
          state.enterpriseKnowledge.draftIds
        );
        setEnterpriseSourcePicker(false);
        renderEnterpriseSourceSelection();
        $("enterprise-chat-input").focus();
      });
      on("#enterprise-source-search", "input", renderEnterpriseSourcePicker);
      on("#enterprise-source-select-all", "change", event => {
        const query = $("enterprise-source-search").value.trim().toLocaleLowerCase();
        const visible = state.enterpriseKnowledge.items.filter(source => [
          source.name,
          source.code_name,
          source.source_type,
          enterpriseSourceSubtitle(source),
        ].some(value => String(value || "").toLocaleLowerCase().includes(query)));
        visible.forEach(source => {
          if (event.target.checked) state.enterpriseKnowledge.draftIds.add(String(source.id));
          else state.enterpriseKnowledge.draftIds.delete(String(source.id));
        });
        renderEnterpriseSourcePicker();
      });
      on("#enterprise-source-list", "change", event => {
        const checkbox = event.target.closest('input[type="checkbox"]');
        if (!checkbox) return;
        if (checkbox.checked) state.enterpriseKnowledge.draftIds.add(checkbox.value);
        else state.enterpriseKnowledge.draftIds.delete(checkbox.value);
        renderEnterpriseSourcePicker();
      });
      on("#enterprise-source-manage", "click", () => {
        setEnterpriseSourcePicker(false);
        showView("knowledge-sources");
      });
      on(document, "click", event => {
        if (
          !$("enterprise-source-picker").classList.contains("d-none")
          && !$("enterprise-source-toolbar").contains(event.target)
        ) {
          setEnterpriseSourcePicker(false);
        }
      });
      on(document, "keydown", event => {
        if (
          event.key === "Escape"
          && !$("enterprise-source-picker").classList.contains("d-none")
        ) {
          setEnterpriseSourcePicker(false);
          $("enterprise-source-toggle").focus();
        }
      });
      on("#project-profiles-search-form", "submit", event => {
        event.preventDefault();
        state.projectProfiles.page = 1;
        state.projectProfiles.search = $("project-profiles-search").value.trim();
        loadProjectProfiles();
      });
      jQuery(document).on("click", "[data-profile-kind]", function () {
        state.projectProfiles.profileKind = this.dataset.profileKind;
        state.projectProfiles.page = 1;
        LeoAdminDom.all("[data-profile-kind]").forEach(option =>
          option.classList.toggle(
            "active",
            option.dataset.profileKind === state.projectProfiles.profileKind
          )
        );
        loadProjectProfiles();
      });
      on("#project-profiles-previous", "click", () => {
        state.projectProfiles.page = Math.max(1, state.projectProfiles.page - 1);
        loadProjectProfiles();
      });
      on("#project-profiles-next", "click", () => {
        state.projectProfiles.page += 1;
        loadProjectProfiles();
      });
      on("#new-dashboard-user", "click", () => openDashboardUserModal());
      on("#dashboard-user-form", "submit", saveDashboardUser);
      on("#dashboard-user-role", "change", () => {
        renderDashboardPermissions(
          rolePermissionPreset($("dashboard-user-role").value)
        );
      });
      on("#dashboard-user-reset-permissions", "click", () =>
        renderDashboardPermissions(rolePermissionPreset($("dashboard-user-role").value))
      );
      jQuery(document).on("click", "[data-enterprise-prompt-key]", function () {
        $("enterprise-chat-input").value = t(this.dataset.enterprisePromptKey);
        sendEnterpriseQuestion(this.dataset.enterpriseAgent || "auto");
      });
      jQuery(document).on("click", "[data-user-role-option]", function () {
        setRole(this.dataset.userRoleOption);
      });
      on("#sidebar-toggle", "click", () => setSidebarOpen(true));
      on("#sidebar-close", "click", () => setSidebarOpen(false));
      on("#sidebar-collapse", "click", () =>
        setSidebarCompact(!state.sidebarCompact)
      );
      on("#sidebar-backdrop", "click", () => setSidebarOpen(false));
      jQuery("#identity-modal").on("shown.bs.modal", function () {
        jQuery(this).find(".btn-close").trigger("focus");
      });
      jQuery(document).on("click", "[data-nav-toggle]", function () {
        const collapsed = this.getAttribute("aria-expanded") === "true";
        const children = LeoAdminDom.byId(this.getAttribute("aria-controls"));
        this.setAttribute("aria-expanded", collapsed ? "false" : "true");
        children.classList.toggle("is-collapsed", collapsed);
      });
      on(document, "keydown", event => {
        if (event.key === "Escape" && $("sidebar").classList.contains("show")) {
          setSidebarOpen(false);
          $("sidebar-toggle").focus();
        }
      });
      on(".module-tabs", "keydown", event => {
        if (!["ArrowLeft","ArrowRight","Home","End"].includes(event.key)) return;
        const tabs = [...LeoAdminDom.all(".module-tabs [role='tab']")];
        const current = tabs.indexOf(document.activeElement);
        if (current < 0) return;
        event.preventDefault();
        let target = current;
        if (event.key === "ArrowLeft") target = (current - 1 + tabs.length) % tabs.length;
        if (event.key === "ArrowRight") target = (current + 1) % tabs.length;
        if (event.key === "Home") target = 0;
        if (event.key === "End") target = tabs.length - 1;
        tabs[target].focus();
        showView(tabs[target].dataset.view);
      });
      on(window, "online", () => renderConnectionState(true));
      on(window, "offline", () => renderConnectionState(false));
      window.LEO_UI_LANGUAGE = state.language;
      applyStaticTranslations();
      applyRoleAccess();
      setSidebarCompact(state.sidebarCompact, false);
      const sidebar = $("sidebar");
      if (sidebar && typeof MutationObserver === "function") {
        new MutationObserver(
          () => refreshSidebarTooltipElements(t, state.sidebarCompact)
        ).observe(sidebar, {
          childList: true,
          subtree: true
        });
      }
      on(window, "popstate", () => {
        const view = new URLSearchParams(location.search).get("view") || "overview";
        showView(view, {updateHistory: false});
      });
      resizeEnterpriseChatInput();
      showView(initialView, {updateHistory: false, replaceHistory: true});
        }
      }

      window.LeoDashboardApplication = DashboardApplication;
      window.jQuery(() => new DashboardApplication().start());
    })();
