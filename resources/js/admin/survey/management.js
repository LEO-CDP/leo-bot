(() => {
  "use strict";

  class SurveyManagementController {
    start() {
  const apiBase = "/api/v1/tenant-knowledge/surveys";
  const state = {
    sessionId: "",
    role: "CEO",
    tenantId: "default",
    language: window.LEO_UI_LANGUAGE || "en",
    canManage: false,
    page: 1,
    surveys: [],
    total: 0,
    selectedSurvey: null,
    selectedResponse: null,
    loaded: false,
  };
  let activeRefresh = null;
  let refreshTimer = null;

  const $ = window.LeoAdminDom.byId.bind(window.LeoAdminDom);
  const escapeHtml = (value) => String(value ?? "").replace(
    /[&<>"']/g,
    (character) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#039;",
    })[character]
  );
  const asText = (value) => String(value ?? "").replaceAll("_", " ");
  const t = (key, parameters = {}) =>
    window.LeoDashboardI18n?.text(state.language, key, parameters) || key;
  const humanize = (value) =>
    window.LeoDashboardI18n?.value(
      state.language,
      String(value ?? ""),
      asText(value).replace(/\b\w/g, character => character.toUpperCase())
    );

  async function api(path, options = {}, responseType = "json") {
    const client = new window.LeoAdminApiClient({
      sessionId: state.sessionId,
      role: state.role,
    });
    return client.request(path, options, responseType);
  }

  function setError(message = "") {
    const element = $("survey-error");
    element.textContent = message;
    element.classList.toggle("d-none", !message);
  }

  function setLoading(loading) {
    $("survey-loading").classList.toggle("d-none", !loading);
  }

  function formatDate(value) {
    if (!value) return "—";
    const date = new Date(value);
    return Number.isNaN(date.valueOf())
      ? "—"
      : new Intl.DateTimeFormat(state.language === "vi" ? "vi-VN" : "en-US", {
          dateStyle: "medium",
          timeStyle: "short",
        }).format(date);
  }

  function formatDuration(seconds) {
    if (seconds == null) return "—";
    if (seconds < 60) {
      return `${Math.round(seconds)}${t("surveySecond")}`;
    }
    return `${Math.floor(seconds / 60)}${t("surveyMinute")} ${Math.round(seconds % 60)}${t("surveySecond")}`;
  }

  function statusBadge(status) {
    const colors = {
      draft: "secondary",
      published: "success",
      archived: "dark",
      submitted: "success",
      in_progress: "warning",
      abandoned: "secondary",
    };
    return `<span class="badge rounded-pill text-bg-${colors[status] || "secondary"}">${escapeHtml(humanize(status))}</span>`;
  }

  async function loadOverview() {
    const overview = await api(`${apiBase}/overview`);
    $("survey-kpi-total").textContent = overview.total_surveys;
    $("survey-kpi-responses").textContent = overview.total_responses;
    $("survey-kpi-completion").textContent =
      overview.completion_rate == null
        ? "—"
        : `${overview.completion_rate.toFixed(1)}%`;
    $("survey-kpi-duration").textContent =
      formatDuration(overview.average_completion_seconds);
  }

  async function loadSurveys() {
    const params = new URLSearchParams({
      page: String(state.page),
      page_size: "20",
    });
    const search = $("survey-search").value.trim();
    const status = $("survey-status-filter").value;
    const type = $("survey-type-filter").value;
    if (search) params.set("search", search);
    if (status) params.set("status", status);
    if (type) params.set("survey_type", type);
    const result = await api(`${apiBase}?${params}`);
    state.surveys = result.items;
    state.total = result.total;
    renderSurveys(result);
    renderSurveyPickers();
    return result;
  }

  function renderSurveys(result) {
    const body = $("survey-table-body");
    body.innerHTML = result.items.map((survey) => `
      <tr>
        <td>
          <div class="fw-semibold">${escapeHtml(survey.name)}</div>
          <small class="text-secondary">${escapeHtml(survey.description || "")}</small>
        </td>
        <td><code>${escapeHtml(survey.code)}</code></td>
        <td><span class="badge text-bg-light border">${escapeHtml(humanize(survey.survey_type))}</span></td>
        <td>${statusBadge(survey.status)}</td>
        <td>${survey.submitted_count}</td>
        <td>
          ${survey.completion_rate == null ? "—" : `
            <div class="d-flex align-items-center gap-2">
              <div class="progress survey-progress flex-grow-1"><div class="progress-bar" style="width:${Math.min(100, survey.completion_rate)}%"></div></div>
              <small>${survey.completion_rate.toFixed(1)}%</small>
            </div>`}
        </td>
        <td class="text-nowrap">${escapeHtml(formatDate(survey.updated_at))}</td>
        <td class="survey-row-actions text-end">
          <div class="dropdown survey-actions-dropdown">
            <button class="btn btn-sm btn-light survey-actions-trigger dropdown-toggle" type="button"
              data-bs-toggle="dropdown" data-bs-popper-config='{"strategy":"fixed"}'
              aria-expanded="false" aria-label="${escapeHtml(t("actions"))}: ${escapeHtml(survey.name)}">
              <i class="bi bi-three-dots" aria-hidden="true"></i><span>${escapeHtml(t("actions"))}</span>
            </button>
            <ul class="dropdown-menu dropdown-menu-end survey-actions-menu">
              <li><h6 class="dropdown-header">${escapeHtml(survey.name)}</h6></li>
              <li><button class="dropdown-item" type="button" data-survey-action="view" data-survey-id="${survey.id}"><span class="survey-action-icon survey-action-view"><i class="bi bi-eye" aria-hidden="true"></i></span><span>${escapeHtml(t("viewDetails"))}</span></button></li>
              <li data-survey-manage><button class="dropdown-item" type="button" data-survey-action="edit" data-survey-id="${survey.id}"><span class="survey-action-icon survey-action-edit"><i class="bi bi-pencil-square" aria-hidden="true"></i></span><span>${escapeHtml(t("editSurveyAction"))}</span></button></li>
              ${survey.status === "published" ? `<li><button class="dropdown-item" type="button" data-survey-action="copy" data-survey-code="${escapeHtml(survey.code)}"><span class="survey-action-icon survey-action-share"><i class="bi bi-link-45deg" aria-hidden="true"></i></span><span>${escapeHtml(t("copyPublicUrl"))}</span></button></li>` : ""}
              ${survey.status !== "published" && survey.status !== "archived" ? `<li data-survey-manage><button class="dropdown-item" type="button" data-survey-action="publish" data-survey-id="${survey.id}"><span class="survey-action-icon survey-action-publish"><i class="bi bi-cloud-arrow-up" aria-hidden="true"></i></span><span>${escapeHtml(t("publish"))}</span></button></li>` : ""}
              <li data-survey-manage><button class="dropdown-item" type="button" data-survey-action="duplicate" data-survey-id="${survey.id}"><span class="survey-action-icon survey-action-copy"><i class="bi bi-copy" aria-hidden="true"></i></span><span>${escapeHtml(t("duplicate"))}</span></button></li>
              <li><button class="dropdown-item" type="button" data-survey-action="raw" data-survey-id="${survey.id}"><span class="survey-action-icon survey-action-source"><i class="bi bi-filetype-md" aria-hidden="true"></i></span><span>${escapeHtml(t("viewMarkdown"))}</span></button></li>
              ${survey.status === "published" || survey.status === "draft" && survey.current_version === 0 ? `<li data-survey-manage><hr class="dropdown-divider"></li>` : ""}
              ${survey.status === "published" ? `<li data-survey-manage><button class="dropdown-item survey-action-archive" type="button" data-survey-action="archive" data-survey-id="${survey.id}"><span class="survey-action-icon"><i class="bi bi-archive" aria-hidden="true"></i></span><span>${escapeHtml(t("archiveSurvey"))}</span></button></li>` : ""}
              ${survey.status === "draft" && survey.current_version === 0 ? `<li data-survey-manage><button class="dropdown-item survey-action-delete" type="button" data-survey-action="delete" data-survey-id="${survey.id}"><span class="survey-action-icon"><i class="bi bi-trash3" aria-hidden="true"></i></span><span>${escapeHtml(t("deleteDraft"))}</span></button></li>` : ""}
            </ul>
          </div>
        </td>
      </tr>
    `).join("");
    LeoAdminDom.all("[data-survey-manage]", body).forEach((element) => {
      element.classList.toggle("d-none", !state.canManage);
    });
    LeoAdminDom.all("[data-survey-action]", body).forEach((button) => {
      button.addEventListener("click", handleSurveyAction);
    });
    $("survey-empty").classList.toggle("d-none", result.items.length > 0);
    const start = result.total ? (result.page - 1) * result.page_size + 1 : 0;
    const end = Math.min(result.total, result.page * result.page_size);
    $("survey-list-count").textContent = t("surveyListRange", {
      start,
      end,
      total: result.total,
    });
    $("survey-page-previous").disabled = result.page <= 1;
    $("survey-page-next").disabled = !result.has_next;
  }

  function renderSurveyPickers() {
    const options = state.surveys.map((survey) =>
      `<option value="${survey.id}">${escapeHtml(survey.name)} (${escapeHtml(survey.code)})</option>`
    ).join("");
    ["survey-response-picker", "survey-analytics-picker"].forEach((id) => {
      const picker = $(id);
      const selected = picker.value;
      picker.innerHTML = `<option value="">${escapeHtml(t("selectSurvey"))}</option>${options}`;
      if (state.surveys.some((survey) => survey.id === selected)) {
        picker.value = selected;
      }
    });
  }

  async function handleSurveyAction(event) {
    const button = event.currentTarget;
    const action = button.dataset.surveyAction;
    const surveyId = button.dataset.surveyId;
    try {
      if (action === "view" || action === "edit") {
        await openEditor(surveyId);
      } else if (action === "copy") {
        const url = new URL(
          `/survey/${encodeURIComponent(button.dataset.surveyCode)}`,
          window.location.origin
        );
        url.searchParams.set("tenant", state.tenantId);
        await navigator.clipboard.writeText(url.toString());
        toast(t("publicSurveyUrlCopied"));
      } else if (action === "publish") {
        await api(`${apiBase}/${surveyId}/publish`, {method: "POST"});
        await refresh();
        toast(t("surveyPublishedToast"));
      } else if (action === "archive") {
        await api(`${apiBase}/${surveyId}/archive`, {method: "POST"});
        await refresh();
        toast(t("surveyArchivedToast"));
      } else if (action === "duplicate") {
        await api(`${apiBase}/${surveyId}/duplicate`, {method: "POST"});
        await refresh();
        toast(t("surveyDuplicatedToast"));
      } else if (action === "delete") {
        if (!window.confirm(t("surveyDeleteConfirmation"))) return;
        await api(`${apiBase}/${surveyId}`, {method: "DELETE"});
        await refresh();
        toast(t("surveyDraftDeletedToast"));
      } else if (action === "raw") {
        await openRawMarkdown(surveyId);
      }
    } catch (error) {
      setError(error.message);
    }
  }

  async function defaultMarkdown() {
    try {
      const response = await fetch("/resources/markdown/leobot-survey.md");
      if (response.ok) return response.text();
    } catch (error) {
      console.warn("Unable to load the default survey template.", error);
    }
    return `# New Customer Survey

> Tell us about your organization and business needs.

## Contact Information

### respondent_name. Full name
- type: text
- required: true
- maps_to: respondent_name

### respondent_email. Work email
- type: email
- required: true
- maps_to: respondent_email

## Business Needs

### primary_need. What is your primary need?
- type: radio
- required: true
- options:
  - Customer knowledge
  - AI cost assessment
  - Sales lead qualification
  - Other
`;
  }

  async function openEditor(surveyId = "") {
    const create = !surveyId;
    $("survey-editor-id").value = surveyId;
    $("survey-editor-title").textContent =
      create ? t("createSurvey") : t("editSurvey");
    $("survey-editor-status").innerHTML = create
      ? `<i class="bi bi-pencil-square me-1" aria-hidden="true"></i>${escapeHtml(t("unsavedSurveyDraft"))}`
      : "";
    $("survey-editor-parse-error").textContent = "";
    $("survey-editor-code").disabled = false;
    if (create) {
      $("survey-editor-name").value = "";
      $("survey-editor-code").value = "";
      $("survey-editor-description").value = "";
      $("survey-editor-type").value = "assessment";
      $("survey-editor-markdown").value = await defaultMarkdown();
    } else {
      const survey = await api(`${apiBase}/${surveyId}`);
      $("survey-editor-name").value = survey.name;
      $("survey-editor-code").value = survey.code;
      $("survey-editor-code").disabled = true;
      $("survey-editor-description").value = survey.description || "";
      $("survey-editor-type").value = survey.survey_type;
      $("survey-editor-markdown").value = survey.markdown_content;
      $("survey-editor-status").textContent = t("surveyEditorStatus", {
        status: humanize(survey.status),
        version: survey.draft_version || survey.current_version,
      });
    }
    [
      "survey-editor-name",
      "survey-editor-code",
      "survey-editor-description",
      "survey-editor-type",
      "survey-editor-markdown",
    ].forEach((id) => {
      $(id).readOnly = !state.canManage;
      $(id).disabled = !state.canManage && $(id).tagName === "SELECT";
    });
    $("survey-editor-save").classList.toggle("d-none", !state.canManage);
    $("survey-editor-publish").classList.toggle("d-none", !state.canManage);
    bootstrap.Tab.getOrCreateInstance($("survey-source-tab")).show();
    bootstrap.Modal.getOrCreateInstance($("survey-editor-modal")).show();
    renderEditorPreview();
  }

  function editorPayload() {
    return {
      name: $("survey-editor-name").value.trim(),
      code: $("survey-editor-code").value.trim(),
      description: $("survey-editor-description").value.trim() || null,
      survey_type: $("survey-editor-type").value,
      markdown_content: $("survey-editor-markdown").value,
    };
  }

  async function saveEditor(publish = false) {
    const surveyId = $("survey-editor-id").value;
    const payload = editorPayload();
    if (surveyId) delete payload.code;
    const survey = await api(
      surveyId ? `${apiBase}/${surveyId}` : apiBase,
      {
        method: surveyId ? "PUT" : "POST",
        body: JSON.stringify(payload),
      }
    );
    if (publish) {
      await api(`${apiBase}/${survey.id}/publish`, {method: "POST"});
      toast(t("surveySavedPublishedToast"));
    } else {
      toast(t("surveyDraftSavedToast"));
    }
    bootstrap.Modal.getOrCreateInstance($("survey-editor-modal")).hide();
    await refresh();
  }

  async function renderEditorPreview() {
    const preview = $("survey-editor-preview");
    preview.innerHTML = `<div class="text-secondary">${escapeHtml(t("validatingSurveyDefinition"))}</div>`;
    try {
      const schema = await api(`${apiBase}/parse`, {
        method: "POST",
        body: JSON.stringify({
          markdown_content: $("survey-editor-markdown").value,
        }),
      });
      $("survey-editor-parse-error").textContent = "";
      preview.innerHTML = `
        <div class="card border-0 survey-preview-card">
          <div class="card-body">
            <h3 class="h4">${escapeHtml(schema.title)}</h3>
            <p class="text-secondary">${escapeHtml(schema.description)}</p>
            ${schema.sections.map((section) => `
              <section class="mb-4">
                <h4 class="h6 border-bottom pb-2">${escapeHtml(section.title)}</h4>
                ${section.questions.map(renderPreviewQuestion).join("")}
              </section>`).join("")}
          </div>
        </div>`;
    } catch (error) {
      $("survey-editor-parse-error").textContent = error.message;
      preview.innerHTML = `<div class="alert alert-warning mb-0">${escapeHtml(error.message)}</div>`;
    }
  }

  function renderPreviewQuestion(question) {
    const required = question.required ? `<span class="text-danger">*</span>` : "";
    let control = "";
    if (question.type === "textarea") {
      control = `<textarea class="form-control" rows="3" placeholder="${escapeHtml(question.placeholder)}" disabled></textarea>`;
    } else if (question.type === "checkbox" || question.type === "radio") {
      control = question.options.map((option) => `
        <div class="form-check">
          <input class="form-check-input" type="${question.type}" disabled>
          <label class="form-check-label">${escapeHtml(option)}</label>
        </div>`).join("");
    } else if (question.type === "select") {
      control = `<select class="form-select" disabled><option>${escapeHtml(t("selectOptionShort"))}</option>${question.options.map((option) => `<option>${escapeHtml(option)}</option>`).join("")}</select>`;
    } else {
      const type = ["email", "tel", "number"].includes(question.type)
        ? question.type
        : "text";
      control = `<input class="form-control" type="${type}" placeholder="${escapeHtml(question.placeholder)}" disabled>`;
    }
    return `<div class="mb-3"><label class="form-label fw-semibold">${escapeHtml(question.label)} ${required}</label>${control}${question.help_text ? `<div class="form-text">${escapeHtml(question.help_text)}</div>` : ""}</div>`;
  }

  async function openRawMarkdown(surveyId) {
    const markdown = await api(`${apiBase}/${surveyId}/markdown`, {}, "text");
    $("survey-response-detail").innerHTML = `<pre class="survey-raw-view">${escapeHtml(markdown)}</pre>`;
    LeoAdminDom.all("[data-survey-response-mode]", $("survey-response-modal")).forEach((button) => button.classList.add("d-none"));
    bootstrap.Modal.getOrCreateInstance($("survey-response-modal")).show();
  }

  async function loadResponses() {
    const surveyId = $("survey-response-picker").value;
    if (!surveyId) {
      $("survey-responses-body").innerHTML = "";
      $("survey-responses-empty").textContent = t("selectSurveyResponses");
      $("survey-responses-empty").classList.remove("d-none");
      return;
    }
    const result = await api(`${apiBase}/${surveyId}/responses?page_size=50`);
    state.selectedSurvey = surveyId;
    $("survey-responses-body").innerHTML = result.items.map((response) => `
      <tr>
        <td><code>${escapeHtml(response.response_code)}</code></td>
        <td>${escapeHtml(response.respondent_name || "—")}</td>
        <td>${escapeHtml(response.respondent_email || "—")}</td>
        <td>${statusBadge(response.status)}</td>
        <td>${escapeHtml(formatDate(response.started_at))}</td>
        <td>${escapeHtml(formatDate(response.submitted_at))}</td>
        <td>${formatDuration(response.duration_seconds)}</td>
        <td><button class="btn btn-sm btn-outline-primary" data-response-id="${response.id}" type="button">${escapeHtml(t("viewRaw"))}</button></td>
      </tr>`).join("");
    $("survey-responses-empty").classList.toggle("d-none", result.items.length > 0);
    if (!result.items.length) {
      $("survey-responses-empty").textContent = t("noSurveyResponses");
    }
    LeoAdminDom.all("[data-response-id]", $("survey-responses-body")).forEach((button) => {
      button.addEventListener("click", () => openResponse(button.dataset.responseId));
    });
  }

  async function openResponse(responseId) {
    state.selectedResponse = await api(
      `${apiBase}/${state.selectedSurvey}/responses/${responseId}`
    );
    LeoAdminDom.all("[data-survey-response-mode]", $("survey-response-modal")).forEach((button) => {
      button.classList.remove("d-none");
    });
    await renderResponse("formatted");
    bootstrap.Modal.getOrCreateInstance($("survey-response-modal")).show();
  }

  async function openLinkedResponse(context) {
    Object.assign(state, context);
    state.selectedSurvey = context.surveyId;
    if (!$("survey-management-view").dataset.bound) {
      bindEvents();
      $("survey-management-view").dataset.bound = "true";
    }
    await openResponse(context.responseId);
  }

  async function renderResponse(mode) {
    const response = state.selectedResponse;
    const detail = $("survey-response-detail");
    if (mode === "raw") {
      const raw = await api(
        `${apiBase}/${state.selectedSurvey}/responses/${response.id}/raw`
      );
      detail.innerHTML = `<pre class="survey-raw-view">${escapeHtml(JSON.stringify(raw, null, 2))}</pre>`;
      return;
    }
    if (mode === "markdown") {
      const markdown = await api(
        `${apiBase}/${state.selectedSurvey}/responses/${response.id}/markdown`,
        {},
        "text"
      );
      detail.innerHTML = `<pre class="survey-raw-view">${escapeHtml(markdown)}</pre>`;
      return;
    }
    const questions = response.schema_json.sections.flatMap((section) =>
      section.questions.map((question) => ({
        ...question,
        section: section.title,
      }))
    );
    detail.innerHTML = `
      <div class="d-flex flex-wrap gap-3 mb-3">
        <span>${statusBadge(response.status)}</span>
        <span class="text-secondary">${escapeHtml(t("version"))} ${response.survey_version}</span>
        <span class="text-secondary">${escapeHtml(response.response_code)}</span>
      </div>
      <div class="table-responsive"><table class="table"><thead><tr><th>${escapeHtml(t("question"))}</th><th>${escapeHtml(t("answer"))}</th></tr></thead><tbody>
        ${questions.map((question) => {
          const answer = response.answers_jsonb?.[question.id];
          return `<tr><td><div class="fw-semibold">${escapeHtml(question.label)}</div><small class="text-secondary">${escapeHtml(question.section)}</small></td><td>${escapeHtml(Array.isArray(answer) ? answer.join(", ") : answer ?? "—")}</td></tr>`;
        }).join("")}
      </tbody></table></div>`;
  }

  async function loadAnalytics() {
    const surveyId = $("survey-analytics-picker").value;
    if (!surveyId) {
      $("survey-analytics-summary").innerHTML = "";
      $("survey-question-analytics").innerHTML = "";
      return;
    }
    const [summary, questions] = await Promise.all([
      api(`${apiBase}/${surveyId}/report`),
      api(`${apiBase}/${surveyId}/report/questions`),
    ]);
    $("survey-analytics-summary").innerHTML = [
      [t("surveyTotalSessions"), summary.total_sessions],
      [t("surveySubmittedCount"), summary.submitted_responses],
      [t("surveyCompletion"), summary.completion_rate == null ? "—" : `${summary.completion_rate.toFixed(1)}%`],
      [t("surveyAverageCompletion"), formatDuration(summary.average_completion_seconds)],
    ].map(([label, value]) => `
      <div class="col-6 col-xl-3"><div class="card h-100"><div class="card-body"><div class="small text-secondary">${label}</div><div class="h3 mb-0 mt-2">${value}</div></div></div></div>`
    ).join("");
    $("survey-question-analytics").innerHTML = questions.items.map((question) => `
      <div class="col-12 col-xl-6">
        <div class="card h-100"><div class="card-body">
          <div class="small text-primary fw-semibold">${escapeHtml(question.id)} · ${escapeHtml(question.type)}</div>
          <h3 class="h6 mt-1">${escapeHtml(question.label)}</h3>
          ${question.distribution ? question.distribution.map((item) => `
            <div class="mb-2">
              <div class="d-flex justify-content-between gap-2 small"><span>${escapeHtml(item.option)}</span><span>${item.count} (${item.percentage.toFixed(1)}%)</span></div>
              <div class="progress survey-progress"><div class="progress-bar" style="width:${item.percentage}%"></div></div>
            </div>`).join("") : `
              <p class="text-secondary mb-1">${escapeHtml(t("surveyQuestionResponses", {count: question.response_count || 0}))}</p>
              ${question.type === "number" ? `<div class="small">${escapeHtml(t("surveyQuestionAverage", {average: question.average ?? "—", minimum: question.minimum ?? "—", maximum: question.maximum ?? "—"}))}</div>` : ""}`}
        </div></div>
      </div>`).join("");
  }

  function activateTab(name) {
    LeoAdminDom.all("[data-survey-tab]").forEach((button) => {
      button.classList.toggle("active", button.dataset.surveyTab === name);
    });
    LeoAdminDom.all("[data-survey-panel]").forEach((panel) => {
      panel.classList.toggle("d-none", panel.dataset.surveyPanel !== name);
    });
    if (name === "responses") loadResponses().catch(handleError);
    if (name === "analytics") loadAnalytics().catch(handleError);
  }

  function handleError(error) {
    console.error("Survey management operation failed:", error);
    setError(error.message || t("surveyOperationFailed"));
    setLoading(false);
  }

  function toast(message) {
    const toastElement = $("app-toast");
    const toastBody = $("app-toast-body");
    if (!toastElement || !toastBody || typeof bootstrap === "undefined") return;
    toastBody.textContent = message;
    bootstrap.Toast.getOrCreateInstance(toastElement).show();
  }

  async function refresh(quiet = false) {
    if (activeRefresh) return activeRefresh;
    setError();
    if (!quiet) setLoading(true);
    activeRefresh = (async () => {
      try {
        await Promise.all([loadOverview(), loadSurveys()]);
        state.loaded = true;
      } finally {
        activeRefresh = null;
        if (!quiet) setLoading(false);
      }
    })();
    return activeRefresh;
  }

  function scheduleRefresh() {
    if (refreshTimer) window.clearInterval(refreshTimer);
    refreshTimer = window.setInterval(() => {
      const view = $("survey-management-view");
      if (!view.classList.contains("d-none") && !document.hidden) {
        refresh(true).catch(handleError);
      }
    }, 15000);
  }

  function bindEvents() {
    $("survey-create-button").addEventListener("click", () => openEditor().catch(handleError));
    $("survey-list-filter").addEventListener("submit", (event) => {
      event.preventDefault();
      state.page = 1;
      loadSurveys().catch(handleError);
    });
    $("survey-page-previous").addEventListener("click", () => {
      state.page = Math.max(1, state.page - 1);
      loadSurveys().catch(handleError);
    });
    $("survey-page-next").addEventListener("click", () => {
      state.page += 1;
      loadSurveys().catch(handleError);
    });
    LeoAdminDom.all("[data-survey-tab]").forEach((button) => {
      button.addEventListener("click", () => activateTab(button.dataset.surveyTab));
    });
    $("survey-response-picker").addEventListener("change", () => loadResponses().catch(handleError));
    $("survey-analytics-picker").addEventListener("change", () => loadAnalytics().catch(handleError));
    $("survey-editor-form").addEventListener("submit", (event) => {
      event.preventDefault();
      saveEditor(false).catch(handleError);
    });
    $("survey-editor-publish").addEventListener("click", () => saveEditor(true).catch(handleError));
    $("survey-editor-preview-button").addEventListener("click", () => {
      bootstrap.Tab.getOrCreateInstance($("survey-preview-tab")).show();
      renderEditorPreview();
    });
    $("survey-preview-tab").addEventListener("shown.bs.tab", renderEditorPreview);
    LeoAdminDom.all("[data-survey-response-mode]").forEach((button) => {
      button.addEventListener("click", () => {
        LeoAdminDom.all("[data-survey-response-mode]").forEach((item) => item.classList.toggle("active", item === button));
        renderResponse(button.dataset.surveyResponseMode).catch(handleError);
      });
    });
    $("survey-report-download").addEventListener("click", async () => {
      const surveyId = $("survey-analytics-picker").value;
      if (!surveyId) return;
      try {
        const markdown = await api(`${apiBase}/${surveyId}/report.md`, {}, "text");
        const url = URL.createObjectURL(new Blob([markdown], {type: "text/markdown"}));
        const link = document.createElement("a");
        link.href = url;
        link.download = `survey-${surveyId}-report.md`;
        link.click();
        URL.revokeObjectURL(url);
      } catch (error) {
        handleError(error);
      }
    });
  }

  window.LeoSurveyManagement = {
    async show(context) {
      Object.assign(state, context);
      if (!$("survey-management-view").dataset.bound) {
        bindEvents();
        $("survey-management-view").dataset.bound = "true";
      }
      $("survey-create-button").classList.toggle("d-none", !state.canManage);
      try {
        await refresh();
        scheduleRefresh();
      } catch (error) {
        handleError(error);
      }
    },
    openResponse: openLinkedResponse,
  };

  document.addEventListener("visibilitychange", () => {
    const view = $("survey-management-view");
    if (!document.hidden && !view.classList.contains("d-none")) {
      refresh(true).catch(handleError);
    }
  });
    }
  }

  window.LeoSurveyManagementController = SurveyManagementController;
  new SurveyManagementController().start();
})();
