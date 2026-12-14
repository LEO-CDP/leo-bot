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
      const $ = window.LeoAdminDom.byId.bind(window.LeoAdminDom);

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
        let text = texts[state.language]?.[key]
          || texts.en[key]
          || valueTexts[state.language]?.[key]
          || valueTexts.en[key]
          || key;
        Object.entries(params).forEach(([name, value]) => {
          text = text.replace(`{${name}}`, String(value));
        });
        return text;
      }

      const sessionId = document.body.dataset.sessionId;
      window.LeoPublicShare = new window.LeoPublicShareController({
        translate: t,
        notify: (message, tone) => toast(message, tone),
      });
      const logoutCsrf = $("admin-logout-csrf");
      const csrfMatch = document.cookie.match(
        /(?:^|;\s*)leobot_admin_csrf=([^;]+)/
      );
      if (logoutCsrf) {
        logoutCsrf.value = csrfMatch ? decodeURIComponent(csrfMatch[1]) : "";
      }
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
        userSubject: document.body.dataset.userSubject || "",
        view: initialView,
        page: 1,
        pageSize: 20,
        result: null,
        overview: null,
        knowledgeOverviewPromise: null,
        executiveActions: [],
        executiveBriefData: null,
        managementActionFilter: "all",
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
          documentScoped: false,
          loaded: false,
          loading: false,
          error: "",
        },
        enterpriseQuestions: {
          domains: [],
          pinnedIds: new Set(),
          expandedDomains: new Set(),
          loaded: false,
          loading: false,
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
        role: storedRole || (
          userRoles.length ? document.body.dataset.activeRole : "CEO / Executive"
        )
      };
      function localDateTimeValue(value) {
        if (!value) return "";
        const date = new Date(value);
        if (Number.isNaN(date.getTime())) return "";
        const pad = number => String(number).padStart(2, "0");
        return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
      }

      async function ensureDashboardUsers() {
        if (state.users.length) return state.users;
        try {
          state.users = await api("/api/v1/dashboard-user-options");
        } catch (error) {
          console.warn("Unable to load dashboard users.", error);
          state.users = [];
        }
        return state.users;
      }

      function dashboardUserMatchesOwner(user, ownerSubject) {
        if (!user || ownerSubject == null) return false;
        const value = String(ownerSubject).trim();
        return [
          user.subject,
          String(user.id),
          `local:${user.id}`,
          user.username,
          user.display_name,
          user.email,
        ].filter(Boolean).some(candidate => String(candidate).toLowerCase() === value.toLowerCase());
      }

      function dashboardUserLabel(user) {
        if (!user) return "";
        return `${user.display_name}${user.role ? ` · ${user.role}` : ""}`;
      }

      function ownerSubjectLabel(ownerSubject) {
        if (!ownerSubject) return "";
        const user = state.users.find(item => dashboardUserMatchesOwner(item, ownerSubject));
        return user ? dashboardUserLabel(user) : String(ownerSubject);
      }

      function populateOwnerSubjectSelect(select, currentValue = "", required = false) {
        if (!select) return;
        select.replaceChildren();
        if (!required) {
          select.append(new Option(t("notSet"), ""));
        }
        const activeUsers = state.users
          .filter(user => user.is_active !== false)
          .sort((a, b) => dashboardUserLabel(a).localeCompare(dashboardUserLabel(b)));
        activeUsers.forEach(user => {
          select.append(new Option(dashboardUserLabel(user), user.subject));
        });
        if (currentValue) {
          const matched = state.users.find(user =>
            dashboardUserMatchesOwner(user, currentValue)
          );
          const value = matched?.subject || String(currentValue);
          if (!activeUsers.some(user => user.subject === value)) {
            select.append(new Option(
              `${ownerSubjectLabel(currentValue)} (${t("existingValue")})`,
              value
            ));
          }
          select.value = value;
        } else if (!required) {
          select.value = "";
        }
      }

      async function openManagementActionModal(mode, kindOrAction = null) {
        await ensureDashboardUsers();
        const modalElement = $("management-action-modal");
        const editFields = $("management-action-edit-fields");
        const resolutionFields = $("management-action-resolution-fields");
        const submit = $("management-action-submit");
        const actionId = $("management-action-id");
        const titleInput = $("management-action-title");
        const descriptionInput = $("management-action-description");
        const ownerInput = $("management-action-owner");
        const ownerUnitInput = $("management-action-owner-unit");
        const priorityInput = $("management-action-priority");
        const dueInput = $("management-action-due");
        const resolutionInput = $("management-action-resolution");
        const sourceKindInput = $("management-action-source-kind");
        const action = typeof kindOrAction === "string"
          ? null
          : kindOrAction;

        const responsibleTeamChoices = [
          "CEO / Executive",
          "Business Director",
          "Sales",
          "Finance",
          "Khối Tài chính",
          "Legal & Compliance",
          "Pháp chế",
          "Pháp chế & Tuân thủ",
          "Khối Kinh doanh",
          "IT & Security",
          "Marketing",
          "Executive Office",
          "Project Management",
          "Operations",
          "Accounting",
          "HR",
        ];
        ownerUnitInput.replaceChildren();
        ownerUnitInput.append(new Option(t("notSet"), ""));
        responsibleTeamChoices.forEach(team => {
          ownerUnitInput.append(new Option(responsibleTeamLabel(team), team));
        });
        populateOwnerSubjectSelect(ownerInput, "", true);
        const legacyOwnerUnit = action?.owner_unit || (
          mode === "create" ? "Executive Office" : ""
        );
        if (legacyOwnerUnit
          && !responsibleTeamChoices.includes(legacyOwnerUnit)) {
          ownerUnitInput.append(new Option(
            `${responsibleTeamLabel(legacyOwnerUnit)} (${t("existingValue")})`,
            legacyOwnerUnit
          ));
        }

        $("management-action-mode").value = mode;
        actionId.value = action?.id || "";
        resolutionInput.value = action?.resolution || "";
        resolutionInput.required = mode === "resolved";
        editFields.classList.toggle("d-none", mode === "resolved" || mode === "cancelled");
        resolutionFields.classList.toggle("d-none", mode === "create" || mode === "edit");
        ownerInput.required = mode === "create" || mode === "edit";
        sourceKindInput.value = action?.source_kind || (typeof kindOrAction === "string" ? kindOrAction : "executive-brief");

        if (mode === "create") {
          const isRisk = kindOrAction === "risk";
          titleInput.value = isRisk
            ? (state.language === "vi"
              ? "Rà soát rủi ro chính từ bản tin điều hành"
              : "Review key executive-brief risks")
            : (state.language === "vi"
              ? "Xử lý các quyết định cần đưa ra"
              : "Resolve decisions required by the executive brief");
          descriptionInput.value = isRisk ? t("keyRisks") : t("decisionsRequired");
          populateOwnerSubjectSelect(ownerInput, state.userSubject, true);
          ownerUnitInput.value = "Executive Office";
          priorityInput.value = isRisk ? "high" : "medium";
          dueInput.value = "";
          $("management-action-modal-eyebrow").textContent = t("executiveBrief");
          $("management-action-modal-title").textContent = t("createManagementAction");
          submit.innerHTML = render("button-content", {
            icon: "bi-plus-lg",
            label: t("createManagementAction"),
          });
        } else if (mode === "edit" && action) {
          titleInput.value = action.title || "";
          descriptionInput.value = action.description || "";
          populateOwnerSubjectSelect(ownerInput, action.owner_subject || "", true);
          ownerUnitInput.value = action.owner_unit || "";
          priorityInput.value = action.priority || "medium";
          dueInput.value = localDateTimeValue(action.due_at);
          $("management-action-modal-eyebrow").textContent = t("actions");
          $("management-action-modal-title").textContent = t("editManagementAction");
          submit.innerHTML = render("button-content", {
            icon: "bi-check2",
            label: t("managementActionSaved"),
          });
        } else if (mode === "resolved" || mode === "cancelled") {
          $("management-action-modal-eyebrow").textContent = mode === "resolved"
            ? t("resolveAction")
            : t("cancelAction");
          $("management-action-modal-title").textContent = mode === "resolved"
            ? t("resolveManagementAction")
            : t("cancelManagementAction");
          $("management-action-resolution-title").textContent = action?.title || "";
          $("management-action-resolution-copy").textContent = mode === "resolved"
            ? t("resolutionSummary")
            : t("cancelManagementAction");
          submit.className = mode === "resolved"
            ? "btn btn-success"
            : "btn btn-outline-danger";
          submit.innerHTML = render("button-content", {
            icon: mode === "resolved" ? "bi-check2" : "bi-x-lg",
            label: mode === "resolved" ? t("resolveAction") : t("cancelAction"),
          });
        }

        if (mode === "create" || mode === "edit") {
          submit.className = "btn btn-primary";
        }
        bootstrap.Modal.getOrCreateInstance(modalElement).show();
        window.requestAnimationFrame(() => {
          if (mode === "resolved" || mode === "cancelled") resolutionInput.focus();
          else titleInput.focus();
        });
      }

      async function submitManagementAction(event) {
        event.preventDefault();
        const mode = $("management-action-mode").value;
        const actionId = $("management-action-id").value;
        const resolutionInput = $("management-action-resolution");
        const submit = $("management-action-submit");
        submit.disabled = true;
        try {
          if (mode === "create") {
            const dueValue = $("management-action-due").value;
            await api(`${apiBase}/executive/management-actions`, {
              method: "POST",
              body: JSON.stringify({
                title: $("management-action-title").value.trim(),
                description: $("management-action-description").value.trim() || null,
                owner_subject: $("management-action-owner").value.trim() || null,
                owner_unit: $("management-action-owner-unit").value.trim() || null,
                priority: $("management-action-priority").value,
                due_at: dueValue ? new Date(dueValue).toISOString() : null,
                source_ref: {
                  kind: $("management-action-source-kind").value,
                  source: "executive-brief",
                },
              }),
            });
            toast(t("actionCreated"));
          } else if (mode === "edit") {
            const dueValue = $("management-action-due").value;
            const action = state.executiveActions.find(item => item.id === actionId);
            await api(
              `${apiBase}/executive/management-actions/${encodeURIComponent(actionId)}`,
              {
                method: "PATCH",
                body: JSON.stringify({
                  status: action?.status || "open",
                  title: $("management-action-title").value.trim(),
                  description: $("management-action-description").value.trim() || null,
                  owner_subject: $("management-action-owner").value.trim() || null,
                  owner_unit: $("management-action-owner-unit").value.trim() || null,
                  priority: $("management-action-priority").value,
                  due_at: dueValue ? new Date(dueValue).toISOString() : null,
                }),
              }
            );
            toast(t("managementActionSaved"));
          } else {
            const resolution = resolutionInput.value.trim();
            if (mode === "resolved" && !resolution) {
              resolutionInput.focus();
              return;
            }
            await api(
              `${apiBase}/executive/management-actions/${encodeURIComponent(actionId)}`,
              {
                method: "PATCH",
                body: JSON.stringify({
                  status: mode,
                  resolution: resolution || null,
                }),
              }
            );
            toast(
              mode === "resolved"
                ? t("actionResolved")
                : t("actionCancelled")
            );
          }
          bootstrap.Modal.getOrCreateInstance($("management-action-modal")).hide();
          await loadExecutiveWorkspace();
        } catch (error) {
          toast(error.message, "danger");
        } finally {
          submit.disabled = false;
        }
      }

      async function changeManagementActionStatus(actionId, status) {
        if (status === "resolved" || status === "cancelled") {
          const action = state.executiveActions.find(item => item.id === actionId);
          openManagementActionModal(status, action);
          return;
        }
        try {
          await api(
            `${apiBase}/executive/management-actions/${encodeURIComponent(actionId)}`,
            {
              method: "PATCH",
              body: JSON.stringify({status}),
            }
          );
          toast(status === "in_progress" ? t("actionStarted") : t("managementActionSaved"));
          await loadExecutiveWorkspace();
        } catch (error) {
          toast(error.message, "danger");
        }
      }

      function setManagementActionFilter(filter) {
        state.managementActionFilter = filter;
        if (state.executiveBriefData) {
          const content = $("executive-content");
          content.innerHTML = renderExecutiveBrief(state.executiveBriefData);
          bindExecutiveBriefActions(content);
        }
      }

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
          const preset = dashboardConfig.rolePermissions[role]?.[entity] || {};
          return [entity, {
            view: preset.view === true,
            manage: preset.manage === true
          }];
        })
      );
      const effectivePermissions = () =>
        Object.keys(state.permissions).length
          ? state.permissions
          : rolePermissionPreset(state.role);
      const privilegedRole = role =>
        ["Super Admin", "CEO / Executive"].includes(role);
      const canAccessView = (view) =>
        view === "role-permissions"
          ? ["Super Admin", "CEO / Executive"].includes(state.role)
          : (effectivePermissions()[view]?.view ?? false);
      const canUseAgent = (agent) =>
        ({
          executive_overview: "overview",
          sales_project_performance: "project-performance",
          projects_inventory: "projects",
          unit_inventory: "units",
          investment_deals: "opportunities",
          legal_entities: "legal-entities",
          business_kpis: "metrics",
          profiles: "customer-profiles",
          surveys: "surveys"
        }[agent] ? canAccessView({
          executive_overview: "overview",
          sales_project_performance: "project-performance",
          projects_inventory: "projects",
          unit_inventory: "units",
          investment_deals: "opportunities",
          legal_entities: "legal-entities",
          business_kpis: "metrics",
          profiles: "customer-profiles",
          surveys: "surveys"
        }[agent]) : false);
      const canManageKnowledge = () =>
        effectivePermissions()["knowledge-sources"]?.manage === true;
      const canApproveKnowledge = () =>
        canManageKnowledge()
        && ["Super Admin", "CEO / Executive", "Business Director", "Legal & Compliance"]
          .includes(state.role);
      const canManageCustomerProfiles = () =>
        effectivePermissions()["customer-profiles"]?.manage === true;
      const canManageScopedGrants = () =>
        ["Super Admin", "CEO / Executive"].includes(state.role);
      const canManageCurrentView = () =>
        effectivePermissions()[state.view]?.manage === true;
      const dashboardTemplates = new Map();
      const dashboardTemplate = (name) => {
        if (dashboardTemplates.has(name)) return dashboardTemplates.get(name);
        if (!window.Handlebars) throw new Error("Handlebars is unavailable.");
        const compiled = window.Handlebars.templates?.[`dashboard-template-${name}`];
        if (!compiled) throw new Error(`Missing dashboard template: ${name}`);
        dashboardTemplates.set(name, compiled);
        return compiled;
      };
      const render = (name, context = {}) => dashboardTemplate(name)(context);
      const {
        escapeHtml,
        locale,
        humanize,
        metricName,
        compactNumber,
        finiteNumber,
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
        LeoAdminDom.all("[data-i18n-label]").forEach(element => {
          element.label = t(element.dataset.i18nLabel);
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
        LeoAdminDom.all("[data-sidebar-nav-group]").forEach(group => {
          const menuItems = LeoAdminDom.all(
            "[data-view-link], [data-view], [data-go-view]",
            group
          );
          const hasVisibleItem = menuItems.some(
            item => !item.classList.contains("d-none")
          );
          group.classList.toggle("d-none", !hasVisibleItem);
          const label = group.previousElementSibling;
          if (label?.hasAttribute("data-sidebar-label")) {
            label.classList.toggle("d-none", !hasVisibleItem);
          }
        });
        LeoAdminDom.all("[data-nav-toggle][aria-controls]").forEach(toggle => {
          const children = LeoAdminDom.byId(toggle.getAttribute("aria-controls"));
          if (!children) return;
          const visibleItems = LeoAdminDom.all(
            "[data-view-link], [data-view], [data-go-view]",
            children
          ).filter(item => !item.classList.contains("d-none"));
          toggle.classList.toggle("d-none", visibleItems.length === 0);
          if (visibleItems.length === 0) {
            children.classList.add("is-collapsed");
            toggle.setAttribute("aria-expanded", "false");
          }
        });
        LeoAdminDom.all("[data-current-user-role]").forEach(element => {
          element.textContent = state.role;
        });
        const knowledgeChatAccess = canAccessView("enterprise-chat");
        $("enterprise-source-toolbar").classList.toggle("d-none", !knowledgeChatAccess);
        $("enterprise-knowledge-summary-panel").classList.toggle("d-none", !knowledgeChatAccess);
        syncManagementControls();
        LeoAdminDom.all("[data-user-role-option]").forEach(option => {
          const active = option.dataset.userRoleOption === state.role;
          option.classList.toggle("is-active", active);
          option.setAttribute("aria-pressed", active ? "true" : "false");
        });
        renderIdentityAccess();
      }
      function renderIdentityAccess() {
        const identityRoleName = $("identity-role-name");
        if (!identityRoleName && !$("identity-role-select")) return;
        const preset = rolePermissionPreset(state.role);
        const viewModules = permissionEntities.filter(
          ([entity]) => preset[entity]?.view
        );
        const manageModules = permissionEntities.filter(
          ([entity]) => preset[entity]?.manage
        );
        if (identityRoleName) identityRoleName.textContent = state.role;
        replaceSelectOptions(
          $("identity-role-select"),
          userRoles.map(role => ({value: role, label: role}))
        );
        $("identity-role-select").value = state.role;
        $("identity-role-description").textContent =
          dashboardConfig.roleDescriptions[state.role] || "";
        $("identity-view-count").textContent = viewModules.length;
        $("identity-manage-count").textContent = manageModules.length;
        const renderChips = (target, modules, emptyMessage = null) => {
          target.replaceChildren();
          if (!modules.length && emptyMessage) {
            const empty = document.createElement("span");
            empty.className = "identity-capability-empty";
            empty.textContent = emptyMessage;
            target.append(empty);
            return;
          }
          modules.forEach(([, labelKey, icon]) => {
            const chip = document.createElement("span");
            chip.className = "identity-capability-chip";
            const symbol = document.createElement("i");
            symbol.className = `bi ${icon}`;
            symbol.setAttribute("aria-hidden", "true");
            chip.append(symbol, document.createTextNode(t(labelKey)));
            target.append(chip);
          });
        };
        renderChips($("identity-view-capabilities"), viewModules);
        renderChips(
          $("identity-manage-capabilities"),
          manageModules,
          t("noManageCapabilities")
        );
        $("identity-open-role-permissions").classList.toggle(
          "d-none",
          !canAccessView("role-permissions")
        );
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
        state.enterpriseQuestions.loaded = false;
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
        if (document.body.dataset.development === "true" && sessionId
            && sessionId !== "development") parsed.searchParams.set("sid", sessionId);
        return parsed.pathname + parsed.search;
      };
      const csrfToken = () => {
        const match = document.cookie.match(
          /(?:^|;\s*)leobot_admin_csrf=([^;]+)/
        );
        return match ? decodeURIComponent(match[1]) : "";
      };
      async function api(path, options = {}) {
        const response = await fetch(appendSession(path), {
          ...options,
          cache: "no-store",
          headers: {
            "Accept": "application/json",
            "X-Dashboard-Role": state.role,
            ...(["POST", "PUT", "PATCH", "DELETE"].includes(
              String(options.method || "GET").toUpperCase()
            ) ? {"X-CSRF-Token": csrfToken()} : {}),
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
        renderTemplate: render,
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
        canAccess: () => canAccessView("enterprise-chat"),
        canManage: () => canAccessView("knowledge-sources"),
      });
      const enterpriseSourceSubtitle = source => enterpriseSources.subtitle(source);
      const renderEnterpriseSourceSelection = () => enterpriseSources.renderSelection();
      const renderEnterpriseSourcePicker = () => enterpriseSources.renderPicker();
      const setEnterpriseSourcePicker = open => enterpriseSources.setPickerOpen(open);
      const loadEnterpriseKnowledgeSources = () => enterpriseSources.load();
      const sendEnterpriseQuestion = (agentType, questionId) =>
        enterpriseChat.send(agentType, questionId);
      const startNewEnterpriseChat = () => enterpriseChat.startNew();
      async function loadExecutiveQuestions() {
        if (state.enterpriseQuestions.loading) return;
        state.enterpriseQuestions.loading = true;
        try {
          const data = await api(`${apiBase}/enterprise-chat/questions`);
          state.enterpriseQuestions.domains = data.domains || [];
          state.enterpriseQuestions.pinnedIds = new Set(
            data.preferences?.pinned_ids || []
          );
          state.enterpriseQuestions.expandedDomains = new Set(
            data.preferences?.expanded_domains || []
          );
          state.enterpriseQuestions.loaded = true;
          renderExecutiveQuestions();
        } catch (error) {
          $("enterprise-question-groups").innerHTML = render("alert", {
            className: "alert-warning mb-0",
            icon: "bi-exclamation-circle",
            message: error.message,
          });
          showError(error.message);
        } finally {
          state.enterpriseQuestions.loading = false;
        }
      }
      function renderExecutiveQuestions() {
        const query = ($("enterprise-question-search")?.value || "")
          .trim()
          .toLocaleLowerCase(locale());
        const pinned = state.enterpriseQuestions.pinnedIds;
        const expanded = state.enterpriseQuestions.expandedDomains;
        const groups = state.enterpriseQuestions.domains
          .map(group => {
            const questions = group.questions
              .filter(question => {
                const text = state.language === "vi"
                  ? question.text_vi
                  : question.text;
                return !query
                  || text.toLocaleLowerCase(locale()).includes(query)
                  || group.title.toLocaleLowerCase(locale()).includes(query)
                  || group.title_vi.toLocaleLowerCase(locale()).includes(query);
              })
              .map(question => ({
                ...question,
                text: state.language === "vi"
                  ? question.text_vi
                  : question.text,
                pinned: pinned.has(question.id),
                pinIcon: pinned.has(question.id)
                  ? "bi-pin-angle-fill"
                  : "bi-pin-angle",
                pinLabel: t(pinned.has(question.id) ? "unpinQuestion" : "pinQuestion"),
                used: question.use_count > 0
                  ? t("questionUsedCount", {count: compactNumber(question.use_count)})
                  : "",
              }));
            return {
              ...group,
              title: state.language === "vi" ? group.title_vi : group.title,
              questions,
              questionCount: questions.length,
              questionCountLabel: t("executiveQuestionCount", {
                count: questions.length,
              }),
              permissionLabel: group.permission?.scope === "tenant"
                ? t("organizationScope")
                : t("scopedPermission"),
              permissionIcon: group.permission?.scope === "tenant"
                ? "bi-buildings"
                : "bi-shield-check",
              permissionClass: group.permission?.scope === "tenant"
                ? "is-tenant"
                : "is-scoped",
              permissionTitle: t(
                group.permission?.scope === "tenant"
                  ? "organizationScopeHint"
                  : "scopedPermissionHint"
              ),
              pinned: questions.some(question => question.pinned),
              open: expanded.has(group.domain)
                || group.priority === 1
                || questions.some(question => question.pinned),
            };
          })
          .filter(group => group.questions.length);
        $("enterprise-question-groups").innerHTML = render(
          "enterprise-question-groups",
          {
            groups,
            emptyLabel: t("noExecutiveQuestions"),
          }
        );
        $("enterprise-question-role-order").textContent = t(
          "questionsPrioritizedFor",
          {
            role: state.role,
            count: groups.reduce(
              (total, group) => total + group.questions.length, 0
            ),
          }
        );
        bindExecutiveQuestionActions();
      }
      function bindExecutiveQuestionActions() {
        LeoAdminDom.all("[data-executive-question]", $("enterprise-question-groups"))
          .forEach(button => button.addEventListener("click", () => {
            const input = $("enterprise-chat-input");
            input.value = button.dataset.questionText;
            input.dispatchEvent(new Event("input", {bubbles: true}));
            input.focus();
            void sendEnterpriseQuestion(
              button.dataset.enterpriseAgent,
              button.dataset.executiveQuestion
            );
          }));
        LeoAdminDom.all("[data-question-pin]", $("enterprise-question-groups"))
          .forEach(button => button.addEventListener("click", () =>
            toggleExecutiveQuestionPin(button.dataset.questionPin)
          ));
        LeoAdminDom.all("[data-agent-type]", $("enterprise-question-groups"))
          .forEach(details => details.addEventListener("toggle", () => {
            if (details.open) state.enterpriseQuestions.expandedDomains.add(
              details.dataset.agentType
            );
            else state.enterpriseQuestions.expandedDomains.delete(
              details.dataset.agentType
            );
            void persistExecutiveQuestionPreferences();
          }));
      }
      async function toggleExecutiveQuestionPin(questionId) {
        if (state.enterpriseQuestions.pinnedIds.has(questionId)) {
          state.enterpriseQuestions.pinnedIds.delete(questionId);
        } else {
          state.enterpriseQuestions.pinnedIds.add(questionId);
        }
        renderExecutiveQuestions();
        await persistExecutiveQuestionPreferences();
      }
      async function persistExecutiveQuestionPreferences() {
        try {
          await api(`${apiBase}/enterprise-chat/questions/preferences`, {
            method: "PUT",
            body: JSON.stringify({
              pinned_ids: [...state.enterpriseQuestions.pinnedIds],
              expanded_domains: [...state.enterpriseQuestions.expandedDomains],
            }),
          });
        } catch (error) {
          toast(t("questionPreferencesFailed", {message: error.message}), "warning");
        }
      }
      async function loadDashboardUsers() {
        clearError();
        const status = $("user-management-state");
        const table = $("user-management-table-wrap");
        status.textContent = t("loadingRecords");
        status.classList.remove("d-none");
        table.classList.add("d-none");
        try {
          state.users = await api("/api/v1/dashboard-users");
          $("user-management-body").innerHTML = render("user-management-rows", {
            users: state.users.map(user => {
            const initials = user.display_name
              .split(/\s+/)
              .filter(Boolean)
              .slice(-2)
              .map(part => part[0])
              .join("")
              .toUpperCase();
            return {
              id: user.id,
              initials: initials || "—",
              displayName: user.display_name,
              email: user.email,
              username: user.username,
              role: user.role,
              statusClass: user.is_active ? "text-bg-success" : "text-bg-secondary",
              statusIcon: user.is_active ? "bi-check-circle" : "bi-dash-circle",
              statusLabel: t(user.is_active ? "active" : "inactive"),
              editLabel: t("editUser"),
            };
          })
          });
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
      function userInitials(user) {
        return (user?.display_name || "")
          .split(/\s+/)
          .filter(Boolean)
          .slice(-2)
          .map(part => part[0])
          .join("")
          .toUpperCase() || "—";
      }
      function replaceSelectOptions(select, options) {
        select.replaceChildren();
        options.forEach(option => {
          const element = document.createElement("option");
          element.value = option.value;
          element.textContent = option.label;
          if (option.disabled) element.disabled = true;
          select.append(element);
        });
      }
      function roleGroupIcon(role) {
        return {
          "Super Admin": "bi-stars",
          "CEO / Executive": "bi-person-workspace",
          "Business Director": "bi-briefcase",
          Sales: "bi-graph-up-arrow",
          "PR, Branding & Marketing": "bi-megaphone",
          HR: "bi-people",
          "IT & Security": "bi-shield-lock",
          Finance: "bi-cash-stack",
          Accounting: "bi-calculator",
          "Legal & Compliance": "bi-balance-scale",
          "Office Administration": "bi-building",
          "Business Partner": "bi-diagram-2",
        }[role] || "bi-people";
      }
      function selectedRoleGroups() {
        return dashboardConfig.roleOrder.filter(role =>
          !privilegedRole(role) || canManageScopedGrants()
        );
      }
      async function loadRolePermissions() {
        clearError();
        try {
          const [users, grants] = await Promise.all([
            api("/api/v1/dashboard-users"),
            api(`${apiBase}/access-grants`),
          ]);
          state.users = users;
          state.accessGrants = grants;
          state.rolePermissionRole ||= selectedRoleGroups().includes(state.role)
            ? state.role
            : selectedRoleGroups()[0];
          renderRolePermissions();
          await loadAccessScopeOptions();
        } catch (error) {
          showError(error.message);
        }
      }
      function renderRolePermissions() {
        const roles = selectedRoleGroups();
        const activeRole = state.rolePermissionRole;
        const roleUsers = state.users.filter(user => user.role === activeRole);
        $("role-permissions-role-count").textContent = roles.length;
        $("role-permissions-user-count").textContent = state.users.length;
        $("role-permissions-grant-count").textContent = state.accessGrants
          .filter(grant => !grant.revoked_at)
          .length;
        $("role-groups-list").innerHTML = render("role-group-card", {
          groups: roles.map((role, index) => ({
            role,
            description: dashboardConfig.roleDescriptions[role] || "",
            memberCount: state.users.filter(user => user.role === role).length,
            icon: roleGroupIcon(role),
            toneClass: `role-group-tone-${index % 4}`,
            active: role === activeRole,
            activeClass: role === activeRole ? "is-active" : "",
          })),
        });
        LeoAdminDom.all("[data-role-group]", $("role-groups-list"))
          .forEach(button => button.addEventListener("click", () => {
            state.rolePermissionRole = button.dataset.roleGroup;
            renderRolePermissions();
            $("access-grant-role").value = state.rolePermissionRole;
          }));
        $("selected-role-title").textContent = activeRole || "";
        $("selected-role-description").textContent =
          dashboardConfig.roleDescriptions[activeRole] || "";
        $("selected-role-member-count").textContent = t("groupMemberCount", {
          count: roleUsers.length,
        });
        $("selected-role-members").innerHTML = render("role-member-chips", {
          members: roleUsers.map(user => ({
            initials: userInitials(user),
            displayName: user.display_name,
            username: user.username,
          })),
          emptyLabel: t("noRoleMembers"),
        });
        const preset = rolePermissionPreset(activeRole);
        $("selected-role-permissions").innerHTML = render(
          "role-permission-rows",
          {
            permissions: permissionEntities.map(([entity, labelKey, icon]) => {
              const permission = preset[entity];
              return {
                label: t(labelKey),
                icon,
                summary: permission.view
                  ? (permission.manage
                    ? t("viewAndManageInherited")
                    : t("viewInherited"))
                  : t("noInheritedAccess"),
                view: permission.view,
                manage: permission.manage,
                viewLabel: t(permission.view ? "viewGranted" : "viewDenied"),
                manageLabel: t(permission.manage ? "manageGranted" : "manageDenied"),
                viewIcon: permission.view ? "bi-check-circle-fill" : "bi-dash-circle",
                manageIcon: permission.manage ? "bi-check-circle-fill" : "bi-dash-circle",
              };
            }),
          }
        );
        replaceSelectOptions(
          $("access-grant-role"),
          roles.map(role => ({value: role, label: role}))
        );
        $("access-grant-role").value = activeRole;
        replaceSelectOptions(
          $("access-grant-user"),
          state.users.map(user => ({
            value: user.subject,
            label: `${user.display_name} · ${user.role}`,
          }))
        );
        renderAccessGrantRows();
      }
      function renderAccessGrantRows() {
        const grantOptions = state.accessScopeLabels || {};
        $("access-grants-body").innerHTML = render("access-grant-rows", {
          grants: state.accessGrants.map(grant => {
            const isRole = grant.principal_type === "role"
              || grant.principal_subject.startsWith("role:");
            const role = grant.role || grant.principal_subject.replace(/^role:/, "");
            const user = state.users.find(item =>
              item.subject === grant.principal_subject
            );
            const resourceKey = grant.resource_id
              || grant.resource_key
              || grant.project_id
              || grant.legal_entity_code;
            const scopeLabel = grantOptions[
              `${grant.resource_type}:${resourceKey}`
            ];
            return {
              id: grant.id,
              principal: isRole ? role : (user?.display_name || grant.principal_subject),
              principalHint: isRole ? t("roleGroupAllMembers") : (user?.role || t("specificUser")),
              principalIcon: isRole ? "bi-people-fill" : "bi-person-fill",
              principalTone: isRole ? "is-role" : "is-user",
              scope: scopeLabel || [
                humanize(grant.resource_type),
                resourceKey ? String(resourceKey) : t("entireOrganization"),
              ].filter(Boolean).join(" · "),
              permissions: (grant.permissions || []).map(humanize).join(", "),
              expiry: grant.revoked_at
                ? `${t("revoked")} ${formatDate(grant.revoked_at)}`
                : grant.valid_until
                  ? formatDate(grant.valid_until)
                  : t("noExpiry"),
              revoked: Boolean(grant.revoked_at),
            };
          }),
        });
        LeoAdminDom.all("[data-revoke-grant]", $("access-grants-body"))
          .forEach(button => button.addEventListener("click", () =>
            revokeAccessGrant(button.dataset.revokeGrant)
          ));
      }
      async function loadAccessScopeOptions() {
        const type = $("access-grant-resource-type").value;
        const select = $("access-grant-scope");
        const manual = $("access-grant-scope-manual");
        state.accessScopeLabels ||= {};
        if (type === "tenant") {
          select.disabled = true;
          manual.classList.add("d-none");
          replaceSelectOptions(select, [{
            value: "",
            label: t("entireOrganization"),
          }]);
          return;
        }
        const config = {
          project: ["projects", item => item.id, item => item.name || item.project_code],
          legal_entity: ["legal-entities", item => item.legal_entity_code, item => item.legal_name],
          unit: ["units", item => item.id, item => item.unit_code],
          opportunity: ["opportunities", item => item.id, item => item.name || item.opportunity_code],
          business_metric: ["metrics", item => item.id, item => item.name || item.metric_code],
          knowledge_source: ["knowledge-sources", item => item.id, item => item.name],
          customer_profile: ["customer-profiles", item => item.cdp_profile_id, item => item.full_name || item.cdp_profile_id],
          survey: ["surveys", item => item.id, item => item.name || item.code],
        }[type];
        select.disabled = false;
        replaceSelectOptions(select, [{
          value: "",
          label: t("loadingOptions"),
        }]);
        manual.classList.add("d-none");
        if (!config) return;
        try {
          const [resource, valueOf, labelOf] = config;
          const endpoint = ["customer-profiles", "surveys"].includes(resource)
            ? `${apiBase}/${resource}?page_size=100`
            : `${apiBase}/resources/${resource}?page_size=100`;
          const result = await api(endpoint);
          const items = result.items || [];
          replaceSelectOptions(select, [
            {value: "", label: t("selectResource")},
            ...items.map(item => {
              const value = String(valueOf(item) || "");
              const label = String(labelOf(item) || value);
              state.accessScopeLabels[`${type}:${value}`] = label;
              return {value, label};
            }),
          ]);
          select.classList.remove("d-none");
          manual.classList.add("d-none");
          renderAccessGrantRows();
        } catch (error) {
          select.classList.add("d-none");
          manual.classList.remove("d-none");
          manual.placeholder = t("manualResourceIdHint", {message: error.message});
        }
      }
      function syncAccessGrantTarget() {
        const type = LeoAdminDom.one(
          'input[name="access-grant-principal-type"]:checked'
        )?.value || "role";
        $("access-grant-role-wrap").classList.toggle("d-none", type !== "role");
        $("access-grant-user-wrap").classList.toggle("d-none", type !== "user");
      }
      function setAccessGrantForm(open) {
        $("role-permission-grant-form-wrap").classList.toggle("d-none", !open);
        $("role-permission-new-grant").setAttribute(
          "aria-expanded", open ? "true" : "false"
        );
        if (open) $("access-grant-role").value = state.rolePermissionRole;
      }
      async function saveAccessGrant(event) {
        event.preventDefault();
        const permissions = LeoAdminDom.all(
          "[data-access-grant-permission]",
          $("access-grant-form")
        ).filter(input => input.checked).map(input =>
          input.dataset.accessGrantPermission
        );
        const principalType = LeoAdminDom.one(
          'input[name="access-grant-principal-type"]:checked'
        )?.value || "role";
        const selectedUser = state.users.find(user =>
          user.subject === $("access-grant-user").value
        );
        const resourceType = $("access-grant-resource-type").value;
        const scope = resourceType === "tenant"
          ? null
          : ($("access-grant-scope").classList.contains("d-none")
            ? $("access-grant-scope-manual").value.trim()
            : $("access-grant-scope").value);
        if (resourceType !== "tenant" && !scope) {
          showError(t("resourceScopeRequired"));
          return;
        }
        const expiresValue = $("access-grant-valid-until").value;
        $("access-grant-save").disabled = true;
        try {
          const payload = {
            principal_type: principalType,
            principal_subject: principalType === "user"
              ? selectedUser?.subject
              : null,
            resource_type: resourceType,
            role: principalType === "role"
              ? $("access-grant-role").value
              : (selectedUser?.role || state.rolePermissionRole),
            permissions,
            valid_until: expiresValue
              ? new Date(expiresValue).toISOString()
              : null,
          };
          if (resourceType === "project") {
            payload.project_id = scope;
            payload.resource_id = scope;
          } else if (resourceType === "legal_entity") {
            payload.legal_entity_code = scope;
          } else if (resourceType === "customer_profile") {
            payload.resource_key = scope;
          } else if (resourceType !== "tenant") {
            payload.resource_id = scope;
          }
          await api(`${apiBase}/access-grants`, {
            method: "POST",
            body: JSON.stringify(payload),
          });
          $("access-grant-form").reset();
          syncAccessGrantTarget();
          setAccessGrantForm(false);
          await loadRolePermissions();
          toast(t("resourceAccessGranted"));
        } catch (error) {
          showError(error.message);
        } finally {
          $("access-grant-save").disabled = false;
        }
      }
      async function revokeAccessGrant(grantId) {
        try {
          await api(
            `${apiBase}/access-grants/${encodeURIComponent(grantId)}`,
            {method: "DELETE"}
          );
          await loadRolePermissions();
          toast(t("resourceAccessRevoked"));
        } catch (error) {
          showError(error.message);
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
        const selectedRole = $("dashboard-user-role").value;
        const locked = privilegedRole(selectedRole);
        const normalized = Object.keys(permissions || {}).length
          ? locked
            ? Object.fromEntries(permissionEntities.map(([entity]) => [
                entity, {view: true, manage: true}
              ]))
            : permissions
          : rolePermissionPreset(selectedRole);
        $("dashboard-user-permissions").innerHTML = render("permission-rows", {
          permissions: permissionEntities.map(([entity, labelKey, icon]) => {
            const actions = normalized[entity] || {view: false, manage: false};
            const manageSupported = [
              "legal-entities", "projects", "units", "opportunities",
              "metrics", "customer-profiles", "knowledge-sources", "surveys",
              "user-management"
            ].includes(entity);
            return {
              entity,
              label: t(labelKey),
              icon,
              view: actions.view,
              manage: actions.manage,
              manageSupported,
              locked,
              viewLabel: `${t("viewAccess")}: ${t(labelKey)}`,
              manageLabel: `${t("manageAccess")}: ${t(labelKey)}`,
            };
          })
        });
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
        $("dashboard-user-role-hint").textContent =
          dashboardConfig.roleDescriptions[$("dashboard-user-role").value] || "";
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
        return render("status-chip", {
          tone: tone || statusTone(value),
          icon,
          label: humanize(value),
        });
      }
      function statusIcon(value) {
        if (["approved","active","completed","verified","fresh","selling"].includes(value)) return "bi-check-circle-fill";
        if (["pending","pending_review","processing","queued","screening","under_review","hold","needs_input","partially_verified","stale"].includes(value)) return "bi-hourglass-split";
        if (["rejected","failed","conflicting","withdrawn","expired"].includes(value)) return "bi-x-circle-fill";
        if (["ready_for_review","review","new"].includes(value)) return "bi-eye";
        if (["converted","won"].includes(value)) return "bi-trophy-fill";
        return "bi-circle";
      }
      function statusTone(value) {
        if (["approved","active","completed","verified","fresh","selling"].includes(value)) return "green";
        if (["pending","pending_review","processing","queued","screening","under_review","hold","needs_input","partially_verified","stale"].includes(value)) return "amber";
        if (["rejected","failed","conflicting","withdrawn","expired"].includes(value)) return "red";
        if (["ready_for_review","review","converted","won"].includes(value)) return "blue";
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
        $("stat-cards").innerHTML = render("overview-stats", {
          stats: stats.map(([view, icon, rawValue, label, meta, tone]) => ({
            view, icon, tone,
            value: compactNumber(rawValue),
            label,
            meta: meta || t("openWorkspace"),
          })),
        });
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
        $("core-data-cards").innerHTML = render("overview-modules", {
          modules: modules.map(([view,icon,title,description,meta,variant,rate]) => ({
            view,
            icon,
            title,
            description,
            meta,
            variantClass: variant ? `overview-module-${variant}` : "",
            analytics: variant === "analytics",
            rateLabel: `${compactNumber(rate)}%`,
            rateAria: t("indexedSourceRate", {rate}),
            widthClass: widthClass(rate || 0),
          })),
        });
        $("governance-health").innerHTML = render("governance-health", {
          heading: t("searchIndexHealth"),
          indexedRate,
          statusClass: indexedRate === 100 ? "is-complete" : failed ? "is-attention" : "is-progress",
          statusLabel: t(indexedRate === 100 ? "indexHealthy" : failed ? "indexNeedsAttention" : "indexUpdating"),
          trackClass: indexedRate === 100 ? "is-complete" : "",
          indexedAria: t("indexedSourceRate", {rate: indexedRate}),
          indexedWidthClass: widthClass(indexedRate),
          processingWidthClass: widthClass(processingRate),
          failedWidthClass: widthClass(failedRate),
          indexedLabel: t("indexedSources"),
          processingLabel: t("indexingInProgress"),
          failedLabel: t("needsAttention"),
          indexed: compactNumber(indexed),
          processing: compactNumber(processing),
          failed: compactNumber(failed),
        });
        const governanceTotals = [
          [t("sources"),data.counts.knowledge_sources,"blue","bi-book"],
          [t("chunks"),data.counts.knowledge_chunks,"blue","bi-collection"]
        ];
        $("governance-totals").innerHTML = render("governance-totals", {
          totals: governanceTotals.map(([label,value,tone,icon]) => ({
            label, tone, icon, value: compactNumber(value),
          })),
        });
        const row = (label, icon, values) => render("governance-row", {
          label,
          icon,
          values: values.map(([value,count,filter,tone]) => ({
            icon: statusIcon(value),
            label: humanize(value),
            count: compactNumber(count),
            filter,
            tone,
          })),
        });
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
        $("recent-activity").innerHTML = data.recent_activity.length
          ? render("recent-activity", {
              items: data.recent_activity.map(item => ({
                actor: item.actor_subject,
                action: humanize(item.action),
                entityType: humanize(item.entity_type),
                date: formatDate(item.occurred_at),
              })),
            })
          : render("empty-icon", {
              className: "py-4 text-center text-secondary",
              icon: "bi-clock d-block fs-3 mb-2",
              text: t("noAuditActivity"),
            });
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
          $("overview-loading").innerHTML = render("alert", {
            className: "alert-warning m-4",
            icon: "bi-exclamation-circle me-1",
            message: t("noTenantData", {message: error.message}),
          });
        }
      }

      function renderFilterControls(config) {
        $("list-filter-controls").innerHTML = render("filter-controls", {
          filters: config.filters.map(([key,labelKey,options]) => ({
            key,
            icon: filterIcon(key),
            label: t(labelKey),
            allLabel: state.view === "work-runs" && key === "status"
              ? t("allStatuses")
              : t("allFilters", {label: t(labelKey).toLocaleLowerCase(locale())}),
            options: options.map(value => ({
              value,
              label: humanize(value),
              selected: state.filters[key] === value || state.quickFilters[key] === value,
            })),
          })),
        });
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
        container.innerHTML = render("knowledge-source-metrics", {
          metrics: metrics.map(metric => {
          const value = compactNumber(metric.value || 0);
          return {
            ...metric,
            button: metric.status !== null,
            value,
            ariaLabel: t("filterKnowledgeSources", {label: metric.label, count: value}),
          };
        })
        });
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
          $("knowledge-source-metrics").innerHTML = render("alert", {
            className: "alert-warning mb-0 knowledge-source-metrics-error",
            icon: "bi-exclamation-circle me-1",
            message: t("knowledgeMetricsUnavailable", {message: error.message}),
          });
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
        $("processing-job-metrics").innerHTML = render("processing-job-metrics", {
          metrics: metrics.map(metric => ({
            ...metric,
            value: compactNumber(metric.value),
            ariaLabel: t("filterProcessingJobs", {
              label: metric.label,
              count: compactNumber(metric.value),
            }),
          })),
        });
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
          $("processing-job-metrics").innerHTML = render("alert", {
            className: "alert-warning mb-0",
            icon: "bi-exclamation-circle me-1",
            message: t("processingMetricsUnavailable", {message: error.message}),
          });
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
        return render("record-identity", {
          index,
          image: recordImage(record),
          icon: config.icon || "bi-file-earmark-text",
          ariaLabel: t("viewRecord", {record: value || t("record")}),
          primary: value == null || value === "" ? "—" : value,
          secondary: secondary == null || secondary === "" ? moduleTitle(config) : secondary,
        });
      }
      function cellValue(key, value) {
        if (key.endsWith("_at") || key === "occurred_at") return escapeHtml(formatDate(value));
        if (key.includes("status") || key === "status") return chip(value);
        if (typeof value === "boolean") return escapeHtml(humanize(String(value)));
        if (typeof value === "number" || ["value","asking_price"].includes(key)) return escapeHtml(compactNumber(value));
        if (Array.isArray(value)) return render("count-badge", {
          icon: "bi-list-ul me-1",
          count: compactNumber(value.length),
          label: t("items"),
        });
        if (value && typeof value === "object") {
          const count = Object.keys(value).length;
          return render("count-badge", {
            icon: "bi-layout-text-window-reverse me-1",
            count: compactNumber(count),
            label: t("fields"),
          });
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
        return render("unit-status-chip", {
          status: value || "draft",
          icon,
          label: t(labelKey),
        });
      }
      function unitCellValue(key, value, record) {
        if (key === "project_id") {
          return render("unit-value", {
            className: "unit-project-name",
            value: unitProjectLabel(record),
          });
        }
        if (key === "unit_type") {
          return render("unit-value", {
            className: "unit-type-label",
            value: unitChoiceLabel("unit_type", value),
          });
        }
        if (key === "inventory_status") return unitInventoryStatusChip(value);
        if (key === "list_price") {
          return render("unit-value", {
            className: "unit-price",
            value: formatMoney(value, record.currency || "VND"),
          });
        }
        if (key === "status_as_of") {
          return render("unit-value", {
            className: "unit-status-date",
            icon: "bi-calendar3",
            value: formatDate(value),
          });
        }
        if (key === "version") {
          return render("unit-value", {
            className: "unit-version",
            icon: "bi-layers",
            value: value ?? 1,
          });
        }
        if (key === "block_code") {
          return render("unit-value", {
            className: "unit-block-code",
            value: value || "—",
          });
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
        if (key === "owner_subject" || type === "user-select") {
            const options = state.users
              .filter(user => user.is_active !== false)
              .sort((a, b) => dashboardUserLabel(a).localeCompare(dashboardUserLabel(b)))
              .map(user => ({
                value: user.subject,
                label: dashboardUserLabel(user),
                selected: dashboardUserMatchesOwner(user, current),
              }));
            const matched = state.users.find(user =>
              dashboardUserMatchesOwner(user, current)
            );
            const legacyValue = current && !matched ? String(current) : "";
            control = render("form-select", {
              id,
              name: key,
              required,
              showEmpty: !required,
              notSetLabel: t("notSet"),
              legacy: Boolean(legacyValue),
              legacyValue,
              legacyLabel: legacyValue
                ? `${ownerSubjectLabel(legacyValue)} (${t("existingValue")})`
                : "",
              options: render("select-options", {options}),
              className: "owner-user-select",
            });
            return render("form-field", {
              id,
              label,
              hint: "",
              control,
            });
        }
        if (type === "boolean") {
          return render("form-boolean-field", {
            id,
            name: key,
            checked: Boolean(current),
            label,
          });
        }
        let control;
        if (type === "select" || type === "multi-select") {
          let legacyValues = type === "multi-select" && Array.isArray(current)
            ? current.map(String).filter(value => !choices.includes(value))
            : [];
          let availableChoices = [...choices, ...legacyValues];
          if (key === "owner_unit") {
            const responsibleTeams = [
              "CEO / Executive",
              "Business Director",
              "Sales",
              "Finance",
              "Khối Tài chính",
              "Legal & Compliance",
              "Pháp chế",
              "Pháp chế & Tuân thủ",
              "Khối Kinh doanh",
              "IT & Security",
              "Marketing",
              "Executive Office",
              "Project Management",
              "Operations",
              "Accounting",
              "HR",
            ];
            availableChoices = [...responsibleTeams];
            if (current && !availableChoices.includes(String(current))) {
              availableChoices.push(String(current));
            }
            legacyValues = [];
          }
          const hasLegacyValue = type !== "multi-select"
            && current != null
            && current !== ""
            && !choices.includes(String(current));
          const isSelected = choice => Array.isArray(current)
            ? current.map(String).includes(choice)
            : String(current ?? "") === choice;
          const optionLabel = choice => {
            if (key === "owner_unit") {
              return responsibleTeamLabel(choice);
            }
            const translationKey = `${key}Option_${choice}`;
            const translated = t(translationKey);
            return translated === translationKey ? humanize(choice) : translated;
          };
          const renderChoice = values => render("select-options", {
            options: values.map(choice => ({
              value: choice,
              label: optionLabel(choice),
              selected: isSelected(choice),
            })),
          });
          const options = key === "unit_type"
            ? render("select-optgroups", {groups: [
                ["residentialUnits", ["house", "single_family_home", "apartment", "condominium", "studio", "loft", "co_living", "serviced_apartment", "duplex", "penthouse", "condotel", "townhouse", "semi_detached_house", "villa", "bungalow", "cottage", "cabin", "mobile_home", "shophouse"]],
                ["commercialUnits", ["mixed_use_building", "office", "coworking_space", "retail_space", "shopping_center", "restaurant", "medical_office", "clinic"]],
                ["hospitalityUnits", ["hotel_room", "resort_villa"]],
                ["industrialUnits", ["warehouse", "factory", "logistics_center", "flex_space", "data_center"]],
                ["landUnits", ["land_plot", "residential_land", "commercial_land", "agricultural_land", "farm", "development_site", "parking_space"]],
              ].map(([groupKey, groupChoices]) => ({
                label: t(groupKey),
                options: renderChoice(groupChoices.filter(choice => choices.includes(choice))),
              }))})
            : renderChoice(availableChoices);
          control = render("form-select", {
            id,
            name: key,
            required,
            showEmpty: false,
            notSetLabel: t("notSet"),
            legacy: hasLegacyValue,
            legacyValue: current,
            legacyLabel: `${optionLabel(current)} (${t("existingValue")})`,
            options,
            multiple: type === "multi-select",
            hideEmpty: type === "multi-select",
            size: Math.min(choices.length, 5),
            className: type === "multi-select"
              ? "record-multi-select"
              : key === "owner_unit"
                ? "responsible-team-select"
                : "",
          });
        } else if (type === "relation") {
          control = render("form-select", {
            id,
            name: key,
            required,
            showEmpty: true,
            notSetLabel: required ? t("selectOption") : t("notSet"),
            options: Array.isArray(relationOptions[key])
              ? render("select-options", {
                  options: relationOptions[key].map(option => ({
                    value: option.value,
                    label: option.label,
                    selected: String(current ?? "") === String(option.value),
                  })),
                })
              : "",
          });
          if (!Array.isArray(relationOptions[key])) {
            control = render("form-input", {
              id,
              name: key,
              type: "text",
              value: formValue(current),
              required,
              maxlength: 100,
              placeholder: t(field[0] === "project_id" ? "projectId" : "code"),
            });
          }
        } else if (type === "textarea" || type === "json") {
          const jsonValue = type === "json" && (current == null || current === "")
            ? "{}"
            : formValue(current);
          control = render("form-textarea", {
            id,
            name: key,
            className: type === "json" ? "font-monospace data-json-input" : "",
            rows: type === "json" ? 5 : 3,
            required,
            json: type === "json",
            value: jsonValue,
          });
        } else {
          const inputType = type === "datetime" ? "datetime-local" : type;
          const inputValue = type === "datetime"
            ? formDateTimeValue(current)
            : formValue(current);
          control = render("form-input", {
            id,
            name: key,
            type: inputType,
            value: inputValue,
            required,
            maxlength: 255,
            step: type === "number",
            age: key === "age",
            min: key === "latitude"
              ? "-90"
              : key === "longitude"
                ? "-180"
                : ["land_area_m2", "asking_price"].includes(key)
                  ? "0"
                  : "",
            max: key === "latitude"
              ? "90"
              : key === "longitude"
                ? "180"
                : "",
          });
        }
        const fullWidth = ["textarea", "json", "address"].includes(type);
        return render("form-field", {
          columnClass: fullWidth ? "col-12" : "col-md-6",
          id,
          name: key,
          label,
          required,
          control,
          hint: key === "unit_type"
            ? t("unitTypeHint")
            : key === "orientation"
              ? t("orientationHint")
              : ["latitude", "longitude"].includes(key)
                ? t("coordinatesHint")
                : key === "address" && ["opportunities", "projects", "units"].includes(view)
                  ? t("mapAddressHint")
                  : "",
        });
      }
      function metricAggregationMethodLabel(value) {
        const labelKey = {
          sum: "aggregationSum",
          average: "aggregationAverage",
          weighted_average: "aggregationWeightedAverage",
          weighted_or_latest: "aggregationWeightedLatest",
          latest: "aggregationLatest",
          min: "aggregationMinimum",
          max: "aggregationMaximum",
          count: "aggregationCount",
        }[value];
        return labelKey ? t(labelKey) : humanize(value || "");
      }
      function metricAggregationState(value) {
        const source = value && typeof value === "object" ? value : {};
        return {
          aggregation: source.aggregation || "sum",
          timezone: source.timezone || "Asia/Ho_Chi_Minh",
          grain: Array.isArray(source.grain)
            ? source.grain.filter(item => typeof item === "string")
            : ["tenant", "legal_entity", "project", "period"],
          missing_is_zero: source.missing_is_zero === true,
          extra: Object.fromEntries(
            Object.entries(source).filter(([key]) =>
              !["aggregation", "timezone", "grain", "missing_is_zero"].includes(key)
            )
          ),
        };
      }
      function metricAggregationPreview(rule) {
        return t("aggregationPreviewText", {
          method: metricAggregationMethodLabel(rule.aggregation),
          grain: (rule.grain || []).map(value => humanize(value)).join(" + ") || "—",
          timezone: rule.timezone || "—",
          missing: rule.missing_is_zero ? t("zero") : t("missingValue"),
        });
      }
      function bindMetricAggregationBuilder(form) {
        if (state.view !== "metrics" || !form) return;
        const builder = LeoAdminDom.one(".aggregation-rule-builder", form);
        if (!builder) return;
        const json = LeoAdminDom.one("[data-aggregation-json]", builder);
        if (!json) return;
        const sync = () => {
          let current = {};
          try {
            const parsed = JSON.parse(json.value || "{}");
            current = parsed && typeof parsed === "object" && !Array.isArray(parsed)
              ? parsed
              : {};
          } catch {
            current = {};
          }
          const grainControls = LeoAdminDom.all("[data-aggregation-grain]", builder);
          if (!grainControls.some(control => control.checked)) {
            const tenant = grainControls.find(control => control.value === "tenant");
            if (tenant) tenant.checked = true;
          }
          const rule = {
            ...Object.fromEntries(
              Object.entries(current).filter(([key]) =>
                !["aggregation", "timezone", "grain", "missing_is_zero"].includes(key)
              )
            ),
            aggregation: LeoAdminDom.one('[data-aggregation-field="aggregation"]', builder).value,
            timezone: LeoAdminDom.one('[data-aggregation-field="timezone"]', builder).value,
            grain: grainControls.filter(control => control.checked).map(control => control.value),
            missing_is_zero: LeoAdminDom.one('[data-aggregation-field="missing_is_zero"]', builder).checked,
          };
          json.value = JSON.stringify(rule, null, 2);
          LeoAdminDom.one("[data-aggregation-preview]", builder).textContent =
            metricAggregationPreview(rule);
        };
        LeoAdminDom.all("[data-aggregation-field], [data-aggregation-grain]", builder)
          .forEach(control => control.addEventListener("change", sync));
        sync();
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
      function bindUnitTypeLayout(form) {
        if (state.view !== "units" || !form) return;
        const unitType = form.elements?.namedItem("unit_type");
        if (!unitType) return;
        const standaloneTypes = new Set([
          "house",
          "single_family_home",
          "townhouse",
          "semi_detached_house",
          "villa",
          "bungalow",
          "cottage",
          "cabin",
          "mobile_home",
          "shophouse",
          "resort_villa",
        ]);
        const residentialTypes = new Set([
          "house",
          "single_family_home",
          "apartment",
          "condominium",
          "studio",
          "loft",
          "co_living",
          "serviced_apartment",
          "duplex",
          "penthouse",
          "condotel",
          "townhouse",
          "semi_detached_house",
          "villa",
          "bungalow",
          "cottage",
          "cabin",
          "mobile_home",
          "shophouse",
          "resort_villa",
        ]);
        const hospitalityTypes = new Set(["hotel_room"]);
        const landTypes = new Set([
          "land_plot",
          "residential_land",
          "commercial_land",
          "agricultural_land",
          "farm",
          "development_site",
        ]);
        const fieldWrapper = key => LeoAdminDom.one(
          `[data-record-field-name="${key}"]`,
          form
        );
        const setFieldActive = (key, active) => {
          const control = form.elements?.namedItem(key);
          const wrapper = fieldWrapper(key);
          if (control) {
            control.disabled = !active;
            control.dataset.unitTypeInactive = active ? "false" : "true";
          }
          if (wrapper) {
            wrapper.classList.toggle("d-none", !active);
          }
        };
        const sync = () => {
          const hasType = Boolean(unitType.value);
          const land = landTypes.has(unitType.value);
          const standalone = standaloneTypes.has(unitType.value) || land;
          const residential = residentialTypes.has(unitType.value);
          const hospitality = hospitalityTypes.has(unitType.value);
          setFieldActive("block_code", !hasType || !standalone);
          setFieldActive("floor_number", !hasType || !standalone);
          setFieldActive("bedroom_count", !hasType || residential);
          setFieldActive(
            "bathroom_count",
            !hasType || residential || hospitality
          );
          setFieldActive("orientation", !hasType || !land);
          setFieldActive("view_description", !hasType || !land);
          fieldWrapper("project_id")?.classList.toggle(
            "col-12",
            standalone
          );
          fieldWrapper("project_id")?.classList.toggle(
            "col-md-6",
            !standalone
          );
          fieldWrapper("unit_type")?.classList.add("record-unit-type-field");
          const hint = LeoAdminDom.one(
            '[data-record-field-name="unit_type"] .form-text',
            form
          );
          if (hint) {
            hint.textContent = !hasType
              ? t("unitTypeHint")
              : land
              ? t("unitTypeLandHint")
              : standalone
                ? t("unitTypeStandaloneHint")
                : residential
                  ? t("unitTypeResidentialHint")
                  : hospitality
                    ? t("unitTypeHospitalityHint")
                    : t("unitTypeCommercialHint");
          }
        };
        unitType.addEventListener("change", sync);
        sync();
      }
      function realEstateEditorTab(titleKey, introKey, icon, body) {
        return render("record-editor-tab-card", {
          title: t(titleKey),
          intro: t(introKey),
          icon,
          body,
        });
      }
      function renderRecordEditorSections(view, fields, record, relationOptions, imageUploader = "") {
        if (view === "projects") {
          const renderFields = names => render("record-field-row", {
            fields: names.map(name => fields.find(field => field[0] === name))
              .filter(Boolean)
              .map(field => {
                const value = field[0] === "attributes"
                  ? attributesWithoutImage(record?.attributes)
                  : record?.[field[0]];
                return renderRecordFormField(view, field, value, relationOptions);
              })
              .join(""),
          });
          return detailTabs([
            {
              label: t("projectBasics"),
              icon: "bi-building",
              content: realEstateEditorTab(
                "projectBasics",
                "projectBasicsIntro",
                "bi-building",
                renderFields(["project_code", "name", "legal_entity_code", "project_type"])
              ),
            },
            {
              label: t("projectLifecycle"),
              icon: "bi-signpost-split",
              content: realEstateEditorTab(
                "projectLifecycle",
                "projectLifecycleIntro",
                "bi-signpost-split",
                renderFields(["status", "sales_approval_status", "published_at"])
              ),
            },
            {
              label: t("locationMap"),
              icon: "bi-geo-alt",
              content: realEstateEditorTab(
                "locationMap",
                "locationMapIntro",
                "bi-geo-alt",
                renderFields(["address", "district", "city", "region_id", "latitude", "longitude"])
                  + renderOpportunityMap(record, true)
              ),
            },
            {
              label: t("projectStory"),
              icon: "bi-card-text",
              content: realEstateEditorTab(
                "projectStory",
                "projectStoryIntro",
                "bi-card-text",
                renderFields(["description"])
              ),
            },
            {
              label: t("optionalMedia"),
              icon: "bi-images",
              content: realEstateEditorTab(
                "optionalMedia",
                "optionalMediaIntro",
                "bi-images",
                imageUploader
              ),
            },
            {
              label: t("dataLineage"),
              icon: "bi-diagram-3",
              content: realEstateEditorTab(
                "dataLineage",
                "dataLineageIntro",
                "bi-diagram-3",
                renderFields(["source_system", "source_record_id", "source_updated_at", "attributes"])
              ),
            },
          ]);
        }
        if (view === "units") {
          const renderFields = names => render("record-field-row", {
            fields: names.map(name => fields.find(field => field[0] === name))
              .filter(Boolean)
              .map(field => {
                const value = field[0] === "attributes"
                  ? attributesWithoutImage(record?.attributes)
                  : record?.[field[0]];
                return renderRecordFormField(view, field, value, relationOptions);
              })
              .join(""),
          });
          return detailTabs([
            {
              label: t("unitBasics"),
              icon: "bi-box-seam",
              content: realEstateEditorTab(
                "unitBasics",
                "unitBasicsIntro",
                "bi-box-seam",
                renderFields(["unit_code", "unit_type", "project_id", "block_code", "floor_number"])
              ),
            },
            {
              label: t("propertyDetails"),
              icon: "bi-house-check",
              content: realEstateEditorTab(
                "propertyDetails",
                "propertyDetailsIntro",
                "bi-house-check",
                renderFields(["bedroom_count", "bathroom_count", "net_area_m2", "gross_area_m2", "orientation", "view_description"])
              ),
            },
            {
              label: t("locationMap"),
              icon: "bi-geo-alt",
              content: realEstateEditorTab(
                "locationMap",
                "locationMapIntro",
                "bi-geo-alt",
                renderFields(["address", "district", "city", "latitude", "longitude"])
                  + renderOpportunityMap(record, true)
              ),
            },
            {
              label: t("pricingAvailability"),
              icon: "bi-cash-coin",
              content: realEstateEditorTab(
                "pricingAvailability",
                "pricingAvailabilityIntro",
                "bi-cash-coin",
                renderFields(["list_price", "currency", "price_version", "inventory_status", "status_as_of", "is_public"])
              ),
            },
            {
              label: t("optionalMedia"),
              icon: "bi-images",
              content: realEstateEditorTab(
                "optionalMedia",
                "optionalMediaIntro",
                "bi-images",
                imageUploader
              ),
            },
            {
              label: t("dataLineage"),
              icon: "bi-diagram-3",
              content: realEstateEditorTab(
                "dataLineage",
                "dataLineageIntro",
                "bi-diagram-3",
                renderFields(["source_system", "source_record_id", "source_updated_at", "attributes"])
              ),
            },
          ]);
        }
        if (view === "metrics") {
          const renderFields = names => render("record-field-row", {
            fields: names
              .map(name => fields.find(field => field[0] === name))
              .filter(Boolean)
              .map(field => renderRecordFormField(view, field, record?.[field[0]], relationOptions))
              .join(""),
          });
          const tabs = [
            {
              label: t("metricDefinition"),
              icon: "bi-speedometer2",
              content: renderFields(["metric_code", "name", "category", "unit", "direction"]),
            },
            {
              label: t("aggregationRule"),
              icon: "bi-calculator",
              content: renderMetricAggregationBuilder(record?.aggregation_rule, renderFields([
                "freshness_sla_minutes",
              ])),
            },
            {
              label: t("ownershipStatus"),
              icon: "bi-diagram-3",
              content: renderFields(["owner_unit", "source_systems", "status"]),
            },
          ];
          if (record) {
            tabs.push({
              label: t("relatedReports"),
              icon: "bi-file-earmark-bar-graph",
              content: renderMetricRelatedReports(record.related_reports),
            });
          }
          return detailTabs(tabs);
        }
        function renderMetricAggregationBuilder(value, freshnessField) {
          const state = metricAggregationState(value);
          const methods = [
            ["sum", "aggregationSum"],
            ["average", "aggregationAverage"],
            ["weighted_average", "aggregationWeightedAverage"],
            ["weighted_or_latest", "aggregationWeightedLatest"],
            ["latest", "aggregationLatest"],
            ["min", "aggregationMinimum"],
            ["max", "aggregationMaximum"],
            ["count", "aggregationCount"],
          ];
          if (!methods.some(([method]) => method === state.aggregation)) {
            methods.push([state.aggregation, null]);
          }
          const timezones = [
            "Asia/Ho_Chi_Minh",
            "UTC",
            "Asia/Bangkok",
            "Asia/Singapore",
          ];
          const grains = [
            ["tenant", "aggregationGrainTenant", "aggregationGrainTenantHint", "bi-building"],
            ["legal_entity", "aggregationGrainLegalEntity", "aggregationGrainLegalEntityHint", "bi-buildings"],
            ["project", "aggregationGrainProject", "aggregationGrainProjectHint", "bi-kanban"],
            ["period", "aggregationGrainPeriod", "aggregationGrainPeriodHint", "bi-calendar-range"],
          ];
          const rule = {
            ...state.extra,
            aggregation: state.aggregation,
            grain: state.grain,
            timezone: state.timezone,
            missing_is_zero: state.missing_is_zero,
          };
          return render("aggregation-rule-builder", {
            id: "record-aggregation_rule",
            title: t("aggregationRule"),
            intro: t("aggregationRuleIntro"),
            methodLabel: t("aggregationMethod"),
            methodHint: t("aggregationMethodHint"),
            timezoneLabel: t("reportTimezone"),
            timezoneHint: t("reportTimezoneHint"),
            grainLabel: t("aggregationGrain"),
            grainHint: t("aggregationGrainHint"),
            missingLabel: t("missingDataAsZero"),
            missingHint: t("missingDataAsZeroHint"),
            previewLabel: t("aggregationPreview"),
            preview: metricAggregationPreview(rule),
            advancedLabel: t("advancedJson"),
            advancedHint: t("aggregationAdvancedHint"),
            json: JSON.stringify(rule, null, 2),
            missingIsZero: state.missing_is_zero,
            methods: methods.map(([value,labelKey]) => ({
              value,
              label: labelKey ? t(labelKey) : humanize(value),
              selected: state.aggregation === value,
            })),
            timezones: [...new Set([...timezones, state.timezone])].map(value => ({
              value,
              label: value === "Asia/Ho_Chi_Minh"
                ? `${t("vietnamTime")} · ${value}`
                : value,
              selected: state.timezone === value,
            })),
            grains: grains.map(([value,labelKey,hintKey,icon]) => ({
              value,
              label: t(labelKey),
              hint: t(hintKey),
              icon,
              selected: state.grain.includes(value),
            })),
            footer: freshnessField,
          });
        }
        if (view === "opportunities") {
          const fieldNames = [
            ["dealInformation", "bi-briefcase", ["opportunity_code", "name", "legal_entity_code", "project_id", "land_area_m2", "asking_price", "currency"]],
            ["ownershipStatus", "bi-person-check", ["owner_subject", "owner_unit", "status", "verification_status"]],
            ["locationMap", "bi-geo-alt", ["address", "latitude", "longitude"]],
            ["dataLineage", "bi-diagram-3", ["source_system", "source_record_id", "attributes"]],
          ];
          const renderFields = names => render("record-field-row", {
            fields: names.map(name => fields.find(field => field[0] === name))
              .filter(Boolean)
              .map(field => renderRecordFormField(view, field, record?.[field[0]], relationOptions))
              .join(""),
          });
          return detailTabs(fieldNames.map(([labelKey, icon, names]) => ({
            label: t(labelKey),
            icon,
            content: renderFields(names),
          })).concat({
            label: t("map"),
            icon: "bi-map",
            content: renderOpportunityMap(record, true),
          }));
        }
        if (!["projects", "units"].includes(view)) {
          return render("record-field-row", {fields: fields.map(field =>
            renderRecordFormField(view, field, record?.[field[0]], relationOptions)
          ).join("")});
        }
        return render("record-editor-sections", {
          sections: recordEditorSections(view, fields).map(section => {
            const body = render("record-field-row", {fields: section.fields.map(field => {
              const value = field[0] === "attributes"
                ? attributesWithoutImage(record?.attributes)
                : record?.[field[0]];
              return renderRecordFormField(view, field, value, relationOptions);
            }).join("")});
            return {
              ...section,
              title: t(section.titleKey),
              body,
            };
          }),
        });
      }
      function opportunityMapLocation(source = {}) {
        const opportunity = source && typeof source === "object" ? source : {};
        const latitudeValue = String(opportunity.latitude ?? "").trim();
        const longitudeValue = String(opportunity.longitude ?? "").trim();
        const latitude = Number(latitudeValue);
        const longitude = Number(longitudeValue);
        const coordinates = latitudeValue !== ""
          && longitudeValue !== ""
          && Number.isFinite(latitude)
          && Number.isFinite(longitude)
          && latitude >= -90
          && latitude <= 90
          && longitude >= -180
          && longitude <= 180
          ? `${latitude},${longitude}`
          : "";
        const address = String(opportunity.address || "").trim();
        const query = coordinates || address;
        return {
          query,
          coordinates,
          embedUrl: query
            ? `https://www.google.com/maps?q=${encodeURIComponent(query)}&z=16&output=embed`
            : "",
          externalUrl: query
            ? `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(query)}`
            : "",
        };
      }
      function renderOpportunityMap(record, isEditor = false) {
        const location = opportunityMapLocation(record);
        return render("opportunity-map", {
          kicker: t("mapLocation"),
          title: t(isEditor ? "mapPreview" : "location"),
          description: isEditor
            ? t("mapPreviewHint")
            : record?.address || t("mapLocationUnavailable"),
          emptyClass: location.embedUrl ? "d-none" : "",
          emptyTitle: t("mapLocationUnavailable"),
          emptyHint: t("locationMap"),
          embedUrl: location.embedUrl,
          externalUrl: location.externalUrl,
          linkClass: location.externalUrl ? "" : "d-none",
          openLabel: t("openInGoogleMaps"),
          coordinates: location.coordinates,
          coordinatesClass: location.coordinates ? "" : "d-none",
        });
      }
      function bindOpportunityMapPreview(form) {
        if (!["opportunities", "projects", "units"].includes(state.view) || !form) return;
        const latitude = form.elements?.namedItem("latitude");
        const longitude = form.elements?.namedItem("longitude");
        const address = form.elements?.namedItem("address");
        if (!(address || (latitude && longitude))) return;
        const iframe = LeoAdminDom.one("[data-opportunity-map-iframe]", form);
        const empty = LeoAdminDom.one("[data-opportunity-map-empty]", form);
        if (!iframe || !empty) return;
        const refresh = () => {
          const location = opportunityMapLocation({
            latitude: latitude?.value,
            longitude: longitude?.value,
            address: address?.value,
          });
          iframe.classList.toggle("d-none", !location.embedUrl);
          if (location.embedUrl) iframe.src = location.embedUrl;
          else iframe.removeAttribute("src");
          empty.classList.toggle("d-none", Boolean(location.embedUrl));
          const link = LeoAdminDom.one("[data-opportunity-map-link]", form);
          if (link) {
            link.classList.toggle("d-none", !location.externalUrl);
            if (location.externalUrl) link.href = location.externalUrl;
            else link.removeAttribute("href");
          }
          const coordinates = LeoAdminDom.one("[data-opportunity-map-coordinates]", form);
          if (coordinates) {
            coordinates.textContent = location.coordinates;
            coordinates.closest(".opportunity-map-coordinates")?.classList.toggle("d-none", !location.coordinates);
          }
        };
        [latitude, longitude, address].filter(Boolean).forEach(control => {
          control.addEventListener("input", refresh);
          control.addEventListener("change", refresh);
        });
        form.addEventListener("invalid", event => {
          const pane = event.target.closest?.(".tab-pane");
          if (!pane?.id) return;
          const trigger = LeoAdminDom.one(`[data-bs-target="#${CSS.escape(pane.id)}"]`, form);
          if (trigger) bootstrap.Tab.getOrCreateInstance(trigger).show();
        }, true);
        refresh();
      }
      function renderRecordImageUploader(view, record) {
        if (!["projects", "units"].includes(view)) return "";
        const multiple = view === "units";
        const image = recordImage(record);
        const images = recordImages(record);
        state.recordEditorImage = image;
        state.recordEditorImages = images;
        return render("record-image-uploader", {
          galleryClass: multiple ? "record-gallery-editor" : "",
          optionalMedia: t("optionalMedia"),
          title: t(multiple ? "unitImageGallery" : "projectCoverImage"),
          hint: t(multiple ? "unitImageGalleryHint" : "recordImageHint"),
          chooseLabel: t(multiple ? "addImages" : "chooseImage"),
          removeClass: images.length ? "" : "d-none",
          removeLabel: t(multiple ? "removeAllImages" : "removeImage"),
          countLabel: t("imageGalleryLimit", {count: images.length, max: 8}),
          multiple,
          previewClass: images.length ? "has-image" : "",
          cover: render("record-image-cover", {
            image: images[0] || "",
            alt: recordName(record) || t("recordImage"),
            multiple,
            coverLabel: t("coverImage"),
            emptyLabel: t(multiple ? "dropImagesHere" : "dropImageHere"),
            formatsLabel: t("imageFormatsHint"),
          }),
          gallery: recordGalleryItems(images),
        });
      }
      function recordGalleryItems(images) {
        return render("record-gallery-items", {
          images: images.map((image, index) => ({
            image,
            index,
            alt: t("unitImageNumber", {number: index + 1}),
            cover: index === 0,
            coverClass: index === 0 ? "is-cover" : "",
            setCoverLabel: t("setCoverImage"),
            removeLabel: t("removeImage"),
            coverLabel: t("cover"),
          })),
        });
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
        const refreshUploader = () => {
          const images = multiple ? state.recordEditorImages : state.recordEditorImage ? [state.recordEditorImage] : [];
          const image = images[0] || "";
          const dropzone = $("record-image-dropzone");
          dropzone.classList.toggle("has-image", Boolean(image));
          dropzone.innerHTML = render("record-image-cover", {
            image,
            alt: t("recordImage"),
            multiple,
            coverLabel: t("coverImage"),
            emptyLabel: t(multiple ? "dropImagesHere" : "dropImageHere"),
            formatsLabel: t("imageFormatsHint"),
          });
          $("record-image-remove-all").classList.toggle("d-none", !images.length);
          if (multiple) {
            const gallery = $("record-image-gallery");
            gallery.innerHTML = recordGalleryItems(images);
            gallery.querySelectorAll("[data-record-image-remove]").forEach(button => {
              button.addEventListener("click", () => {
                state.recordEditorImages.splice(Number(button.dataset.recordImageRemove), 1);
                state.recordEditorImage = state.recordEditorImages[0] || null;
                refreshUploader();
              });
            });
            gallery.querySelectorAll("[data-record-image-cover]").forEach(button => {
              button.addEventListener("click", () => {
                const [selected] = state.recordEditorImages.splice(Number(button.dataset.recordImageCover), 1);
                state.recordEditorImages.unshift(selected);
                state.recordEditorImage = selected;
                refreshUploader();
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
            refreshUploader();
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
          refreshUploader();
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
        refreshUploader();
      }
      function collectRecordFormPayload(form, fields) {
        const payload = {};
        fields.forEach(([key, , type]) => {
          const control = form.elements.namedItem(key);
          if (!control) return;
          if (control.dataset.unitTypeInactive === "true") {
            payload[key] = null;
            return;
          }
          if (control.disabled) return;
          if (type === "boolean") {
            payload[key] = Boolean(control.checked);
            return;
          }
          if (type === "multi-select") {
            payload[key] = Array.from(control.selectedOptions || []).map(
              option => option.value
            ).filter(Boolean);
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
        $("record-modal").classList.remove("opportunity-analysis-modal");
        $("record-modal").classList.toggle(
          "real-estate-record-modal",
          ["projects", "units"].includes(view)
        );
        state.recordDetail = record;
        state.recordEditorMode = record ? "edit" : "create";
        const title = record
          ? t("editRecord", {record: recordName(record)})
          : t("addModuleRecord", {module: moduleTitle(moduleConfig[view])});
        $("record-modal-title").textContent = title;
        $("record-modal-subtitle").textContent =
          t("organizationDataFormHint", {module: moduleTitle(moduleConfig[view])});
        $("record-modal-body").innerHTML = render("loading-state", {
          message: t("loadingForm"),
        });
        $("record-modal-actions").innerHTML = render("modal-close-button", {
          label: t("close"),
        });
        bootstrap.Modal.getOrCreateInstance($("record-modal")).show();
        try {
          const [relationOptions] = await Promise.all([
            formRelationOptions(view, config.fields),
            ensureDashboardUsers(),
          ]);
          if (view === "legal-entities" && relationOptions.parent_legal_entity_code && record) {
            relationOptions.parent_legal_entity_code =
              relationOptions.parent_legal_entity_code.filter(
                option => option.value !== record.legal_entity_code
              );
          }
          $("record-modal-body").innerHTML = render("record-editor-form", {
            icon: moduleConfig[view].icon,
            title,
            hint: t("requiredFieldsHint"),
            imageUploader: ["projects", "units"].includes(view)
              ? ""
              : renderRecordImageUploader(view, record),
            sections: renderRecordEditorSections(
              view,
              config.fields,
              record,
              relationOptions,
              renderRecordImageUploader(view, record)
            ),
            version: ["units", "metrics"].includes(view) && record ? record.version ?? 1 : "",
          });
          $("record-modal-actions").innerHTML = render("record-editor-actions", {
            cancelLabel: t("cancel"),
            saveLabel: record ? t("saveChanges") : t("createRecord"),
          });
          $("record-editor-form").addEventListener("submit", saveRecordEditor);
          bindMetricAggregationBuilder($("record-editor-form"));
          bindOpportunityMapPreview($("record-editor-form"));
          bindUnitTypeLayout($("record-editor-form"));
          await bindRecordImageUploader(view);
          $("record-editor-cancel").addEventListener("click", () => {
            if (record) openRecord(record);
            else bootstrap.Modal.getOrCreateInstance($("record-modal")).hide();
          });
          LeoAdminDom.one("input, select, textarea", $("record-editor-form"))?.focus();
        } catch (error) {
          $("record-modal-body").innerHTML = render("danger-inline", {
            message: error.message,
          });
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
        saveButton.innerHTML = render("button-content", {
          spinner: true,
          label: t("saving"),
        });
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
          if (["units", "metrics"].includes(view) && record) {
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
            saveButton.innerHTML = render("button-content", {
              icon: "bi-check2",
              label: t(record ? "saveChanges" : "createRecord"),
            });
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
        select.innerHTML = render("option-list", {
          placeholder: t("notSet"),
          options: records.map(record => ({
            value: record[definition.value],
            label: definition.label(record),
          })),
        });
      }
      let knowledgeUploadMaxProgress = 0;
      const knowledgeUploadDisabledState = new Map();
      function freezeKnowledgeUploadForm() {
        const form = $("knowledge-source-upload-form");
        knowledgeUploadDisabledState.clear();
        Array.from(form.elements).forEach(element => {
          knowledgeUploadDisabledState.set(element, element.disabled);
          element.disabled = true;
        });
        form.classList.add("is-processing");
        form.setAttribute("aria-busy", "true");
      }
      function restoreKnowledgeUploadForm() {
        const form = $("knowledge-source-upload-form");
        knowledgeUploadDisabledState.forEach((wasDisabled, element) => {
          element.disabled = wasDisabled;
        });
        knowledgeUploadDisabledState.clear();
        form.classList.remove("is-processing");
        form.removeAttribute("aria-busy");
      }
      async function openKnowledgeSourceUpload() {
        if (!canManageKnowledge()) return;
        knowledgeUploadMaxProgress = 0;
        restoreKnowledgeUploadForm();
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
          $(field).innerHTML = render("option-list", {
            placeholder: t("loadingRecords"),
            options: [],
          });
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
            $(field).innerHTML = render("option-list", {
              placeholder: t("notSet"),
              options: [],
            });
            $(field).insertAdjacentHTML(
              "afterend",
              render("inline-warning", {
                message: t("relationManualEntryHint"),
              })
            );
          } finally {
            $(field).disabled = false;
          }
        }));
        $("knowledge-source-upload-name").focus();
      }
      function updateKnowledgeUploadProgress(percent, step, title) {
        const requestedPercent = Math.max(0, Math.min(100, Math.round(percent)));
        if (requestedPercent < knowledgeUploadMaxProgress) {
          return knowledgeUploadMaxProgress;
        }
        const safePercent = requestedPercent;
        knowledgeUploadMaxProgress = safePercent;
        $("knowledge-upload-progress-panel").classList.remove("d-none");
        $("knowledge-upload-progress-title").textContent = title;
        $("knowledge-upload-progress-percent").textContent = `${safePercent}%`;
        const bar = $("knowledge-upload-progress-bar");
        const progressClass = `knowledge-upload-progress-${Math.floor(safePercent / 10) * 10}`;
        bar.className = `progress-bar progress-bar-striped progress-bar-animated ${progressClass}`;
        bar.style.width = `${safePercent}%`;
        bar.parentElement.setAttribute("aria-valuenow", String(safePercent));
        const steps = ["upload", "extract", "embed", "index"];
        const activeIndex = Math.max(0, steps.indexOf(step));
        LeoAdminDom.all("[data-upload-step]").forEach(element => {
          const index = steps.indexOf(element.dataset.uploadStep);
          element.classList.toggle("is-active", safePercent < 100 && index === activeIndex);
          element.classList.toggle("is-complete", safePercent >= 100 || index < activeIndex);
        });
        return safePercent;
      }
      function resetKnowledgeUploadAction() {
        const button = $("knowledge-source-upload-submit");
        button.disabled = false;
        button.type = "submit";
        button.removeAttribute("data-bs-dismiss");
        button.innerHTML = render("button-content", {
          icon: "bi-cloud-arrow-up",
          label: t("uploadAndIngest"),
          span: true,
        });
        $("knowledge-source-upload-cancel").hidden = false;
        $("knowledge-source-upload-cancel").disabled = false;
        $("knowledge-source-upload-close").disabled = false;
      }
      function setKnowledgeUploadProcessing() {
        knowledgeUploadMaxProgress = 0;
        freezeKnowledgeUploadForm();
        const button = $("knowledge-source-upload-submit");
        button.disabled = true;
        button.type = "submit";
        button.removeAttribute("data-bs-dismiss");
        $("knowledge-source-upload-cancel").hidden = true;
        $("knowledge-source-upload-close").disabled = true;
      }
      function setKnowledgeUploadComplete(succeeded, restoreControls = true) {
        if (restoreControls) restoreKnowledgeUploadForm();
        const button = $("knowledge-source-upload-submit");
        button.disabled = false;
        button.type = "button";
        button.setAttribute("data-bs-dismiss", "modal");
        button.innerHTML = render("button-content", {
          icon: succeeded ? "bi-check2-circle" : "bi-x-circle",
          label: t("close"),
          span: true,
        });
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
        if (form.getAttribute("aria-busy") === "true") return;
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
        fields.qr_enabled = $("knowledge-source-upload-qr-enabled").checked;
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
        button.innerHTML = render("button-content", {
          spinner: true,
          label: t("uploadingAndIngesting"),
        });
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
              Math.round(Math.min(percent, 100) * 0.25),
              "upload",
              t("uploadTransferring")
            );
          });
          updateKnowledgeUploadProgress(
            30,
            "extract",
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
          setKnowledgeUploadComplete(false, false);
        }
      }
      async function watchKnowledgeIngestion(sourceId, name, resultBox) {
        const eventUrl = appendSession(
          `${apiBase}/knowledge-sources/${encodeURIComponent(sourceId)}/ingestion-events`
        );
        function ingestionProgress(status) {
          if (status.status === "active") {
            return {percent: 100, step: "index", titleKey: "indexingComplete"};
          }
          if (status.status === "failed") {
            return {percent: 90, step: "index", titleKey: "ingestionFailed"};
          }
          const phase = String(status.phase || "").toLowerCase();
          if (phase === "extract") {
            return {percent: 45, step: "extract", titleKey: "extractingKnowledgeSource"};
          }
          if (phase === "embed") {
            return {percent: 70, step: "embed", titleKey: "embeddingKnowledgeSource"};
          }
          if (phase === "index") {
            return {percent: 90, step: "index", titleKey: "indexingKnowledgeSource"};
          }
          const reported = Number(status.progress || 0);
          if (reported >= 90) {
            return {percent: 90, step: "index", titleKey: "indexingKnowledgeSource"};
          }
          if (reported >= 70) {
            return {percent: 70, step: "embed", titleKey: "embeddingKnowledgeSource"};
          }
          if (reported >= 10) {
            return {percent: 45, step: "extract", titleKey: "extractingKnowledgeSource"};
          }
          return {percent: 30, step: "extract", titleKey: "uploadCompleteQueued"};
        }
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
                if (status.status === "processing" || status.status === "pending") {
                  const stage = ingestionProgress(status);
                  const displayedPercent = updateKnowledgeUploadProgress(
                    stage.percent,
                    stage.step,
                    t(stage.titleKey)
                  );
                  resultBox.textContent = t("knowledgeSourceProgress", {
                    name,
                    status: humanize(status.status),
                    progress: compactNumber(displayedPercent),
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
            const stage = ingestionProgress(eventResult);
            updateKnowledgeUploadProgress(
              stage.percent,
              stage.step,
              t(stage.titleKey)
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
              const stage = ingestionProgress(status);
              updateKnowledgeUploadProgress(
                stage.percent,
                stage.step,
                t(stage.titleKey)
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
            const stage = ingestionProgress({
              status: status.status,
              progress: status.work_run?.progress,
            });
            const displayedPercent = updateKnowledgeUploadProgress(
              stage.percent,
              stage.step,
              t(stage.titleKey)
            );
            resultBox.textContent = t("knowledgeSourceProgress", {
              name,
              status: humanize(status.status),
              progress: compactNumber(displayedPercent),
            });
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
        submit.innerHTML = render("button-content", {
          spinner: true,
          label: t("importing"),
        });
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
          submit.innerHTML = render("button-content", {
            icon: "bi-upload",
            label: t("startImport"),
          });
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
        $("list-view").classList.toggle("business-kpi-list", state.view === "metrics");
        $("list-state").classList.remove("d-none");
        $("list-table-wrap").classList.add("d-none");
        $("list-pagination").classList.add("d-none");
        $("list-state").innerHTML = render("loading-state", {
          message: t("loadingModule", {module: title.toLocaleLowerCase(locale())}),
        });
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
          $("list-head").innerHTML = render("list-head", {
            columns: config.columns.map(([key,labelKey]) => ({
              icon: columnIcon(key),
              label: t(labelKey),
            })),
            actionLabel: state.view === "knowledge-sources" ? t("actions") : "",
            openLabel: t("open"),
          });
          $("list-body").innerHTML = render("list-body", {
            columnCount: config.columns.length + 1,
            emptyLabel: t("noRecords"),
            records: result.items.map((record,index) => ({
              index,
              rowClass: state.view === "units" ? "unit-inventory-row" : "",
              ariaLabel: t("viewRecord", {
                record: record.name || record.legal_name || record.metric_code || t("record"),
              }),
              cells: config.columns.map(([key],columnIndex) => {
                let displayValue = record[key];
                if (state.view === "work-runs" && key === "source_file_name") {
                  displayValue = record.source_file_name
                    || (record.work_type === "knowledge_ingestion" ? "—" : humanize(record.work_type));
                }
                const cell = state.view === "units"
                  ? unitCellValue(key, displayValue, record)
                  : cellValue(key, displayValue);
                return {
                  className: `truncate-cell unit-column-${key.replaceAll("_", "-")} ${columnIndex === 0 ? "record-identity-cell" : ""}`,
                  title: displayValue,
                  content: columnIndex === 0
                    ? recordIdentity(config, record, displayValue, index)
                    : cell,
                };
              }),
            })),
          });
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
          $("list-state").innerHTML = render("alert", {
            className: "alert-danger d-inline-block",
            icon: "bi-exclamation-circle",
            message: error.message,
          });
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
        $("customer-profiles-state").innerHTML = render("loading-state", {
          message: t("loadingCustomerProfilesDirectory"),
        });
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
          $("customer-profiles-body").innerHTML = render("customer-profile-rows", {
            emptyLabel: t("noProfilesMatch"),
            profiles: data.items.map(profile => ({
              id: profile.cdp_profile_id,
              initials: profileInitials(profile.full_name, profile.cdp_profile_id),
              name: profile.full_name || t("anonymousCustomer"),
              kind: profile.profile_kind,
              kindIcon: profileKindIcon(profile.profile_kind),
              kindLabel: humanize(profile.profile_kind),
              email: profile.email || "—",
              phone: profile.phone || profile.preferred_language || "—",
              project: profile.project_name || "—",
              lastActivity: formatDate(profile.last_activity_at),
              surveyCount: compactNumber(profile.survey_count || 0),
              surveysLabel: t("surveys").toLocaleLowerCase(locale()),
              questionCount: compactNumber(profile.question_count || 0),
              questionsLabel: t("questions").toLocaleLowerCase(locale()),
              statusChip: chip(profile.profile_status),
              ariaLabel: t("viewProfile", {name: profile.full_name || profile.cdp_profile_id}),
            })),
          });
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
          $("customer-profiles-state").innerHTML = render("alert", {
            className: "alert-danger d-inline-block",
            icon: "bi-exclamation-circle",
            message: error.message,
          });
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
        $("customer-profile-modal-body").innerHTML = render("customer-profile-detail", {
          initials: profileInitials(name, profile.cdp_profile_id),
          name,
          statusChip: chip(profile.profile_status),
          kind: profile.profile_kind,
          kindIcon: profileKindIcon(profile.profile_kind),
          kindLabel: humanize(profile.profile_kind),
          project: profile.project_name || t("noLinkedProject"),
          basicInformationLabel: t("basicInformation"),
          basicInformation: [
            detailItem(t("email"), profile.email, "bi-envelope"),
            detailItem(t("phone"), profile.phone, "bi-telephone"),
            detailItem(t("country"), profile.country, "bi-globe2"),
            detailItem(t("age"), profile.age, "bi-calendar3"),
            detailItem(t("gender"), profile.gender, "bi-gender-ambiguous"),
            detailItem(t("language"), profile.preferred_language, "bi-translate"),
            detailItem(t("classification"), humanize(profile.data_classification), "bi-shield-lock"),
            detailItem(t("lastContact"), formatDate(profile.last_contact_at), "bi-clock"),
          ].join(""),
          profileContextLabel: t("profileContext"),
          metadata: renderStructuredData(Object.fromEntries(
            Object.entries(metadata).filter(([key]) =>
              !["synthetic", "survey_id", "survey_response_id"].includes(key)
            )
          )),
          recentActivityLabel: t("recentActivity"),
          activityCount: compactNumber(recentActivity.length),
          noActivityLabel: t("noRecentProfileActivity"),
          viewSurveyResponseLabel: t("viewSurveyResponse"),
          activities: recentActivity.map(activity => ({
            eventType: activity.event_type,
            icon: profileActivityIcon(activity.event_type),
            label: profileActivityLabel(activity.event_type),
            occurredAt: activity.occurred_at,
            date: formatDate(activity.occurred_at),
            title: activity.title || "—",
            description: activity.description || "",
            surveyLink: activity.event_type === "survey"
              && activity.metadata?.survey_id
              && activity.metadata?.response_id,
            surveyId: activity.metadata?.survey_id,
            responseId: activity.metadata?.response_id,
          })),
        });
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
        $("customer-profile-modal-body").innerHTML = render("customer-profile-edit-form", {
          initials: profileInitials(profile.full_name, profile.cdp_profile_id),
          title,
          subtitle: isEdit ? profile.cdp_profile_id : t("requiredFieldsHint"),
          fields: fields.map(field =>
                renderRecordFormField(
                  "customer-profiles",
                  field,
                  profile[field[0]],
                  {},
                  "customer-profile"
                )
              ).join(""),
        });
        $("customer-profile-edit").classList.add("d-none");
        $("customer-profile-delete").classList.add("d-none");
        $("customer-profile-cancel-edit").classList.remove("d-none");
        $("customer-profile-save-edit").classList.remove("d-none");
        $("customer-profile-save-edit").innerHTML = render("button-content", {
          icon: "bi-check2",
          label: t(isEdit ? "saveChanges" : "createProfile"),
          span: true,
        });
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
        saveButton.innerHTML = render("button-content", {
          spinner: true,
          label: t("saving"),
        });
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
          saveButton.innerHTML = render("button-content", {
            icon: "bi-check2",
            label: t("saveChanges"),
            span: true,
          });
        }
      }

      async function openCustomerProfile(cdpProfileId) {
        state.customerProfiles.selectedId = cdpProfileId;
        const modal = bootstrap.Modal.getOrCreateInstance($("customer-profile-modal"));
        $("customer-profile-edit").classList.add("d-none");
        $("customer-profile-delete").classList.add("d-none");
        $("customer-profile-cancel-edit").classList.add("d-none");
        $("customer-profile-save-edit").classList.add("d-none");
        $("customer-profile-modal-body").innerHTML = render("loading-state", {
          message: t("loadingProfileDetails"),
        });
        modal.show();
        try {
          const data = await api(
            `${apiBase}/customer-profiles/${encodeURIComponent(cdpProfileId)}`
          );
          renderCustomerProfileDetail(data);
        } catch (error) {
          $("customer-profile-modal-body").innerHTML = render("danger-inline", {
            message: error.message,
          });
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
        submit.innerHTML = render("button-content", {
          spinner: true,
          label: t("deleting"),
        });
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
          submit.innerHTML = render("button-content", {
            icon: "bi-trash3",
            label: t("deletePermanently"),
            span: true,
          });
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
          return render("text-secondary", {text: "—"});
        }
        if (Array.isArray(value)) {
          return render("insight-list", {
            items: value.map(item => ({
              content: typeof item === "object"
                ? renderStructuredData(item)
                : window.Handlebars.Utils.escapeExpression(structuredValue(item)),
            })),
          });
        }
        if (typeof value !== "object") return escapeHtml(structuredValue(value));
        return render("structured-data", {
          items: Object.entries(value).map(([key, item]) => ({
            icon: structuredIcon(key),
            label: humanize(key),
            value: structuredValue(item, key),
          })),
        });
      }

      function responsibleTeamLabel(value) {
        if (!value) return t("notSet");
        const enLabels = {
          "CEO / Executive": "CEO / Executive",
          "Business Director": "Business Director",
          "Sales": "Sales",
          "Finance": "Finance",
          "Khối Tài chính": "Finance Team",
          "Legal & Compliance": "Legal & Compliance",
          "Pháp chế": "Legal",
          "Pháp chế & Tuân thủ": "Legal & Compliance",
          "Khối Kinh doanh": "Sales Team",
          "IT & Security": "IT & Security",
          "Marketing": "Marketing",
          "Executive Office": "Executive Office",
          "Project Management": "Project Management",
          "Operations": "Operations",
          "Accounting": "Accounting",
          "HR": "Human Resources",
        };
        const viLabels = {
          "CEO / Executive": "Ban điều hành",
          "Business Director": "Giám đốc kinh doanh",
          "Sales": "Kinh doanh",
          "Finance": "Tài chính",
          "Khối Tài chính": "Khối Tài chính",
          "Legal & Compliance": "Pháp chế & Tuân thủ",
          "Pháp chế": "Pháp chế",
          "Pháp chế & Tuân thủ": "Pháp chế & Tuân thủ",
          "Khối Kinh doanh": "Khối Kinh doanh",
          "IT & Security": "Công nghệ & An ninh",
          "Marketing": "Tiếp thị",
          "Executive Office": "Văn phòng điều hành",
          "Project Management": "Quản lý dự án",
          "Operations": "Vận hành",
          "Accounting": "Kế toán",
          "HR": "Nhân sự",
        };
        return state.language === "vi"
          ? (viLabels[value] || value)
          : (enLabels[value] || value);
      }

      function detailItem(label, value, icon = "bi-info-circle", responsibleTeam = false, ownerSubject = false) {
        return render("detail-item", {
          icon,
          label,
          value: value ?? "—",
          responsibleTeam,
          ownerSubject,
        });
      }

      function renderKnowledgeMetadata(metadata) {
        if (!metadata || typeof metadata !== "object" || !Object.keys(metadata).length) {
          return render("metadata-empty", {message: t("noMetadata")});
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
          ? render("knowledge-metadata-card", {
              icon: "bi-file-earmark-text",
              kicker: t("documentMetadata"),
              title: t("documentMetadataSummary"),
              fields: [
                detailItem(t("fileName"), documentMetadata.file_name, "bi-file-earmark-arrow-down"),
                detailItem(t("size"), documentMetadata.byte_size != null ? compactFileSize(Number(documentMetadata.byte_size)) : "—", "bi-device-hdd"),
                detailItem(t("fileType"), documentMetadata.file_extension ? String(documentMetadata.file_extension).toUpperCase() : "—", "bi-file-earmark"),
                detailItem(t("mimeType"), documentMetadata.mime_type, "bi-code-square"),
                detailItem(t("extractedCharacters"), documentMetadata.extracted_characters != null ? compactNumber(documentMetadata.extracted_characters) : "—", "bi-textarea-t"),
                detailItem(t("knowledgeSections"), documentMetadata.chunk_count != null ? compactNumber(documentMetadata.chunk_count) : "—", "bi-columns-gap"),
              ].join(""),
              technical: [
                renderKnowledgeMetadataTechnical("checksum", documentMetadata.checksum_sha256, "fingerprint"),
                renderKnowledgeMetadataTechnical("stagedPath", documentMetadata.staged_path, "folder2"),
              ].join(""),
            })
          : "";

        const embeddingCard = hasEmbeddingMetadata
          ? render("knowledge-metadata-card", {
              iconClass: "embedding",
              icon: "bi-stars",
              kicker: t("embeddingConfiguration"),
              title: t("embeddingMetadataSummary"),
              fields: [
                detailItem(t("embeddingProvider"), embeddingMetadata.provider, "bi-cloud"),
                detailItem(t("embeddingModel"), embeddingMetadata.model, "bi-diagram-3"),
                detailItem(t("embeddingDimensions"), embeddingMetadata.dimensions != null ? compactNumber(embeddingMetadata.dimensions) : "—", "bi-rulers"),
              ].join(""),
            })
          : "";

        const additionalCard = Object.keys(additionalMetadata).length
          ? render("knowledge-metadata-card", {
              wideClass: "knowledge-metadata-card-wide",
              iconClass: "neutral",
              icon: "bi-braces",
              kicker: t("additionalMetadata"),
              title: `${compactNumber(Object.keys(additionalMetadata).length)} ${t("fields")}`,
              body: renderStructuredData(additionalMetadata),
            })
          : "";

        return documentCard || embeddingCard || additionalCard
          ? render("knowledge-metadata-layout", {
              cards: documentCard + embeddingCard + additionalCard,
            })
          : render("metadata-empty", {message: t("noMetadata")});
      }

      function renderKnowledgeMetadataTechnical(key, value, icon) {
        if (!value) return "";
        const displayValue = key === "stagedPath"
          ? String(value).split(/[\\\\/]/).filter(Boolean).pop() || String(value)
          : String(value).length > 32
            ? `${String(value).slice(0, 16)}…${String(value).slice(-12)}`
            : String(value);
        const labelKey = key === "checksum" ? "checksum" : "stagedPath";
        return render("knowledge-metadata-technical", {
          icon: `bi-${icon}`,
          label: t(labelKey),
          value: String(value),
          displayValue,
          copyLabel: t("copyValue"),
        });
      }

      function detailSection(title, icon, content, columns = "") {
        return render("detail-section", {columns, icon, title, content});
      }

      function renderExecutiveBrief(data) {
        if (!data.brief) {
          return render("executive-empty", {
            icon: "bi-journal-richtext",
            title: t("executiveBrief"),
            message: t("noExecutiveBrief"),
          });
        }
        const brief = data.brief;
        const content = brief.content || {};
        state.executiveBriefData = data;
        state.executiveActions = data.actions || [];
        const canManageActions =
          effectivePermissions()["executive-brief"]?.manage === true;
        const filteredActions = state.executiveActions.filter(action => {
          if (state.managementActionFilter === "all") return true;
          if (state.managementActionFilter === "open") {
            return ["open", "assigned"].includes(action.status);
          }
          return action.status === state.managementActionFilter;
        });
        const filterLabels = {
          all: t("actionFilterAll"),
          open: t("actionFilterOpen"),
          in_progress: t("actionFilterInProgress"),
          resolved: t("actionFilterResolved"),
          cancelled: t("actionFilterCancelled"),
          blocked: t("actionFilterBlocked"),
        };
        const filterStatuses = ["all", "open", "in_progress", "blocked", "resolved", "cancelled"];
        const actionToolbar = render("executive-action-toolbar", {
          label: t("managementActions"),
          filteredCount: compactNumber(filteredActions.length),
          totalCount: compactNumber(state.executiveActions.length),
          filters: filterStatuses.map(filter => ({
            value: filter,
            label: filterLabels[filter],
            active: state.managementActionFilter === filter,
          })),
        });
        const actionRows = render("executive-actions", {
          noActionsLabel: t("noManagementActions"),
          actions: filteredActions.map(action => ({
            id: action.id,
            status: action.status,
            statusOpen: ["open", "assigned"].includes(action.status),
            statusAssigned: action.status === "assigned",
            statusInProgress: action.status === "in_progress",
            statusBlocked: action.status === "blocked",
            statusResolved: ["resolved", "cancelled"].includes(action.status),
            canManage: canManageActions,
            title: action.title,
            statusChip: chip(action.status, null),
            description: action.description || "—",
            resolution: action.resolution || "",
            ownerLabel: t("ownerUnit"),
            owner: action.owner_unit
              ? responsibleTeamLabel(action.owner_unit)
              : ownerSubjectLabel(action.owner_subject),
            priorityLabel: t("priority"),
            priority: humanize(action.priority),
            dueLabel: t("due"),
            due: formatDate(action.due_at),
            overdue: action.status !== "resolved"
              && action.status !== "cancelled"
              && action.due_at
              && new Date(action.due_at).getTime() < Date.now(),
            startLabel: t("startAction"),
            assignLabel: t("assignAction"),
            blockLabel: t("blockAction"),
            resolveLabel: t("resolveAction"),
            cancelLabel: t("cancelAction"),
            editLabel: t("editAction"),
          })),
        });
        return render("executive-brief", {
          latestLabel: t("latestBrief"),
          title: brief.title,
          asOfLabel: t("asOf"),
          date: formatDate(brief.generated_at || brief.created_at),
          statusChip: chip(brief.status, null),
          headline: content.headline,
          actionsLabel: t("managementActions"),
          actionToolbar,
          actions: actionRows,
          insightSections: [
            ["materialChanges", "bi-graph-up-arrow", "material"],
            ["keyRisks", "bi-exclamation-triangle", "risk"],
            ["decisionsRequired", "bi-check2-square", "list"]
          ].map(([titleKey, icon, kind]) => ({
            title: t(titleKey),
            icon,
            kind,
            actionable: kind !== "material",
            actionLabel: kind === "risk" ? t("createRiskAction") : t("createDecisionAction"),
            canManage: canManageActions,
            content: renderExecutiveInsights(
              titleKey === "materialChanges" ? content.material_changes
                : titleKey === "keyRisks" ? content.risks
                : content.decisions_required,
              kind
            ),
          })),
        });
      }

      function renderExecutiveInsights(items, kind) {
        if (!Array.isArray(items) || !items.length) {
          return render("text-secondary", {text: "—"});
        }
        if (kind === "list") {
          return render("executive-insight-list", {
            items: items.map(text => ({text})),
          });
        }
        return render("executive-insight-cards", {
          items: items.map(item => {
          const isRisk = kind === "risk";
          const metricFormatter = (value) => {
            if (value == null) return t("missingValue");
            if (Math.abs(Number(value)) >= 1_000_000) return formatMoney(value, "VND");
            if (String(item.title || "").includes("%")) return `${formatDecimal(value)}%`;
            return compactNumber(value);
          };
          return {
            risk: isRisk,
            icon: isRisk ? "bi-shield-exclamation" : "bi-graph-up-arrow",
            title: item.title,
            severityChip: chip(item.severity),
            ownerLabel: t("ownerUnit"),
            owner: item.owner || "—",
            actualLabel: t("actualValue"),
            actual: metricFormatter(item.value),
            targetLabel: t("targetValue"),
            target: metricFormatter(item.target),
            varianceClass: Number(item.variance) >= 0 ? "text-bg-success" : "text-bg-danger",
            variancePrefix: Number(item.variance) >= 0 ? "+" : "",
            variance: metricFormatter(item.variance),
          };
        }),
        });
      }

      function renderInvestmentPipeline(data) {
        if (!data.opportunities.length) {
          return render("executive-empty", {
            icon: "bi-funnel",
            message: t("noOpportunities"),
          });
        }
        return render("investment-pipeline", {
          title: t("opportunityPipeline"),
          description: t("investmentPipelineDescription"),
          opportunityLabel: t("opportunity"),
          legalEntityLabel: t("legalEntity"),
          lifecycleLabel: t("lifecycle"),
          verificationLabel: t("verification"),
          askingPriceLabel: t("askingPrice"),
          ownerUnitLabel: t("ownerUnit"),
          scenariosLabel: t("scenarios"),
          reportsLabel: t("reports"),
          openLabel: t("open"),
          viewAnalysisLabel: t("viewAnalysis"),
          opportunities: data.opportunities.map(opportunity => ({
            id: opportunity.id,
            name: opportunity.name,
            code: opportunity.opportunity_code,
            legalEntity: opportunity.legal_entity_code,
            statusChip: chip(opportunity.status),
            verificationChip: chip(opportunity.verification_status),
            askingPrice: formatMoney(opportunity.asking_price, opportunity.currency),
            ownerUnit: responsibleTeamLabel(opportunity.owner_unit),
            scenarioCount: compactNumber(opportunity.scenario_count),
            reportCount: compactNumber(opportunity.report_count),
          })),
        });
      }

      async function openOpportunityAnalysis(opportunityId) {
        try {
          $("record-modal").classList.remove("real-estate-record-modal");
          $("record-modal").classList.add("opportunity-analysis-modal");
          const detail = await api(`${apiBase}/executive/investment-pipeline/${opportunityId}`);
          const opportunity = detail.opportunity;
          $("record-modal-title").textContent = opportunity.name;
          $("record-modal-subtitle").textContent = `${t("opportunityDetails")} · ${opportunity.opportunity_code}`;
          $("record-modal-body").innerHTML = render("opportunity-detail", {
            statusChips: chip(opportunity.status) + chip(opportunity.verification_status),
            address: opportunity.address,
            details: [
              detailItem(t("askingPrice"), formatMoney(opportunity.asking_price, opportunity.currency), "bi-cash-coin"),
              detailItem(t("landArea"), formatArea(opportunity.land_area_m2), "bi-bounding-box"),
              detailItem(t("legalEntity"), opportunity.legal_entity_code, "bi-buildings"),
              detailItem(t("ownerUnit"), responsibleTeamLabel(opportunity.owner_unit), "bi-people", true),
            ].join(""),
            scenariosLabel: t("scenarios"),
            reportsLabel: t("reports"),
            mapLabel: t("map"),
            map: renderOpportunityMap(opportunity),
            scenarioCount: detail.scenarios.length,
            reportCount: detail.reports.length,
            noScenariosLabel: t("noScenarios"),
            noReportsLabel: t("noReports"),
            scenarios: detail.scenarios.map(scenario => ({
              code: scenario.scenario_code,
              version: compactNumber(scenario.version),
              tone: scenario.scenario_code === "downside"
                ? "danger"
                : scenario.scenario_code === "upside"
                  ? "success"
                  : "primary",
              scenarioIcon: scenario.scenario_code === "downside"
                ? "bi-arrow-down-circle"
                : scenario.scenario_code === "upside"
                  ? "bi-arrow-up-circle"
                  : "bi-bullseye",
              statusChip: chip(scenario.status),
              calculationLabel: t("calculationVersion"),
              calculationVersion: scenario.calculation_version,
              currencyLabel: t("currency"),
              currency: scenario.currency,
              calculatedLabel: t("calculatedAt"),
              calculatedAt: formatDate(scenario.calculated_at),
              assumptionsLabel: t("assumptions"),
              assumptions: renderStructuredData(scenario.assumptions),
              resultsLabel: t("results"),
              results: renderStructuredData(scenario.results),
            })),
            reports: detail.reports.map(report => ({
              title: report.title,
              version: compactNumber(report.version),
              statusChip: chip(report.status),
              calculatedLabel: t("calculatedAt"),
              generatedAt: formatDate(report.generated_at),
              reviewerLabel: t("reviewer"),
              reviewer: report.reviewed_by || report.approved_by || report.submitted_by || "—",
              qualitySummaryLabel: t("qualitySummary"),
              qualitySummary: renderStructuredData(report.quality_summary),
              sourceSnapshotLabel: t("sourceSnapshot"),
              sourceSnapshot: renderStructuredData(report.source_snapshot),
              citationsLabel: t("citations"),
              citations: (report.citation_ids || []).map((citation, index) => ({
                sourceEvidenceLabel: t("sourceEvidence"),
                number: index + 1,
                value: citation,
              })),
            })),
          });
          $("record-modal-actions").innerHTML = render("modal-close-button", {
            label: t("close"),
          });
          bootstrap.Modal.getOrCreateInstance($("record-modal")).show();
        } catch (error) {
          toast(error.message, "danger");
        }
      }

      function renderProjectPerformance(data) {
        if (!data.projects.length) {
          return render("executive-empty", {
            icon: "bi-building",
            message: t("noProjects"),
          });
        }
        const projectStats = data.projects.map(project => {
          const inventory = project.inventory_summary || {};
          const total = Object.values(inventory).reduce(
            (sum, value) => sum + (finiteNumber(value) ?? 0),
            0
          );
          const available = finiteNumber(inventory.available) ?? 0;
          const reserved = ["reserved", "booking"].reduce(
            (sum, status) => sum + (finiteNumber(inventory[status]) ?? 0),
            0
          );
          const contracted = finiteNumber(inventory.contracted) ?? 0;
          const sold = finiteNumber(inventory.sold) ?? 0;
          const hold = finiteNumber(inventory.hold) ?? 0;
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
          const actual = finiteNumber(metric.value);
          const target = finiteNumber(metric.target_value);
          if (actual == null || target == null) return "neutral";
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
        const actionCandidates = [
          selectedStats.available > 0 && selectedStats.sellThrough < 25
            ? {
                text: t("performanceActionAvailability", {
                  count: compactNumber(selectedStats.available)
                }),
                action: "units",
                status: "available",
                buttonLabel: t("actionReviewUnits"),
                icon: "bi-megaphone",
              }
            : null,
          selectedStats.hold > 0
            ? {
                text: t("performanceActionHold", {
                  count: compactNumber(selectedStats.hold)
                }),
                action: "units",
                status: "hold",
                buttonLabel: t("actionReviewUnits"),
                icon: "bi-pause-circle",
              }
            : null,
          selectedStats.reserved > 0
            ? {
                text: t("performanceActionReserved", {
                  count: compactNumber(selectedStats.reserved)
                }),
                action: "units",
                status: "reserved",
                buttonLabel: t("actionFollowUp"),
                icon: "bi-bookmark-check",
              }
            : null,
          selectedStats.contracted > 0
            ? {
                text: t("performanceActionContracted", {
                  count: compactNumber(selectedStats.contracted)
                }),
                action: "units",
                status: "contracted",
                buttonLabel: t("actionReviewContracts"),
                icon: "bi-file-earmark-check",
              }
            : null,
          selectedStats.sold > 0
            ? {
                text: t("performanceActionSold", {
                  count: compactNumber(selectedStats.sold)
                }),
                action: "units",
                status: "sold",
                buttonLabel: t("actionViewSold"),
                icon: "bi-key",
              }
            : null,
          qualityIssueCount > 0
            ? {
                text: t("performanceActionQuality", {
                  count: compactNumber(qualityIssueCount)
                }),
                action: "metrics",
                buttonLabel: t("actionOpenKpis"),
                icon: "bi-clipboard-data",
              }
            : null,
          selectedStats.sellThrough < 50
            ? {
                text: t("performanceActionSellThrough", {
                  rate: formatDecimal(selectedStats.sellThrough, 1)
                }),
                action: "project-profiles",
                buttonLabel: t("actionViewProfiles"),
                icon: "bi-people",
              }
            : null,
          (selected.customer_profile_count || 0) > 0
            ? {
                text: t("performanceActionProfiles", {
                  count: compactNumber(selected.customer_profile_count)
                }),
                action: "project-profiles",
                buttonLabel: t("actionViewProfiles"),
                icon: "bi-person-lines-fill",
              }
            : null,
          {
            text: t("performanceActionProject"),
            action: "projects",
            buttonLabel: t("actionOpenRecords"),
            icon: "bi-buildings",
          },
          {
            text: t("performanceActionOpportunities"),
            action: "opportunities",
            buttonLabel: t("actionOpen"),
            icon: "bi-bullseye",
          },
        ].filter(Boolean).slice(0, 10);
        return render("project-performance", {
          summary: [
            ["bi-buildings", compactNumber(portfolio.projects), t("activeProjects")],
            ["bi-houses", compactNumber(portfolio.total), t("totalUnits")],
            ["bi-house-check", compactNumber(portfolio.available), t("availableForSale")],
            ["bi-pencil-square", compactNumber(portfolio.committed), t("salesPipelineUnits")],
            ["bi-graph-up-arrow", `${formatDecimal(portfolio.sellThrough, 1)}%`, t("sellThroughRate")],
          ].map(([icon,value,label]) => ({icon,value,label})),
          city: selected.city || t("projectPortfolio"),
          projectName: selected.name,
          projectCode: selected.project_code,
          snapshot: t("performanceSnapshot", {date: formatDate(data.as_of)}),
          statusChip: chip(selected.status),
          projectId: selected.id,
          viewProfilesLabel: t("viewCustomerProfiles"),
          profileCount: compactNumber(selected.customer_profile_count || 0),
          selectProjectLabel: t("selectProject"),
          projectOptions: projectStats.map(item => ({
            id: item.project.id,
            name: item.project.name,
            selected: String(item.project.id) === state.performanceProjectId,
          })),
          sellThroughRaw: selectedStats.sellThrough.toFixed(1),
          sellThrough: `${formatDecimal(selectedStats.sellThrough, 1)}%`,
          soldUnitsLabel: t("soldUnits"),
          inventoryPositionLabel: t("salesInventoryPosition"),
          totalUnits: compactNumber(selectedStats.total),
          unitsLabel: t("units"),
          commitmentClass: selectedStats.commitmentRate >= 50 ? "text-bg-success" : "text-bg-warning",
          commitmentRate: `${formatDecimal(selectedStats.commitmentRate, 1)}%`,
          committedLabel: t("committed"),
          inventorySummaryLabel: t("inventorySummary"),
          inventorySegments: inventoryRows.filter(([,count]) => count > 0).map(([status,count]) => ({
            status,
            width: selectedStats.total ? count / selectedStats.total * 100 : 0,
            title: `${t(status)}: ${compactNumber(count)}`,
          })),
          inventoryLegend: inventoryRows.map(([status,count]) => ({
            status,
            label: t(status),
            count: compactNumber(count),
          })),
          noMetricsLabel: t("noProjectKpis"),
          metrics: (selected.metrics || []).map(metric => {
            const actual = finiteNumber(metric.value);
            const target = finiteNumber(metric.target_value);
            const variance = actual == null || target == null
              ? null
              : actual - target;
            return {
              tone: performanceTone(metric),
              name: metricName(metric),
              qualityChip: chip(metric.quality_status || metric.data_status),
              value: formatMetricValue(metric),
              targetLabel: t("targetValue"),
              target: formatMetricValue(metric, "target_value"),
              hasVariance: variance != null && Number.isFinite(variance),
              varianceIcon: (variance ?? 0) >= 0 ? "bi-arrow-up-right" : "bi-arrow-down-right",
              variance: formatDecimal(
                Number.isFinite(variance) ? Math.abs(variance) : null,
                1
              ),
              date: formatDate(metric.as_of),
              source: metric.source_system || "—",
            };
          }),
          salesFocusLabel: t("salesFocus"),
          priorityActionsLabel: t("priorityActions"),
          actions: actionCandidates,
          noActionsLabel: t("performanceNoActions"),
          salesFunnelLabel: t("projectSalesFunnel"),
          funnelTotal: `${compactNumber(selectedStats.total)} ${t("units")}`,
          funnelTotalValue: selectedStats.total,
          funnelUnit: t("units"),
          funnelChartAria: `${selected.name}: ${t("projectSalesFunnel")}`,
          classifiedLabel: t("classifiedUnitsLabel"),
          classifiedUnits: t("classifiedUnits", {
            classified: compactNumber(
              selectedStats.available
              + selectedStats.reserved
              + selectedStats.contracted
              + selectedStats.sold
            ),
            total: compactNumber(selectedStats.total),
            units: t("units"),
          }),
          funnel: [
            ["available", selectedStats.available, "bi-house-door", "#3478e5"],
            ["reserved", selectedStats.reserved, "bi-bookmark-check", "#7185e8"],
            ["contracted", selectedStats.contracted, "bi-file-earmark-check", "#9675e8"],
            ["sold", selectedStats.sold, "bi-key", "#12a995"],
          ].map(([status,count,icon,color]) => ({
            status,
            icon,
            color,
            label: t(status),
            value: count,
            count: compactNumber(count),
            percentage: selectedStats.total ? formatDecimal(count / selectedStats.total * 100, 1) : "0",
          })),
          rankingLabel: t("portfolioSalesRanking"),
          rankingHint: t("portfolioSalesRankingHint"),
          projectCount: compactNumber(projectStats.length),
          projectsLabel: t("projects"),
          projectLabel: t("project"),
          totalUnitsLabel: t("totalUnits"),
          availableLabel: t("available"),
          pipelineLabel: t("salesPipelineUnits"),
          sellThroughRateLabel: t("sellThroughRate"),
          inventoryStatusLabel: t("inventoryStatus"),
          customerProfilesLabel: t("customerProfiles"),
          ranking: [...projectStats].sort((a,b) => b.sellThrough - a.sellThrough).map(item => ({
            rowClass: String(item.project.id) === state.performanceProjectId ? "is-selected" : "",
            id: item.project.id,
            name: item.project.name,
            city: item.project.city || "—",
            profileCount: compactNumber(item.project.customer_profile_count || 0),
            total: compactNumber(item.total),
            available: compactNumber(item.available),
            committed: compactNumber(item.committed),
            sellThrough: `${formatDecimal(item.sellThrough, 1)}%`,
            width: Math.min(item.sellThrough, 100),
            statusChip: chip(item.project.status),
          })),
        });
      }

      function bindProjectPerformanceActions() {
        window.LeoChartUtils?.renderSalesFunnel($("executive-content"));
        LeoAdminDom.all("[data-ring-progress]", $("executive-content")).forEach(element => {
          element.style.setProperty("--sell-through", `${element.dataset.ringProgress}%`);
        });
        LeoAdminDom.all("[data-width-progress]", $("executive-content")).forEach(element => {
          element.style.width = `${element.dataset.widthProgress}%`;
        });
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
        LeoAdminDom.all("[data-performance-action]").forEach(button => {
          button.addEventListener("click", () => {
            const action = button.dataset.performanceAction;
            if (action === "project-profiles") {
              openProjectProfiles(button.dataset.performanceProject);
              return;
            }
            const quickFilters = button.dataset.performanceStatus
              ? {inventory_status: button.dataset.performanceStatus}
              : {};
            showView(action, {quickFilters});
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
        stateElement.innerHTML = render("loading", {
          className: "text-primary",
          textClass: "mt-2",
          message: t("loadingCustomerProfiles"),
        });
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
          list.innerHTML = render("project-profile-cards", {
            emptyLabel: t("noCustomerProfiles"),
            profiles: data.items.map(profile => {
            const metadata = profile.metadata || {};
            const name = profile.full_name || t("anonymousCustomer");
            const initials = name.split(/\s+/).filter(Boolean).slice(-2).map(part => part[0]).join("").toUpperCase();
            const isCustomer = profile.profile_kind === "customer";
            const transaction = metadata.transaction || {};
            return {
              kind: profile.profile_kind,
              initials: initials || "—",
              name,
              kindIcon: isCustomer ? "bi-key-fill" : "bi-megaphone",
              kindLabel: isCustomer ? t("realCustomer") : t("digitalLead"),
              statusChip: chip(profile.profile_status),
              emailLabel: t("email"),
              email: profile.email || "—",
              phoneLabel: t("phone"),
              phone: profile.phone || "—",
              budgetLabel: t("budgetRange"),
              budget: formatBudgetRange(metadata.budget_min_vnd, metadata.budget_max_vnd),
              bedroomLabel: t("bedroomPreference"),
              bedrooms: metadata.preferred_bedrooms
                ? t("bedroomCount", {count: compactNumber(metadata.preferred_bedrooms)})
                : "—",
              transactionIcon: isCustomer ? "bi-receipt" : "bi-funnel",
              transactionLabel: isCustomer ? t("transaction") : t("leadStage"),
              transaction: isCustomer
                ? `${transaction.transaction_code || "—"} · ${formatMoney(transaction.amount_vnd)}`
                : humanize(metadata.lead_stage),
              footerIcon: isCustomer ? "bi-check2-circle" : "bi-broadcast",
              footer: isCustomer
                ? t("transactionVerified")
                : humanize(metadata.acquisition_channel || "—"),
              lastContact: profile.last_contact_at ? formatDate(profile.last_contact_at) : "—",
            };
          }),
          });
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
        if (finiteNumber(value) == null) return t("missingValue");
        if (metric.unit === "percent") return `${formatDecimal(value)}%`;
        if (metric.currency) return formatMoney(value, metric.currency);
        return `${formatDecimal(value)}${metric.unit && metric.unit !== "count" ? ` ${metric.unit}` : ""}`;
      }

      function bindExecutiveBriefActions(content) {
        LeoAdminDom.all("[data-create-management-action]", content).forEach(button => {
          button.addEventListener("click", () => openManagementActionModal(
            "create",
            button.dataset.createManagementAction
          ));
        });
        LeoAdminDom.all("[data-management-action-edit]", content).forEach(button => {
          button.addEventListener("click", () => {
            const action = state.executiveActions.find(item => item.id === button.dataset.managementActionEdit);
            if (action) openManagementActionModal("edit", action);
          });
        });
        LeoAdminDom.all("[data-management-action-status]", content).forEach(button => {
          button.addEventListener("click", () => changeManagementActionStatus(
            button.dataset.actionId,
            button.dataset.managementActionStatus
          ));
        });
        LeoAdminDom.all("[data-management-action-filter]", content).forEach(button => {
          button.addEventListener("click", () => setManagementActionFilter(
            button.dataset.managementActionFilter
          ));
        });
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
          if (state.view === "executive-brief") {
            content.innerHTML = renderExecutiveBrief(data);
            bindExecutiveBriefActions(content);
          }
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
          $("executive-loading").innerHTML = render("alert", {
            className: "alert-warning",
            icon: "bi-exclamation-circle",
            message: error.message,
          });
          showError(error.message);
        }
      }

      function showView(view, options = {}) {
        const requestedView = (
          moduleConfig[view]
          || executiveConfig[view]
          || ["overview", "enterprise-chat", "user-management", "role-permissions", "customer-profiles", "surveys"].includes(view)
        )
          ? view
          : "overview";
        state.view = requestedView;
        const accessAllowed = canAccessView(state.view);
        state.page = 1;
        state.filters = {};
        state.quickFilters = {...(options.quickFilters || {})};
        LeoAdminDom.all("[data-view]").forEach(button => {
          const active = button.dataset.view === state.view;
          button.classList.toggle("active", active);
          button.setAttribute("aria-selected", active ? "true" : "false");
          button.tabIndex = active ? 0 : -1;
        });
        LeoAdminDom.all("[data-view-link]").forEach(link => {
          const active = link.dataset.viewLink === state.view;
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
        $("role-permissions-view").classList.toggle(
          "d-none",
          !accessAllowed || state.view !== "role-permissions"
        );
        $("access-restricted-view").classList.toggle("d-none", accessAllowed);
        $("access-restricted-role").textContent = t("accessRestrictedRole", {role: state.role});
        $("linked-view").classList.toggle("d-none", !accessAllowed || state.view === "overview" || isList || isExecutive || isEnterpriseChat || isCustomerProfiles || isSurvey || ["user-management", "role-permissions"].includes(state.view));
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
          : state.view === "role-permissions"
            ? t("rolePermissions")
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
          : state.view === "role-permissions"
            ? t("rolePermissionsDescription")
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
        } else if (state.view === "role-permissions") {
          loadRolePermissions();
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
          loadExecutiveQuestions();
        } else if (!isEnterpriseChat) {
          $("linked-view-title").textContent = title;
          $("linked-view-description").textContent = t("linkedWorkspaceDescription");
        }
        setSidebarOpen(false);
      }

      function detailHero(record, icon, title, subtitle, badges = []) {
        const image = recordImage(record);
        return render("detail-hero", {
          imageClass: image ? "detail-hero-with-image" : "",
          image,
          icon,
          title,
          subtitle: subtitle || "",
          badges: badges.map(value => chip(value)).join(""),
        });
      }

      function detailTabs(tabs) {
        const tabId = `detail-${Math.random().toString(36).slice(2)}`;
        return render("detail-tabs", {
          tabs: tabs.map((tab,index) => ({
            ...tab,
            target: `${tabId}-${index}`,
            activeClass: index === 0 ? "active" : "",
            paneClass: index === 0 ? "show active" : "",
            selected: index === 0,
          })),
        });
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
        button.innerHTML = render("icon-content", {icon: "bi-check2"});
        toast(t("copied"));
        window.setTimeout(() => {
          button.innerHTML = render("icon-content", {icon: "bi-copy"});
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
            content: render("detail-grid", {items: [
              detailItem(t("registrationNumber"), record.registration_number, "bi-card-text"),
              detailItem(t("taxId"), record.tax_code, "bi-receipt"),
              detailItem(t("currency"), record.default_currency, "bi-cash-coin"),
              detailItem(t("timezone"), record.timezone, "bi-clock"),
              detailItem(t("country"), record.country, "bi-globe2"),
              detailItem(t("parent"), record.parent_legal_entity_code || "—", "bi-diagram-3"),
            ].join("")})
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
            content: render("detail-grid", {items: [
              detailItem(t("created"), formatDate(record.created_at), "bi-calendar-plus"),
              detailItem(t("updated"), formatDate(record.updated_at), "bi-calendar-check"),
            ].join("")})
          }
        ]);
      }

      function renderUnitImageGallery(record) {
        const images = recordImages(record);
        if (!images.length) return "";
        return render("unit-image-gallery", {
          galleryLabel: t("unitImageGallery"),
          visualsLabel: t("propertyVisuals"),
          countLabel: t("imageCount", {count: images.length}),
          mainImage: images[0],
          mainAlt: recordName(record),
          coverLabel: t("coverImage"),
          images: images.map((image,index) => ({
            image,
            activeClass: index === 0 ? "active" : "",
            ariaLabel: t("viewUnitImage", {number: index + 1}),
            alt: t("unitImageNumber", {number: index + 1}),
          })),
        });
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
          return render("legal-relationship-loading", {
            message: t("loadingRelationships"),
          });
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
        return render("legal-relationships", {
          parent: data.parent ? {id: data.parent.id, name: data.parent.legal_name} : null,
          parentEntityLabel: t("parentEntity"),
          selectedEntityLabel: t("selectedEntity"),
          entityName: data.entity.legal_name,
          subsidiaries: (data.subsidiaries || []).map(child => ({
            id: child.id,
            name: child.trading_name || child.legal_name,
          })),
          metrics: metricCards.map(([icon,label,value]) => ({
            icon,
            label: t(label),
            value: label === "investmentExposure"
              ? formatMoney(value)
              : compactNumber(value || 0),
          })),
          projectsLabel: t("projectsUnits"),
          projectCount: compactNumber(metrics.project_count || 0),
          noProjectsLabel: t("noProjects"),
          opportunitiesLabel: t("investmentOpportunities"),
          opportunityCount: compactNumber(metrics.opportunity_count || 0),
          noOpportunitiesLabel: t("noOpportunities"),
          projects: (data.projects || []).map(project => ({
            id: project.id,
            name: project.name,
            code: project.project_code,
            city: project.city || "—",
            inventory: `${compactNumber(project.available_units || 0)} / ${compactNumber(project.unit_count || 0)}`,
            availableInventoryLabel: t("availableInventory"),
          })),
          opportunities: (data.opportunities || []).map(opportunity => ({
            id: opportunity.id,
            name: opportunity.name,
            code: opportunity.opportunity_code,
            verification: humanize(opportunity.verification_status),
            askingPrice: formatMoney(opportunity.asking_price, opportunity.currency || "VND"),
            status: humanize(opportunity.status),
          })),
        });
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
            content: render("project-overview", {
              location: detailSection(t("location"), "bi-geo-alt", render("detail-grid", {items: [
                detailItem(t("address"), record.address, "bi-pin-map"),
                detailItem(t("district"), record.district, "bi-map"),
                detailItem(t("city"), record.city, "bi-buildings"),
                detailItem(t("region"), record.region_id, "bi-globe-asia-australia"),
              ].join("")})),
              ownership: detailSection(t("ownership"), "bi-shield-check", render("detail-grid", {items: [
                detailItem(t("legalEntity"), record.legal_entity_code, "bi-buildings"),
                detailItem(t("publishedAt"), formatDate(record.published_at), "bi-calendar-check"),
              ].join("")})),
              description: detailSection(
                t("description"),
                "bi-card-text",
                render("paragraph", {className: "mb-0", text: record.description || "—"})
              ),
            })
          },
          {
            label: t("attributes"),
            icon: "bi-sliders",
            content: renderStructuredData(attributesWithoutImage(record.attributes))
          },
          {
            label: t("sourceLineage"),
            icon: "bi-diagram-3",
            content: render("detail-grid", {items: [
              detailItem(t("source"), record.source_system, "bi-database"),
              detailItem(t("sourceRecord"), record.source_record_id, "bi-file-earmark-text"),
              detailItem(t("sourceUpdated"), formatDate(record.source_updated_at), "bi-arrow-clockwise"),
            ].join("")})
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
        ) + render("unit-detail-summary", {
          fields: [
            [t("askingPrice"), formatMoney(record.asking_price, record.currency || "VND"), "bi-cash-coin"],
            [t("landArea"), formatArea(record.land_area_m2), "bi-bounding-box"],
            [t("ownerUnit"), responsibleTeamLabel(record.owner_unit), "bi-people", true],
            [t("verification"), humanize(record.verification_status), "bi-patch-check"],
          ].map(([label, value, icon, responsibleTeam]) => ({
            label,
            value: value ?? "—",
            icon,
            responsibleTeam,
          })),
          gallery: "",
        }) + detailTabs([
          {
            label: t("investmentSnapshot"),
            icon: "bi-cash-stack",
            content: render("detail-grid", {items: [
              detailItem(t("askingPrice"), formatMoney(record.asking_price, record.currency), "bi-cash-coin"),
              detailItem(t("landArea"), formatArea(record.land_area_m2), "bi-bounding-box"),
              detailItem(t("ownerUnit"), responsibleTeamLabel(record.owner_unit), "bi-people", true),
              detailItem(t("owner"), ownerSubjectLabel(record.owner_subject), "bi-person-badge", false, true),
              detailItem(t("legalEntity"), record.legal_entity_code, "bi-buildings"),
              detailItem(t("linkedProject"), record.project_id ? t("linked") : "—", "bi-link-45deg"),
            ].join("")})
          },
          {
            label: t("map"),
            icon: "bi-map",
            content: renderOpportunityMap(record)
          },
          {
            label: t("verificationDetails"),
            icon: "bi-patch-check",
            content: renderStructuredData(record.attributes)
          },
          {
            label: t("sourceLineage"),
            icon: "bi-diagram-3",
            content: render("detail-grid", {items: [
              detailItem(t("source"), record.source_system, "bi-database"),
              detailItem(t("sourceRecord"), record.source_record_id, "bi-file-earmark-text"),
              detailItem(t("updated"), formatDate(record.updated_at), "bi-calendar-check"),
            ].join("")})
          }
        ]);
      }

      function renderMetricRelatedReports(reports = []) {
        return render("metric-related-reports", {
          kicker: t("metricReporting"),
          title: t("relatedReports"),
          count: compactNumber(reports.length),
          actualLabel: t("actualValue"),
          targetLabel: t("targetValue"),
          previousLabel: t("previousValue"),
          emptyLabel: t("noRelatedReports"),
          reports: reports.map(report => ({
            period: `${formatDateOnly(report.period_start)} – ${formatDateOnly(report.period_end)}`,
            asOf: `${t("asOf")} ${formatDate(report.as_of)}`,
            qualityChip: chip(report.quality_status),
            statusChip: chip(report.data_status),
            value: formatMetricValue(report.value, report.unit, report.currency),
            target: formatMetricValue(report.target_value, report.unit, report.currency),
            previous: formatMetricValue(report.previous_value, report.unit, report.currency),
            source: report.source_system || t("unknown"),
            version: compactNumber(report.snapshot_version || 1),
          })),
        });
      }

      function formatMetricValue(value, unit, currency) {
        if (value == null) return "—";
        if (unit === "VND" || ["VND", "USD"].includes(currency)) {
          return formatMoney(value, currency || unit);
        }
        if (unit === "percent") return `${formatDecimal(value)}%`;
        return compactNumber(value);
      }

      function renderMetricDetail(record) {
        const direction = record.direction ? humanize(record.direction) : "—";
        return detailHero(
          record,
          "bi-speedometer2",
          record.name || record.metric_code,
          [record.metric_code, humanize(record.category)].filter(Boolean).join(" · "),
          [record.status, direction]
        ) + detailTabs([
          {
            label: t("metricOverview"),
            icon: "bi-grid",
            content: render("detail-grid", {items: [
              detailItem(t("metricCode"), record.metric_code, "bi-upc-scan"),
              detailItem(t("category"), humanize(record.category), "bi-tag"),
              detailItem(t("unitLabel"), record.unit, "bi-rulers"),
              detailItem(t("direction"), direction, "bi-arrow-up-right"),
              detailItem(t("ownerUnit"), responsibleTeamLabel(record.owner_unit), "bi-people", true),
              detailItem(t("freshnessSla"), record.freshness_sla_minutes == null
                ? "—"
                : `${compactNumber(record.freshness_sla_minutes)} min`, "bi-clock-history"),
              detailItem(t("version"), compactNumber(record.version || 1), "bi-layers"),
              detailItem(t("updated"), formatDate(record.updated_at), "bi-calendar-check"),
            ].join("")}),
          },
          {
            label: t("aggregationRule"),
            icon: "bi-calculator",
            content: renderMetricAggregationDetail(record.aggregation_rule),
          },
          {
            label: t("dataSources"),
            icon: "bi-diagram-3",
            content: renderStructuredData({
              source_systems: record.source_systems || [],
              aggregation_rule: record.aggregation_rule || {},
            }),
          },
          {
            label: t("relatedReports"),
            icon: "bi-file-earmark-bar-graph",
            content: renderMetricRelatedReports(record.related_reports),
          },
        ]);
      }

      function renderMetricAggregationDetail(value) {
        const state = metricAggregationState(value);
        const rule = {
          ...state.extra,
          aggregation: state.aggregation,
          grain: state.grain,
          timezone: state.timezone,
          missing_is_zero: state.missing_is_zero,
        };
        const overview = render("detail-grid", {items: [
          detailItem(t("aggregationMethod"), metricAggregationMethodLabel(rule.aggregation), "bi-calculator"),
          detailItem(t("aggregationGrain"), state.grain.map(humanize).join(" + ") || "—", "bi-diagram-2"),
          detailItem(t("reportTimezone"), state.timezone, "bi-clock"),
          detailItem(
            t("missingDataAsZero"),
            state.missing_is_zero ? t("zero") : t("missingValue"),
            state.missing_is_zero ? "bi-toggle-on" : "bi-toggle-off"
          ),
        ].join("")});
        return Object.keys(state.extra).length
          ? overview + renderStructuredData(state.extra)
          : overview;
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
        const publicQr = (
          record.approval_status === "approved"
          && record.visibility_scope === "public"
          && record.status === "active"
          && record.qr_enabled !== false
          && record.public_slug
        ) ? (() => {
          const qrUrl = new URL(
            `/api/v1/public/knowledge/${encodeURIComponent(record.public_slug)}/qr.png`,
            window.location.origin
          );
          qrUrl.searchParams.set("tenant", document.body.dataset.tenantId);
          const publicUrl = new URL(
            `/knowledge/${encodeURIComponent(record.public_slug)}`,
            window.location.origin
          );
          publicUrl.searchParams.set("tenant", document.body.dataset.tenantId);
          return {
            qrUrl: qrUrl.toString(),
            url: publicUrl.toString(),
          };
        })() : null;
        const tabs = [
          {
            label: t("summary"),
            icon: "bi-card-text",
            content: render("knowledge-content-summary", {
              heading: t("knowledgeSummary"),
              summary: record.summary || t("knowledgeSummaryUnavailable"),
              emptyClass: record.summary ? "" : "is-empty",
              characterCount: record.summary
                ? t("summaryCharacterCount", {count: record.summary.length})
                : "",
              updated: formatDate(record.updated_at),
              updatedLabel: t("updated"),
            })
          },
          {
            label: t("governance"),
            icon: "bi-shield-check",
            content: render("detail-grid", {items: [
              detailItem(t("approval"), humanize(record.approval_status), "bi-patch-check"),
              detailItem(t("visibility"), humanize(record.visibility_scope), "bi-eye"),
              detailItem(t("ingestion"), humanize(record.status), "bi-arrow-repeat"),
              detailItem(t("ownerUnit"), responsibleTeamLabel(record.owner_unit), "bi-people", true),
              detailItem(t("approvedBy"), record.approved_by, "bi-person-check"),
              detailItem(t("approvedAt"), formatDate(record.approved_at), "bi-calendar-check"),
              detailItem(t("effectiveFrom"), formatDate(record.effective_from), "bi-calendar-event"),
              detailItem(t("effectiveUntil"), formatDate(record.effective_until), "bi-calendar-x"),
            ].join("")})
          },
          {
            label: t("sourceDetails"),
            icon: "bi-file-text",
            content: render("knowledge-source-details", {
              overview: t("sourceDetailsOverview"),
              hint: t("sourceDetailsOverviewHint"),
              items: [
                detailItem(t("contentVersion"), `v${record.content_version}`, "bi-clock-history"),
                detailItem(t("uploader"), record.user_id, "bi-person"),
                detailItem(t("created"), formatDate(record.created_at), "bi-calendar-plus"),
                detailItem(t("updated"), formatDate(record.updated_at), "bi-calendar-check"),
                record.source_record_id ? detailItem(t("sourceRecord"), record.source_record_id, "bi-file-earmark-lock") : "",
              ].join(""),
              metadataLabel: t("technicalMetadata"),
              metadata: renderKnowledgeMetadata(record.metadata),
            })
          },
          {
            label: t("relationships"),
            icon: "bi-link-45deg",
            content: render("detail-grid", {items: [
              detailItem(t("legalEntity"), record.legal_entity_code, "bi-buildings"),
              detailItem(t("linkedProject"), record.project_id ? t("linked") : "—", "bi-building"),
              detailItem(t("linkedOpportunity"), record.opportunity_id ? t("linked") : "—", "bi-bullseye"),
            ].join("")})
          }
        ];
        if (publicQr) {
          tabs.push({
            label: t("qrCode"),
            icon: "bi-qr-code",
            content: render("knowledge-public-qr", {
              kicker: t("publicQrShare"),
              title: record.qr_label || record.name,
              hint: t("qrScanHint"),
              url: publicQr.url,
              qrUrl: publicQr.qrUrl,
              urlLabel: t("publicLink"),
              openLabel: t("openLink"),
              downloadLabel: t("downloadQr"),
              filename: `${record.public_slug}-qr.png`,
              qrAlt: t("publicQrFor", {title: record.name}),
            }),
          });
        }
        return detailHero(
          record,
          sourceIcon,
          record.name,
          record.code_name || record.uri || "",
          [record.status, record.approval_status, record.visibility_scope]
        ) + render("knowledge-source-summary", {
          label: t("sourceSummary"),
          cards: [
            [approvalIcon, t("approval"), humanize(record.approval_status)],
            [record.status === "active" ? "bi-database-check" : "bi-arrow-repeat", t("ingestion"), humanize(record.status)],
            ["bi-eye", t("visibility"), humanize(record.visibility_scope)],
            ["bi-people", t("responsibleTeam"), responsibleTeamLabel(record.owner_unit)],
          ].map(([icon,label,value]) => ({
            icon,
            label,
            value,
            responsibleTeam: label === t("responsibleTeam"),
          })),
        }) + detailTabs(tabs);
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
        ) + render("unit-detail-summary", {
          fields: summaryFields.map(([label,value,icon]) => ({
            label,
            value: value ?? "—",
            icon,
          })),
          gallery: renderUnitImageGallery(record),
        }) + detailTabs([
          {
            label: t("overview"),
            icon: "bi-grid",
            content: render("detail-grid", {items: [
              detailItem(t("unit"), record.unit_code, "bi-hash"),
              detailItem(t("project"), projectLabel || "—", "bi-building"),
              detailItem(t("block"), record.block_code, "bi-grid-3x3"),
              detailItem(t("type"), humanize(record.unit_type), "bi-tag"),
              detailItem(t("orientation"), humanize(record.orientation), "bi-compass"),
              detailItem(t("view"), humanize(record.view_description), "bi-binoculars"),
              detailItem(t("askingPrice"), record.asking_price == null ? "—" : formatMoney(record.asking_price, record.currency || "VND"), "bi-cash-stack"),
              detailItem(t("publicEligibility"), humanize(String(record.is_public)), "bi-eye"),
            ].join("")})
          },
          {
            label: t("pricing"),
            icon: "bi-currency-dollar",
            content: render("detail-grid", {items: [
              detailItem(t("listPrice"), record.list_price == null ? "—" : formatMoney(record.list_price, record.currency || "VND"), "bi-currency-exchange"),
              detailItem(t("askingPrice"), record.asking_price == null ? "—" : formatMoney(record.asking_price, record.currency || "VND"), "bi-cash-stack"),
              detailItem(t("currency"), record.currency || "VND", "bi-globe"),
              detailItem(t("statusAsOf"), formatDate(record.status_as_of), "bi-calendar-check"),
            ].join("")})
          },
          {
            label: t("location"),
            icon: "bi-geo-alt",
            content: render("detail-grid", {items: [
              detailItem(t("address"), record.address, "bi-signpost"),
              detailItem(t("district"), record.district, "bi-geo"),
              detailItem(t("city"), record.city, "bi-buildings"),
              detailItem(t("latitude"), record.latitude, "bi-crosshair"),
              detailItem(t("longitude"), record.longitude, "bi-crosshair2"),
            ].join("")}) + renderOpportunityMap(record)
          },
          {
            label: t("technicalDetails"),
            icon: "bi-rulers",
            content: render("detail-grid", {items: [
              detailItem(t("netArea"), record.net_area_m2 == null ? "—" : formatArea(record.net_area_m2), "bi-rulers"),
              detailItem(t("grossArea"), record.gross_area_m2 == null ? "—" : formatArea(record.gross_area_m2), "bi-aspect-ratio"),
              detailItem(t("bedrooms"), record.bedroom_count, "bi-door-open"),
              detailItem(t("bathrooms"), record.bathroom_count, "bi-droplet"),
              detailItem(t("floor"), record.floor_number, "bi-layers"),
              detailItem(t("orientation"), humanize(record.orientation), "bi-compass"),
            ].join("")})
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
            content: render("work-run-overview", {
              grid: render("detail-grid", {items: [
                detailItem(t("source"), sourceName, "bi-file-earmark-text"),
                detailItem(t("sourceFile"), record.source_file_name, "bi-file-earmark-arrow-down"),
                detailItem(t("targetResource"), target, "bi-bullseye"),
                detailItem(t("status"), humanize(record.status), "bi-circle-half"),
                detailItem(t("progress"), `${compactNumber(record.progress || 0)}%`, "bi-speedometer2"),
                detailItem(t("duration"), processingDuration(record), "bi-stopwatch"),
              ].join("")}),
              failed: record.status === "failed"
                && (record.error_detail || record.error_code),
              errorTitle: record.error_code || t("processingFailed"),
              errorDetail: record.error_detail,
            })
          },
          {
            label: t("executionDetails"),
            icon: "bi-terminal",
            content: render("detail-grid", {items: [
              detailItem(t("jobType"), record.work_type, "bi-diagram-3"),
              detailItem(t("resourceType"), record.resource_type, "bi-box"),
              detailItem(t("resourceId"), record.resource_id, "bi-hash"),
              detailItem(t("externalRunId"), record.external_run_id, "bi-cloud"),
              detailItem(t("requestedBy"), record.requested_by, "bi-person"),
              detailItem(t("started"), formatDate(record.started_at), "bi-play-circle"),
              detailItem(t("completed"), formatDate(record.completed_at), "bi-check2-circle"),
              detailItem(t("updated"), formatDate(record.updated_at), "bi-arrow-clockwise"),
            ].join("")})
          }
        ]);
      }

      async function openRecord(record) {
        const config = moduleConfig[state.view];
        $("record-modal").classList.remove("opportunity-analysis-modal");
        $("record-modal").classList.toggle(
          "real-estate-record-modal",
          ["projects", "units"].includes(state.view)
        );
        state.recordEditorMode = "view";
        const renderers = {
          "legal-entities": renderLegalEntityDetail,
          "projects": renderProjectDetail,
          "units": renderUnitDetail,
          "metrics": renderMetricDetail,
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
        if (state.view === "metrics") {
          try {
            record.related_reports = await api(
              `${apiBase}/resources/metrics/${encodeURIComponent(record.id)}/related-reports`
            );
          } catch (error) {
            record.related_reports = [];
            toast(
              t("relatedReportsUnavailable", {message: error.message}),
              "warning"
            );
          }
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
          const button = document.createElement("button");
          button.type = "button";
          button.className = `btn ${className}`;
          if (options.disabled) button.disabled = true;
          if (options.title) button.title = options.title;
          button.innerHTML = render("button-content", {icon, label});
          button.addEventListener("click", handler);
          container.append(button);
        };
        let knowledgeFooter = null;
        if (state.view === "knowledge-sources" && canApproveKnowledge()) {
          knowledgeFooter = document.createElement("div");
          knowledgeFooter.className = "knowledge-source-footer-actions";
          actions.append(knowledgeFooter);
          const governanceActions = document.createElement("div");
          governanceActions.className = "knowledge-source-governance-actions";
          knowledgeFooter.append(governanceActions);
          const approval = record.approval_status;
          const governanceButtons = [
            ["withdraw","withdraw","btn-outline-secondary","bi-arrow-counterclockwise",["draft","pending_review","approved"].includes(approval)],
            ["reject","reject","btn-outline-danger","bi-x-circle",approval === "pending_review"],
            ["approve","approve","btn-success","bi-check2-circle",
              approval === "pending_review"
              && (record.user_id !== state.userSubject || privilegedRole(state.role))],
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
            const audienceControl = document.createElement("div");
            audienceControl.className = "knowledge-source-audience-control";
            const audienceLabel = document.createElement("label");
            audienceLabel.className = "knowledge-source-audience-label";
            audienceLabel.textContent = t("knowledgeVisibility");
            audienceControl.append(audienceLabel);
            const visibility = document.createElement("select");
            visibility.className = "form-select form-select-sm";
            visibility.setAttribute("aria-label", t("knowledgeVisibility"));
            visibility.innerHTML = render("select-options", {
              options: ["internal","partner","public"].map(value => ({
                value,
                label: humanize(value),
                selected: record.visibility_scope === value,
              })),
            });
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
                    visibility_scope: visibility.value,
                    expected_updated_at: record.updated_at
                  })
                });
                toast(t("visibilityUpdated"));
                await enterpriseSources.refresh();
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
            let recordActions = actions;
            if (knowledgeFooter) {
              recordActions = document.createElement("div");
              recordActions.className = "knowledge-source-record-actions";
              knowledgeFooter.append(recordActions);
            }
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
          await enterpriseSources.refresh();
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
      on("#management-action-form", "submit", submitManagementAction);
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
      on("#list-filter-clear", "click", () => {
        state.page = 1;
        state.filters = {};
        state.quickFilters = {};
        $("list-search").value = "";
        moduleConfig[state.view].filters.forEach(([key]) => {
          const control = $(`filter-${key}`);
          if (control) control.value = "";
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
      $("knowledge-source-upload-modal").addEventListener("hide.bs.modal", event => {
        if (
          $("knowledge-source-upload-form").getAttribute("aria-busy") === "true"
        ) {
          event.preventDefault();
        }
      });
      on("#knowledge-source-upload-file", "change", event => {
        if ($("knowledge-source-upload-form").getAttribute("aria-busy") === "true") return;
        const file = event.target.files[0];
        updateKnowledgeUploadFileDisplay(file || null);
      });
      on("#knowledge-upload-clear-file", "click", () => {
        if ($("knowledge-source-upload-form").getAttribute("aria-busy") === "true") return;
        updateKnowledgeUploadFileDisplay(null);
        $("knowledge-source-upload-file").focus();
      });
      ["dragenter", "dragover"].forEach(type =>
        on("#knowledge-upload-dropzone", type, event => {
          event.preventDefault();
          if ($("knowledge-source-upload-form").getAttribute("aria-busy") === "true") return;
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
        if ($("knowledge-source-upload-form").getAttribute("aria-busy") === "true") {
          event.preventDefault();
          return;
        }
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
        enterpriseSources.apply();
        $("enterprise-chat-input").focus();
      });
      on("#enterprise-source-search", "input", renderEnterpriseSourcePicker);
      on("#enterprise-question-search", "input", renderExecutiveQuestions);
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
      on("#access-grant-form", "submit", saveAccessGrant);
      on("#role-permission-new-grant", "click", () =>
        setAccessGrantForm(
          $("role-permission-grant-form-wrap").classList.contains("d-none")
        )
      );
      on("#access-grant-cancel", "click", () => setAccessGrantForm(false));
      on("#open-role-user-management", "click", () =>
        showView("user-management")
      );
      on('input[name="access-grant-principal-type"]', "change", syncAccessGrantTarget);
      on("#access-grant-resource-type", "change", loadAccessScopeOptions);
      on("#dashboard-user-role", "change", () => {
        $("dashboard-user-role-hint").textContent =
          dashboardConfig.roleDescriptions[$("dashboard-user-role").value] || "";
        renderDashboardPermissions(
          rolePermissionPreset($("dashboard-user-role").value)
        );
      });
      on("#dashboard-user-reset-permissions", "click", () =>
        renderDashboardPermissions(rolePermissionPreset($("dashboard-user-role").value))
      );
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
        renderIdentityAccess();
        jQuery(this).find(".btn-close").trigger("focus");
      });
      on("#identity-role-select", "change", event => {
        setRole(event.target.value);
        renderIdentityAccess();
      });
      on("#identity-open-role-permissions", "click", () => {
        bootstrap.Modal.getInstance($("identity-modal"))?.hide();
        showView("role-permissions");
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
