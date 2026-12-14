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
  let previewRequestSequence = 0;
  let previewTimer = null;

  const $ = window.LeoAdminDom.byId.bind(window.LeoAdminDom);
  const asText = (value) => String(value ?? "").replaceAll("_", " ");
  const t = (key, parameters = {}) =>
    window.LeoDashboardI18n?.text(state.language, key, parameters) || key;
  const humanize = (value) =>
    window.LeoDashboardI18n?.value(
      state.language,
      String(value ?? ""),
      asText(value).replace(/\b\w/g, character => character.toUpperCase())
    );
  const templates = new Map();
  const template = (name) => {
    if (templates.has(name)) return templates.get(name);
    if (!window.Handlebars) throw new Error("Handlebars is unavailable.");
    const compiled = window.Handlebars.templates?.[`survey-template-${name}`];
    if (!compiled) throw new Error(`Missing survey template: ${name}`);
    templates.set(name, compiled);
    return compiled;
  };
  const render = (name, context = {}) => template(name)(context);

  window.Handlebars.registerPartial(
    "surveyStatusBadge",
    template("status-badge")
  );
  window.Handlebars.registerPartial(
    "surveyPreviewQuestion",
    template("preview-question")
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

  function statusBadgeContext(status) {
    const colors = {
      draft: "secondary",
      published: "success",
      archived: "dark",
      submitted: "success",
      in_progress: "warning",
      abandoned: "secondary",
    };
    return {
      statusClass: colors[status] || "secondary",
      statusText: humanize(status),
    };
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
    body.innerHTML = render("rows", {
      surveys: result.items.map((survey) => ({
        id: survey.id,
        name: survey.name,
        description: survey.description || "",
        code: survey.code,
        publicSlug: survey.public_slug || survey.code,
        qrTitle: survey.qr_label || survey.name,
        surveyType: humanize(survey.survey_type),
        ...statusBadgeContext(survey.status),
        submittedCount: survey.submitted_count,
        hasCompletionRate: survey.completion_rate != null,
        completionRate: Math.min(100, survey.completion_rate ?? 0),
        completionRateLabel: survey.completion_rate == null
          ? "—"
          : `${survey.completion_rate.toFixed(1)}%`,
        updatedAt: formatDate(survey.updated_at),
        canCopy: survey.status === "published",
        canQr: survey.status === "published" && survey.qr_enabled,
        canPublish: survey.status !== "published" && survey.status !== "archived",
        canArchive: survey.status === "published",
        canDelete: survey.status === "draft" && survey.current_version === 0,
        showArchiveDivider: survey.status === "published"
          || (survey.status === "draft" && survey.current_version === 0),
        actionsLabel: t("actions"),
        viewDetailsLabel: t("viewDetails"),
        editSurveyLabel: t("editSurveyAction"),
        copyPublicUrlLabel: t("copyPublicUrl"),
        showQrCodeLabel: t("showQrCode"),
        publishLabel: t("publish"),
        duplicateLabel: t("duplicate"),
        viewMarkdownLabel: t("viewMarkdown"),
        archiveSurveyLabel: t("archiveSurvey"),
        deleteDraftLabel: t("deleteDraft"),
      })),
    });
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
    ["survey-response-picker", "survey-analytics-picker"].forEach((id) => {
      const picker = $(id);
      const selected = picker.value;
      picker.innerHTML = render("picker-options", {
        selectSurveyLabel: t("selectSurvey"),
        surveys: state.surveys,
      });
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
          `/survey/${encodeURIComponent(button.dataset.surveySlug || button.dataset.surveyCode)}`,
          window.location.origin
        );
        url.searchParams.set("tenant", state.tenantId);
        await navigator.clipboard.writeText(url.toString());
        toast(t("publicSurveyUrlCopied"));
      } else if (action === "qr") {
        const slug = button.dataset.surveySlug;
        const url = new URL(`/survey/${encodeURIComponent(slug)}`, window.location.origin);
        url.searchParams.set("tenant", state.tenantId);
        const qrUrl = new URL(`/api/v1/public/surveys/${encodeURIComponent(slug)}/qr.png`, window.location.origin);
        qrUrl.searchParams.set("tenant", state.tenantId);
        window.LeoPublicShare.open({
          title: button.dataset.surveyQrTitle,
          url: url.toString(),
          qrUrl: qrUrl.toString(),
          filename: `${slug}-qr.png`,
        });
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
      ? render("editor-unsaved-status", {text: t("unsavedSurveyDraft")})
      : "";
    $("survey-editor-parse-error").textContent = "";
    $("survey-editor-code").disabled = false;
    if (create) {
      $("survey-editor-name").value = "";
      $("survey-editor-code").value = "";
      $("survey-editor-description").value = "";
      $("survey-editor-type").value = "assessment";
      $("survey-editor-public-slug").value = "";
      $("survey-editor-qr-label").value = "";
      $("survey-editor-qr-enabled").checked = true;
      $("survey-editor-markdown").value = await defaultMarkdown();
    } else {
      const survey = await api(`${apiBase}/${surveyId}`);
      $("survey-editor-name").value = survey.name;
      $("survey-editor-code").value = survey.code;
      $("survey-editor-code").disabled = true;
      $("survey-editor-description").value = survey.description || "";
      $("survey-editor-type").value = survey.survey_type;
      $("survey-editor-public-slug").value = survey.public_slug || survey.code;
      $("survey-editor-qr-label").value = survey.qr_label || "";
      $("survey-editor-qr-enabled").checked = survey.qr_enabled !== false;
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
      "survey-editor-public-slug",
      "survey-editor-qr-label",
      "survey-editor-qr-enabled",
      "survey-editor-markdown",
    ].forEach((id) => {
      $(id).readOnly = !state.canManage;
      $(id).disabled = !state.canManage
        && ["SELECT", "INPUT"].includes($(id).tagName)
        && $(id).type === "checkbox";
      if ($(id).tagName === "SELECT") $(id).disabled = !state.canManage;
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
      public_slug: $("survey-editor-public-slug").value.trim() || $("survey-editor-code").value.trim().toLowerCase(),
      qr_enabled: $("survey-editor-qr-enabled").checked,
      qr_label: $("survey-editor-qr-label").value.trim() || null,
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
    const markdown = $("survey-editor-markdown").value;
    const requestSequence = ++previewRequestSequence;
    if (!markdown.trim()) {
      $("survey-editor-parse-error").textContent =
        t("surveyMarkdownRequired");
      preview.innerHTML = render("message", {
        className: "alert alert-warning mb-0",
        message: t("surveyMarkdownRequired"),
      });
      return;
    }
    preview.innerHTML = render("message", {
      className: "text-secondary",
      message: t("validatingSurveyDefinition"),
    });
    try {
      const schema = await api(`${apiBase}/parse`, {
        method: "POST",
        body: JSON.stringify({
          markdown_content: markdown,
        }),
      });
      if (requestSequence !== previewRequestSequence) return;
      $("survey-editor-parse-error").textContent = "";
      preview.innerHTML = render("editor-preview", {
        title: schema.title,
        description: schema.description,
        sections: schema.sections.map((section) => ({
          title: section.title,
          questions: section.questions.map(previewQuestionContext),
        })),
      });
    } catch (error) {
      if (requestSequence !== previewRequestSequence) return;
      $("survey-editor-parse-error").textContent = error.message;
      preview.innerHTML = render("message", {
        className: "alert alert-warning mb-0",
        message: error.message,
      });
    }
  }

  function previewQuestionContext(question) {
    const isChoice = ["checkbox", "radio"].includes(question.type);
    return {
      label: question.label,
      required: question.required,
      type: question.type,
      placeholder: question.placeholder || "",
      helpText: question.help_text || "",
      options: question.options || [],
      isTextarea: question.type === "textarea",
      isChoice,
      isSelect: question.type === "select",
      isInput: !["textarea", "select"].includes(question.type) && !isChoice,
      inputType: ["email", "tel", "number"].includes(question.type)
        ? question.type
        : "text",
      selectOptionLabel: t("selectOptionShort"),
    };
  }

  async function openRawMarkdown(surveyId) {
    const markdown = await api(`${apiBase}/${surveyId}/markdown`, {}, "text");
    $("survey-response-detail").innerHTML = render("raw", {content: markdown});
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
    $("survey-responses-body").innerHTML = render("response-rows", {
      responses: result.items.map((response) => ({
        id: response.id,
        responseCode: response.response_code,
        respondentName: response.respondent_name || "—",
        respondentEmail: response.respondent_email || "—",
        ...statusBadgeContext(response.status),
        startedAt: formatDate(response.started_at),
        submittedAt: formatDate(response.submitted_at),
        duration: formatDuration(response.duration_seconds),
        viewRawLabel: t("viewRaw"),
      })),
    });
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
      detail.innerHTML = render("raw", {
        content: JSON.stringify(raw, null, 2),
      });
      return;
    }
    if (mode === "markdown") {
      const markdown = await api(
        `${apiBase}/${state.selectedSurvey}/responses/${response.id}/markdown`,
        {},
        "text"
      );
      detail.innerHTML = render("raw", {content: markdown});
      return;
    }
    const questions = response.schema_json.sections.flatMap((section) =>
      section.questions.map((question) => ({
        ...question,
        section: section.title,
      }))
    );
    detail.innerHTML = render("response-detail", {
      ...statusBadgeContext(response.status),
      versionLabel: t("version"),
      surveyVersion: response.survey_version,
      responseCode: response.response_code,
      questionLabel: t("question"),
      answerLabel: t("answer"),
      questions: questions.map((question) => {
        const answer = response.answers_jsonb?.[question.id];
        return {
          label: question.label,
          section: question.section,
          answer: Array.isArray(answer) ? answer.join(", ") : answer ?? "—",
        };
      }),
    });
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
    $("survey-analytics-summary").innerHTML = render("analytics-summary", {
      metrics: [
        {label: t("surveyTotalSessions"), value: summary.total_sessions},
        {label: t("surveySubmittedCount"), value: summary.submitted_responses},
        {
          label: t("surveyCompletion"),
          value: summary.completion_rate == null
            ? "—"
            : `${summary.completion_rate.toFixed(1)}%`,
        },
        {
          label: t("surveyAverageCompletion"),
          value: formatDuration(summary.average_completion_seconds),
        },
      ],
    });
    $("survey-question-analytics").innerHTML = render("question-analytics", {
      questions: questions.items.map((question) => ({
        id: question.id,
        type: question.type,
        label: question.label,
        hasDistribution: Boolean(question.distribution),
        distribution: (question.distribution || []).map((item) => ({
          option: item.option,
          count: item.count,
          percentage: item.percentage,
          percentageLabel: `${item.percentage.toFixed(1)}%`,
        })),
        responseCountLabel: t("surveyQuestionResponses", {
          count: question.response_count || 0,
        }),
        averageLabel: question.type === "number"
          ? t("surveyQuestionAverage", {
              average: question.average ?? "—",
              minimum: question.minimum ?? "—",
              maximum: question.maximum ?? "—",
            })
          : "",
      })),
    });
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
    $("survey-editor-markdown").addEventListener("input", () => {
      window.clearTimeout(previewTimer);
      previewTimer = window.setTimeout(renderEditorPreview, 350);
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
