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
      const executiveConfig = {
        "executive-brief": {
          endpoint: "/executive/brief",
          titleKey: "executiveBrief",
          descriptionKey: "executiveBriefDescription"
        },
        "investment-pipeline": {
          endpoint: "/executive/investment-pipeline",
          titleKey: "investmentPipeline",
          descriptionKey: "investmentPipelineDescription"
        },
        "project-performance": {
          endpoint: "/executive/project-performance",
          titleKey: "projectPerformance",
          descriptionKey: "projectPerformanceDescription"
        }
      };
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
      const formatMoney = (value, currency = "VND") => {
        if (value == null) return t("missingValue");
        return new Intl.NumberFormat(locale(), {
          style: "currency",
          currency,
          maximumFractionDigits: 0
        }).format(Number(value));
      };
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
        } else if (executiveConfig[state.view]) {
          const config = executiveConfig[state.view];
          $("topbar-title").textContent = t(config.titleKey);
          $("page-title").textContent = t(config.titleKey);
          $("page-description").textContent = t(config.descriptionKey);
          await loadExecutiveWorkspace();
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

      function renderJsonList(value) {
        if (Array.isArray(value)) {
          return value.length
            ? `<ul class="mb-0 ps-3">${value.map(item => `<li>${escapeHtml(
                typeof item === "object" ? JSON.stringify(item) : item
              )}</li>`).join("")}</ul>`
            : `<span class="text-secondary">—</span>`;
        }
        if (value && typeof value === "object") {
          return `<dl class="row g-2 mb-0">${Object.entries(value).map(([key, item]) => `
            <dt class="col-sm-4 text-secondary small">${escapeHtml(humanize(key))}</dt>
            <dd class="col-sm-8 mb-0">${escapeHtml(
              typeof item === "object" ? JSON.stringify(item) : item ?? "—"
            )}</dd>`).join("")}</dl>`;
        }
        return `<span>${escapeHtml(value ?? "—")}</span>`;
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
              ["materialChanges", "bi-graph-up-arrow", content.material_changes],
              ["keyRisks", "bi-exclamation-triangle", content.risks],
              ["decisionsRequired", "bi-check2-square", content.decisions_required]
            ].map(([titleKey, icon, value]) => `
              <div class="col-12 col-xl-4">
                <section class="panel h-100">
                  <div class="panel-header d-flex align-items-center gap-2">
                    <i class="bi ${icon} text-primary fs-5" aria-hidden="true"></i>
                    <h3 class="h6 mb-0">${escapeHtml(t(titleKey))}</h3>
                  </div>
                  <div class="panel-body executive-json-list">${renderJsonList(value || [])}</div>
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
                            <div class="col-md-6"><h4 class="small fw-semibold">${escapeHtml(t("assumptions"))}</h4>${renderJsonList(scenario.assumptions)}</div>
                            <div class="col-md-6"><h4 class="small fw-semibold">${escapeHtml(t("results"))}</h4>${renderJsonList(scenario.results)}</div>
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
                          <div class="executive-json-list mb-3">${renderJsonList(report.quality_summary)}</div>
                          <h4 class="small fw-semibold">${escapeHtml(t("sourceSnapshot"))}</h4>
                          <div class="executive-json-list mb-3">${renderJsonList(report.source_snapshot)}</div>
                          <h4 class="small fw-semibold">${escapeHtml(t("citations"))}</h4>
                          <div class="small">${escapeHtml((report.citation_ids || []).join(", ") || "—")}</div>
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
        return `<div class="row g-4">${data.projects.map(project => {
          const inventory = project.inventory_summary || {};
          const totalUnits = Object.values(inventory).reduce((sum, value) => sum + Number(value || 0), 0);
          return `
            <div class="col-12 col-xl-6">
              <section class="panel h-100">
                <div class="panel-header d-flex flex-wrap justify-content-between gap-2">
                  <div>
                    <h2 class="h5 mb-1">${escapeHtml(project.name)}</h2>
                    <p class="small text-secondary mb-0">${escapeHtml(project.project_code)} · ${escapeHtml(project.city || "—")}</p>
                  </div>
                  ${chip(project.status)}
                </div>
                <div class="panel-body">
                  <div class="row g-2 mb-4">
                    <div class="col-6 col-md-3"><div class="metric-tile"><strong>${compactNumber(totalUnits)}</strong><span>${escapeHtml(t("totalUnits"))}</span></div></div>
                    ${["available","hold","reserved","sold"].map(status => `<div class="col-6 col-md-3"><div class="metric-tile"><strong>${compactNumber(inventory[status] || 0)}</strong><span>${escapeHtml(humanize(status))}</span></div></div>`).join("")}
                  </div>
                  <h3 class="h6">${escapeHtml(t("projectKpis"))}</h3>
                  ${project.metrics.length ? `<div class="row g-3">${project.metrics.map(metric => `
                    <div class="col-12 col-md-6">
                      <div class="metric-card h-100">
                        <div class="small text-secondary">${escapeHtml(metric.metric_name)}</div>
                        <div class="metric-value">${metric.value == null ? escapeHtml(t("missingValue")) : escapeHtml(new Intl.NumberFormat(locale(), {maximumFractionDigits: 2}).format(Number(metric.value)))}</div>
                        <div class="small">
                          ${escapeHtml(t("asOf"))}: ${escapeHtml(formatDate(metric.as_of))}<br>
                          ${escapeHtml(t("source"))}: ${escapeHtml(metric.source_system)} · ${chip(metric.quality_status)}
                        </div>
                      </div>
                    </div>`).join("")}</div>` : `<p class="text-secondary mb-0">${escapeHtml(t("noProjectKpis"))}</p>`}
                </div>
              </section>
            </div>`;
        }).join("")}</div>`;
      }

      async function loadExecutiveWorkspace() {
        const config = executiveConfig[state.view];
        if (!config) return;
        clearError();
        $("executive-loading").classList.remove("d-none");
        $("executive-content").classList.add("d-none");
        try {
          const data = await api(`${apiBase}${config.endpoint}`);
          const content = $("executive-content");
          if (state.view === "executive-brief") content.innerHTML = renderExecutiveBrief(data);
          if (state.view === "investment-pipeline") {
            content.innerHTML = renderInvestmentPipeline(data);
            content.querySelectorAll("[data-opportunity-id]").forEach(button => {
              button.addEventListener("click", () => openOpportunityAnalysis(button.dataset.opportunityId));
            });
          }
          if (state.view === "project-performance") content.innerHTML = renderProjectPerformance(data);
          $("executive-loading").classList.add("d-none");
          content.classList.remove("d-none");
        } catch (error) {
          $("executive-loading").innerHTML = `<div class="alert alert-warning">${escapeHtml(error.message)}</div>`;
          showError(error.message);
        }
      }

      function showView(view) {
        state.view = moduleConfig[view] || executiveConfig[view] || view === "overview" ? view : "overview";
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
        const isExecutive = Boolean(executiveConfig[state.view]);
        $("overview-view").classList.toggle("d-none", state.view !== "overview");
        $("list-view").classList.toggle("d-none", !isList);
        $("executive-view").classList.toggle("d-none", !isExecutive);
        $("linked-view").classList.toggle("d-none", state.view === "overview" || isList || isExecutive);
        const title = state.view === "overview"
          ? t("tenantKnowledge")
          : (moduleConfig[state.view]
            ? moduleTitle(moduleConfig[state.view])
            : executiveConfig[state.view]
              ? t(executiveConfig[state.view].titleKey)
              : humanize(state.view));
        $("topbar-title").textContent = title;
        $("page-title").textContent = state.view === "overview" ? t("tenantKnowledgeManagement") : title;
        $("page-description").textContent = state.view === "overview"
          ? t("tenantKnowledgeDescription")
          : (moduleConfig[state.view]
            ? moduleDescription(moduleConfig[state.view])
            : executiveConfig[state.view]
              ? t(executiveConfig[state.view].descriptionKey)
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
        } else if (isExecutive) {
          loadExecutiveWorkspace();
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
