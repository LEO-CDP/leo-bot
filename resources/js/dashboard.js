    (() => {
      "use strict";
      const LANGUAGE_STORAGE_KEY = "leobot_ui_language";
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
      const state = {
        view: initialView,
        page: 1,
        pageSize: 20,
        result: null,
        overview: null,
        filters: {},
        quickFilters: {},
        language: storedLanguage()
      };
      let listController;
      const moduleConfig = {
        "legal-entities": {
          resource: "legal-entities", titleKey: "legalEntities",
          descriptionKey: "legalEntitiesDescription",
          columns: [["legal_name","legalName"],["legal_entity_code","code"],["status","status"],["default_currency","currency"],["parent_legal_entity_code","parent"],["updated_at","updated"]],
          filters: [["status","status",["active","inactive","merged","archived"]]]
        },
        "projects": {
          resource: "projects", titleKey: "projectsUnits",
          descriptionKey: "projectsDescription",
          columns: [["name","project"],["project_code","code"],["legal_entity_code","legalEntity"],["status","lifecycle"],["sales_approval_status","salesApproval"],["city","location"],["updated_at","updated"]],
          filters: [["status","lifecycle",["draft","planning","selling","under_review","completed","archived"]],["sales_approval_status","salesApproval",["draft","pending_review","approved","suspended","withdrawn"]]]
        },
        "units": {
          resource: "units", titleKey: "unitInventory",
          descriptionKey: "unitsDescription",
          columns: [["unit_code","unit"],["project_id","project"],["block_code","block"],["unit_type","type"],["inventory_status","status"],["list_price","listPrice"],["status_as_of","statusAsOf"],["version","version"]],
          filters: [["inventory_status","inventory",["draft","available","hold","reserved","booking","contracted","sold","blocked","withdrawn"]],["is_public","publicEligibility",["true","false"]]]
        },
        "opportunities": {
          resource: "opportunities", titleKey: "investmentOpportunities",
          descriptionKey: "opportunitiesDescription",
          columns: [["name","opportunity"],["opportunity_code","code"],["owner_unit","ownerUnit"],["status","lifecycle"],["verification_status","verification"],["asking_price","askingPrice"],["updated_at","updated"]],
          filters: [["status","lifecycle",["new","screening","needs_input","ready_for_review","rejected","approved","converted","archived"]],["verification_status","verification",["unverified","partially_verified","verified","conflicting","stale"]]]
        },
        "metrics": {
          resource: "metrics", titleKey: "kpiCatalog",
          descriptionKey: "metricsDescription",
          columns: [["name","metric"],["metric_code","code"],["category","category"],["unit","unitLabel"],["status","status"],["version","version"],["freshness_sla_minutes","freshnessSla"]],
          filters: [["status","status",["draft","active","retired"]]]
        },
        "knowledge-sources": {
          resource: "knowledge-sources", titleKey: "knowledgeSources",
          descriptionKey: "knowledgeSourcesDescription",
          columns: [["name","source"],["source_type","sourceType"],["status","ingestion"],["approval_status","approval"],["visibility_scope","visibility"],["chunk_count","chunks"],["content_version","version"],["updated_at","updated"]],
          filters: [
            ["status","ingestion",["pending","processing","active","failed","archived"]],
            ["approval_status","approval",["draft","pending_review","approved","rejected","expired","withdrawn"]],
            ["visibility_scope","visibility",["internal","partner","public"]]
          ]
        },
        "audit-events": {
          resource: "audit-events", titleKey: "auditLog",
          descriptionKey: "auditDescription",
          columns: [["occurred_at","occurred"],["actor_subject","actor"],["action","action"],["entity_type","entity"],["entity_id","entityId"]],
          filters: []
        },
        "work-runs": {
          resource: "work-runs", titleKey: "workflows",
          descriptionKey: "workflowsDescription",
          columns: [["work_type","workflow"],["resource_type","resource"],["status","status"],["progress","progress"],["requested_by","requestedBy"],["updated_at","updated"]],
          filters: [["status","status",["queued","running","needs_input","ready_for_review","failed","cancelled","completed","superseded"]]]
        }
      };

      const $ = (id) => document.getElementById(id);
      const escapeHtml = (value) => String(value ?? "").replace(/[&<>"']/g, (c) => ({
        "&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#039;"
      })[c]);
      const locale = () => state.language === "vi" ? "vi-VN" : "en-US";
      const humanize = (value) => {
        if (value == null) return "—";
        const raw = String(value);
        return valueTexts[state.language]?.[raw]
          || raw.replaceAll("_", " ").replace(/\b\w/g, character => character.toUpperCase());
      };
      const moduleTitle = (config) => t(config.titleKey);
      const moduleDescription = (config) => t(config.descriptionKey);
      const compactNumber = (value) => new Intl.NumberFormat(locale()).format(Number(value || 0));
      const formatDate = (value) => value
        ? new Intl.DateTimeFormat(locale(), { dateStyle: "medium", timeStyle: "short" }).format(new Date(value))
        : "—";
      function applyStaticTranslations() {
        document.documentElement.lang = state.language;
        document.title = `${t("tenantKnowledgeManagement")} · LEO`;
        document.querySelectorAll("[data-i18n]").forEach(element => {
          element.textContent = t(element.dataset.i18n);
        });
        [
          ["data-i18n-aria-label", "aria-label"],
          ["data-i18n-placeholder", "placeholder"],
          ["data-i18n-title", "title"]
        ].forEach(([dataset, attribute]) => {
          document.querySelectorAll(`[${dataset}]`).forEach(element => {
            element.setAttribute(attribute, t(element.getAttribute(dataset)));
          });
        });
        $("dashboard-language").value = state.language;
        renderConnectionState(navigator.onLine);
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
          headers: { "Accept": "application/json", ...(options.body ? {"Content-Type":"application/json"} : {}), ...(options.headers || {}) }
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
          ["legal-entities", "bi-buildings", compactNumber(data.counts.legal_entities), t("legalEntities")],
          ["projects", "bi-buildings-fill", compactNumber(data.counts.projects), t("project")],
          ["units", "bi-people", compactNumber(data.counts.active_units), `${t("unit")} (${humanize("active")})`, t("total", {count: compactNumber(data.counts.units)})],
          ["opportunities", "bi-bullseye", compactNumber(data.counts.investment_opportunities), t("investmentOpportunities")],
          ["knowledge-sources", "bi-book", compactNumber(data.counts.knowledge_sources), t("knowledgeSources"), t("chunksCount", {count: compactNumber(data.counts.knowledge_chunks)})]
        ];
        $("stat-cards").innerHTML = stats.map(([view, icon, value, label, meta]) => `
          <div class="col-6 col-lg col-xxl">
            <button class="stat-card card w-100 h-100 text-start p-3" type="button" data-go-view="${view}">
              <div class="d-flex justify-content-between gap-2">
                <span class="stat-icon"><i class="bi ${icon}" aria-hidden="true"></i></span>
                <i class="bi bi-chevron-right text-secondary" aria-hidden="true"></i>
              </div>
              <div class="fs-3 fw-bold mt-2">${value}</div>
              <div class="small fw-semibold">${label}</div>
              <small class="text-secondary">${escapeHtml(meta || t("openWorkspace"))}</small>
            </button>
          </div>`).join("");
        const modules = [
          ["legal-entities","bi-buildings",t("legalEntities"),t("legalEntitiesModuleDescription"),t("recordsCount", {count: compactNumber(data.counts.legal_entities)})],
          ["projects","bi-layers",t("projectsUnits"),t("projectsModuleDescription"),t("activeUnitsCount", {count: compactNumber(data.counts.active_units)})],
          ["opportunities","bi-bullseye",t("investmentOpportunities"),t("opportunitiesModuleDescription"),t("recordsCount", {count: compactNumber(data.counts.investment_opportunities)})],
          ["metrics","bi-bar-chart",t("kpiCatalog"),t("metricsModuleDescription"),t("sourceDrivenSnapshots")]
        ];
        $("core-data-cards").innerHTML = modules.map(([view,icon,title,desc,meta]) => `
          <div class="col-12 col-md-6">
            <button class="module-card w-100 text-start" type="button" data-go-view="${view}">
              <div class="d-flex gap-3">
                <span class="module-icon flex-shrink-0"><i class="bi ${icon}" aria-hidden="true"></i></span>
                <div class="min-w-0">
                  <div class="fw-semibold d-flex justify-content-between">${escapeHtml(title)}<i class="bi bi-chevron-right" aria-hidden="true"></i></div>
                  <p class="small text-secondary my-1">${escapeHtml(desc)}</p>
                  <small class="text-primary">${escapeHtml(meta)}</small>
                </div>
              </div>
            </button>
          </div>`).join("");
        const approved = data.governance.approval.approved || 0;
        const pending = data.governance.approval.pending_review || 0;
        const rejected = data.governance.approval.rejected || 0;
        $("governance-totals").innerHTML = [
          [t("sources"),data.counts.knowledge_sources,"blue"],[t("chunks"),data.counts.knowledge_chunks,"blue"],
          [t("approved"),approved,"green"],[t("pending"),pending,"amber"],[t("rejected"),rejected,"red"]
        ].map(([label,value,tone]) => `<div class="col-6 col-md"><div class="text-center border rounded-3 p-2 h-100" data-tone="${tone}"><strong class="d-block">${compactNumber(value)}</strong><small class="text-secondary">${escapeHtml(label)}</small></div></div>`).join("");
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
        $("overview-loading").classList.add("d-none");
        $("overview-content").classList.remove("d-none");
        document.querySelector(".hero + #page-error")?.scrollIntoView?.({block:"nearest"});
      }

      async function loadOverview() {
        clearError();
        try { renderOverview(await api(`${apiBase}/overview`)); }
        catch (error) {
          showError(t("unableOverview", {message: error.message}));
          $("overview-loading").innerHTML = `<div class="alert alert-warning m-4">${escapeHtml(t("noTenantData", {message: error.message}))}</div>`;
        }
      }

      function renderFilterControls(config) {
        $("list-filter-controls").innerHTML = config.filters.map(([key,labelKey,options]) => `
          <label class="visually-hidden" for="filter-${key}">${escapeHtml(t(labelKey))}</label>
          <select id="filter-${key}" class="form-select" name="${escapeHtml(key)}" aria-label="${escapeHtml(t(labelKey))}">
            <option value="">${escapeHtml(t("allFilters", {label: t(labelKey).toLocaleLowerCase(locale())}))}</option>
            ${options.map(v => `<option value="${escapeHtml(v)}" ${state.filters[key] === v || state.quickFilters[key] === v ? "selected" : ""}>${escapeHtml(humanize(v))}</option>`).join("")}
          </select>`).join("");
      }
      function cellValue(key, value) {
        if (key.endsWith("_at") || key === "occurred_at") return escapeHtml(formatDate(value));
        if (key.includes("status") || key === "status") return chip(value);
        if (typeof value === "boolean") return escapeHtml(humanize(String(value)));
        if (typeof value === "number" || ["value","asking_price"].includes(key)) return escapeHtml(compactNumber(value));
        if (value && typeof value === "object") return `<code class="small">${escapeHtml(JSON.stringify(value))}</code>`;
        return escapeHtml(value == null || value === "" ? "—" : value);
      }
      async function loadList() {
        const config = moduleConfig[state.view];
        if (!config) return showView("overview");
        listController?.abort();
        const requestController = new AbortController();
        listController = requestController;
        clearError();
        const title = moduleTitle(config);
        $("list-title").textContent = title;
        $("list-description").textContent = moduleDescription(config);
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
          state.result = result;
          $("list-head").innerHTML = `<tr>${config.columns.map(([,labelKey]) => `<th scope="col">${escapeHtml(t(labelKey))}</th>`).join("")}${state.view === "knowledge-sources" ? `<th>${escapeHtml(t("actions"))}</th>` : `<th><span class="visually-hidden">${escapeHtml(t("open"))}</span></th>`}</tr>`;
          $("list-body").innerHTML = result.items.length ? result.items.map((record,index) => `
            <tr>
              ${config.columns.map(([key]) => `<td class="truncate-cell" title="${escapeHtml(record[key])}">${cellValue(key,record[key])}</td>`).join("")}
              <td><button class="btn btn-sm btn-outline-primary" type="button" data-record-index="${index}" aria-label="${escapeHtml(t("viewRecord", {record: record.name || t("record")}))}"><i class="bi bi-eye" aria-hidden="true"></i></button></td>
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
          $("list-body").querySelectorAll("[data-record-index]").forEach(button => {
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

      function showView(view) {
        state.view = moduleConfig[view] || view === "overview" ? view : "overview";
        state.page = 1;
        state.filters = {};
        state.quickFilters = {};
        document.querySelectorAll("[data-view]").forEach(button => {
          const active = button.dataset.view === state.view;
          button.classList.toggle("active", active);
          button.setAttribute("aria-selected", active ? "true" : "false");
          button.tabIndex = active ? 0 : -1;
        });
        document.querySelectorAll("[data-view-link]").forEach(link => {
          const active = !link.dataset.navExclude && link.dataset.viewLink === state.view;
          link.classList.toggle("active", active);
          if (active) link.setAttribute("aria-current", "page");
          else link.removeAttribute("aria-current");
        });
        const isList = Boolean(moduleConfig[state.view]);
        $("overview-view").classList.toggle("d-none", state.view !== "overview");
        $("list-view").classList.toggle("d-none", !isList);
        $("linked-view").classList.toggle("d-none", state.view === "overview" || isList);
        const title = state.view === "overview"
          ? t("tenantKnowledge")
          : (moduleConfig[state.view]
            ? moduleTitle(moduleConfig[state.view])
            : humanize(state.view));
        $("topbar-title").textContent = title;
        $("page-title").textContent = state.view === "overview" ? t("tenantKnowledgeManagement") : title;
        $("page-description").textContent = state.view === "overview"
          ? t("tenantKnowledgeDescription")
          : (moduleConfig[state.view]
            ? moduleDescription(moduleConfig[state.view])
            : t("linkedWorkspaceDescription"));
        const url = new URL(location.href);
        if (state.view === "overview") url.searchParams.delete("view"); else url.searchParams.set("view",state.view);
        if (sessionId) url.searchParams.set("sid",sessionId);
        history.replaceState({}, "", url);
        if (state.view === "overview") {
          if (!state.overview) loadOverview();
        } else if (isList) {
          $("list-search").value = "";
          loadList();
        } else {
          $("linked-view-title").textContent = title;
          $("linked-view-description").textContent = t("linkedWorkspaceDescription");
        }
        setSidebarOpen(false);
      }

      async function openRecord(record) {
        const config = moduleConfig[state.view];
        $("record-modal-title").textContent = record.name || record.legal_name || record.metric_code || humanize(record.action) || t("recordDetail");
        $("record-modal-subtitle").textContent = `${moduleTitle(config)} · ${record.id || ""}`;
        $("record-modal-body").innerHTML = `<div class="row g-3">${Object.entries(record).map(([key,value]) => `
          <div class="col-12 col-md-6">
            <dt class="small text-secondary">${escapeHtml(humanize(key))}</dt>
            <dd class="mb-0">${cellValue(key,value)}</dd>
          </div>`).join("")}</div>`;
        const actions = $("record-modal-actions");
        actions.innerHTML = `<button class="btn btn-light border" type="button" data-bs-dismiss="modal">${escapeHtml(t("close"))}</button>`;
        if (state.view === "knowledge-sources") {
          const approval = record.approval_status;
          const actionButtons = [
            ["submit_review","submitReview","btn-outline-primary",["draft","rejected"].includes(approval)],
            ["approve","approve","btn-success",approval === "pending_review"],
            ["reject","reject","btn-outline-danger",approval === "pending_review"],
            ["withdraw","withdraw","btn-outline-danger",["draft","pending_review","approved"].includes(approval)],
            ["expire","expire","btn-outline-warning",approval === "approved"]
          ].filter(([, , , enabled]) => enabled);
          actionButtons.forEach(([action,labelKey,style]) => {
            const button = document.createElement("button");
            button.type = "button";
            button.className = `btn ${style}`;
            button.textContent = t(labelKey);
            button.addEventListener("click", () => governanceAction(record,action));
            actions.prepend(button);
          });
          if (record.status === "failed") {
            const retry = document.createElement("button");
            retry.type = "button";
            retry.className = "btn btn-outline-primary";
            retry.textContent = t("retryIngestion");
            retry.addEventListener("click", () => retryIngestion(record));
            actions.prepend(retry);
          }
          if (record.approval_status === "approved") {
            const visibility = document.createElement("select");
            visibility.className = "form-select w-auto";
            visibility.setAttribute("aria-label", t("knowledgeVisibility"));
            visibility.innerHTML = ["internal","partner","public"].map(value =>
              `<option value="${value}" ${record.visibility_scope === value ? "selected" : ""}>${escapeHtml(humanize(value))}</option>`
            ).join("");
            const setVisibility = document.createElement("button");
            setVisibility.type = "button";
            setVisibility.className = "btn btn-outline-primary";
            setVisibility.textContent = t("setVisibility");
            setVisibility.addEventListener("click", async () => {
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
                bootstrap.Modal.getOrCreateInstance($("record-modal")).hide();
                loadList();
                state.overview = null;
              } catch (error) { toast(error.message, "danger"); }
            });
            actions.prepend(setVisibility);
            actions.prepend(visibility);
          }
        }
        bootstrap.Modal.getOrCreateInstance($("record-modal")).show();
      }
      async function governanceAction(record, action) {
        const reason = ["reject","withdraw","expire"].includes(action)
          ? window.prompt(t("decisionReason")) || undefined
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
        document.querySelectorAll("[data-go-view]").forEach(element => {
          element.onclick = () => showView(element.dataset.goView);
        });
        document.querySelectorAll("[data-go-filter]").forEach(element => {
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

      document.querySelectorAll("[data-view]").forEach(button => button.addEventListener("click", () => showView(button.dataset.view)));
      document.querySelectorAll("[data-view-link]").forEach(link => link.addEventListener("click", event => {
        event.preventDefault(); showView(link.dataset.viewLink);
      }));
      $("dashboard-language").addEventListener("change", event => {
        setLanguage(event.target.value);
      });
      $("list-filter-form").addEventListener("submit", event => {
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
      $("refresh-list").addEventListener("click", loadList);
      $("list-previous").addEventListener("click", () => { state.page = Math.max(1,state.page-1); loadList(); });
      $("list-next").addEventListener("click", () => { state.page += 1; loadList(); });
      $("sidebar-toggle").addEventListener("click", () => setSidebarOpen(true));
      $("sidebar-close").addEventListener("click", () => setSidebarOpen(false));
      $("sidebar-backdrop").addEventListener("click", () => setSidebarOpen(false));
      $("tenant-nav-toggle").addEventListener("click", () => {
        const button = $("tenant-nav-toggle");
        const collapsed = button.getAttribute("aria-expanded") === "true";
        button.setAttribute("aria-expanded", collapsed ? "false" : "true");
        $("tenant-nav-children").classList.toggle("is-collapsed", collapsed);
      });
      document.addEventListener("keydown", event => {
        if (event.key === "Escape" && $("sidebar").classList.contains("show")) {
          setSidebarOpen(false);
          $("sidebar-toggle").focus();
        }
      });
      document.querySelector(".module-tabs").addEventListener("keydown", event => {
        if (!["ArrowLeft","ArrowRight","Home","End"].includes(event.key)) return;
        const tabs = [...document.querySelectorAll(".module-tabs [role='tab']")];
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
      window.addEventListener("online", () => renderConnectionState(true));
      window.addEventListener("offline", () => renderConnectionState(false));
      window.LEO_UI_LANGUAGE = state.language;
      applyStaticTranslations();
      showView(initialView);
    })();
