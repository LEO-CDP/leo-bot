(() => {
  "use strict";

  class ManagementActionsController {
    constructor({
      state,
      dom,
      api,
      apiBase,
      translate,
      render,
      toast,
      ownership,
      responsibleTeamLabel,
      localDateTimeValue,
      loadExecutiveWorkspace,
      renderExecutiveBrief,
      bindExecutiveBriefActions,
    }) {
      this.state = state;
      this.dom = dom;
      this.api = api;
      this.apiBase = apiBase;
      this.t = translate;
      this.render = render;
      this.toast = toast;
      this.ownership = ownership;
      this.responsibleTeamLabel = responsibleTeamLabel;
      this.localDateTimeValue = localDateTimeValue;
      this.loadExecutiveWorkspace = loadExecutiveWorkspace;
      this.renderExecutiveBrief = renderExecutiveBrief;
      this.bindExecutiveBriefActions = bindExecutiveBriefActions;
      this.teamChoices = [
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
    }

    element(id) {
      return this.dom.byId(id);
    }

    async open(mode, kindOrAction = null) {
      await this.ownership.ensureUsers();
      const modalElement = this.element("management-action-modal");
      const editFields = this.element("management-action-edit-fields");
      const resolutionFields = this.element("management-action-resolution-fields");
      const submit = this.element("management-action-submit");
      const actionId = this.element("management-action-id");
      const titleInput = this.element("management-action-title");
      const descriptionInput = this.element("management-action-description");
      const ownerInput = this.element("management-action-owner");
      const ownerUnitInput = this.element("management-action-owner-unit");
      const priorityInput = this.element("management-action-priority");
      const dueInput = this.element("management-action-due");
      const resolutionInput = this.element("management-action-resolution");
      const sourceKindInput = this.element("management-action-source-kind");
      const action = typeof kindOrAction === "string" ? null : kindOrAction;

      ownerUnitInput.replaceChildren();
      ownerUnitInput.append(new Option(this.t("notSet"), ""));
      this.teamChoices.forEach(team => {
        ownerUnitInput.append(new Option(
          this.responsibleTeamLabel(team),
          team
        ));
      });
      this.ownership.populateSelect(ownerInput, "", true);

      const legacyOwnerUnit = action?.owner_unit
        || (mode === "create" ? "Executive Office" : "");
      if (legacyOwnerUnit && !this.teamChoices.includes(legacyOwnerUnit)) {
        ownerUnitInput.append(new Option(
          `${this.responsibleTeamLabel(legacyOwnerUnit)} (${this.t("existingValue")})`,
          legacyOwnerUnit
        ));
      }

      this.element("management-action-mode").value = mode;
      actionId.value = action?.id || "";
      resolutionInput.value = action?.resolution || "";
      resolutionInput.required = mode === "resolved";
      editFields.classList.toggle(
        "d-none",
        mode === "resolved" || mode === "cancelled"
      );
      resolutionFields.classList.toggle(
        "d-none",
        mode === "create" || mode === "edit"
      );
      ownerInput.required = mode === "create" || mode === "edit";
      sourceKindInput.value =
        action?.source_kind
        || (typeof kindOrAction === "string" ? kindOrAction : "executive-brief");

      if (mode === "create") {
        const isRisk = kindOrAction === "risk";
        titleInput.value = isRisk
          ? (this.state.language === "vi"
            ? "Rà soát rủi ro chính từ bản tin điều hành"
            : "Review key executive-brief risks")
          : (this.state.language === "vi"
            ? "Xử lý các quyết định cần đưa ra"
            : "Resolve decisions required by the executive brief");
        descriptionInput.value = isRisk
          ? this.t("keyRisks")
          : this.t("decisionsRequired");
        this.ownership.populateSelect(
          ownerInput,
          this.state.userSubject,
          true
        );
        ownerUnitInput.value = "Executive Office";
        priorityInput.value = isRisk ? "high" : "medium";
        dueInput.value = "";
        this.element("management-action-modal-eyebrow").textContent =
          this.t("executiveBrief");
        this.element("management-action-modal-title").textContent =
          this.t("createManagementAction");
        submit.innerHTML = this.render("button-content", {
          icon: "bi-plus-lg",
          label: this.t("createManagementAction"),
        });
      } else if (mode === "edit" && action) {
        titleInput.value = action.title || "";
        descriptionInput.value = action.description || "";
        this.ownership.populateSelect(
          ownerInput,
          action.owner_subject || "",
          true
        );
        ownerUnitInput.value = action.owner_unit || "";
        priorityInput.value = action.priority || "medium";
        dueInput.value = this.localDateTimeValue(action.due_at);
        this.element("management-action-modal-eyebrow").textContent =
          this.t("actions");
        this.element("management-action-modal-title").textContent =
          this.t("editManagementAction");
        submit.innerHTML = this.render("button-content", {
          icon: "bi-check2",
          label: this.t("managementActionSaved"),
        });
      } else if (mode === "resolved" || mode === "cancelled") {
        this.element("management-action-modal-eyebrow").textContent =
          mode === "resolved" ? this.t("resolveAction") : this.t("cancelAction");
        this.element("management-action-modal-title").textContent =
          mode === "resolved"
            ? this.t("resolveManagementAction")
            : this.t("cancelManagementAction");
        this.element("management-action-resolution-title").textContent =
          action?.title || "";
        this.element("management-action-resolution-copy").textContent =
          mode === "resolved"
            ? this.t("resolutionSummary")
            : this.t("cancelManagementAction");
        submit.className =
          mode === "resolved"
            ? "btn btn-success"
            : "btn btn-outline-danger";
        submit.innerHTML = this.render("button-content", {
          icon: mode === "resolved" ? "bi-check2" : "bi-x-lg",
          label:
            mode === "resolved"
              ? this.t("resolveAction")
              : this.t("cancelAction"),
        });
      }

      if (mode === "create" || mode === "edit") {
        submit.className = "btn btn-primary";
      }
      bootstrap.Modal.getOrCreateInstance(modalElement).show();
      window.requestAnimationFrame(() => {
        if (mode === "resolved" || mode === "cancelled") {
          resolutionInput.focus();
        } else {
          titleInput.focus();
        }
      });
    }

    async submit(event) {
      event.preventDefault();
      const mode = this.element("management-action-mode").value;
      const actionId = this.element("management-action-id").value;
      const resolutionInput = this.element("management-action-resolution");
      const submit = this.element("management-action-submit");
      submit.disabled = true;
      try {
        if (mode === "create") {
          const dueValue = this.element("management-action-due").value;
          await this.api(`${this.apiBase}/executive/management-actions`, {
            method: "POST",
            body: JSON.stringify({
              title: this.element("management-action-title").value.trim(),
              description:
                this.element("management-action-description").value.trim()
                || null,
              owner_subject:
                this.element("management-action-owner").value.trim()
                || null,
              owner_unit:
                this.element("management-action-owner-unit").value.trim()
                || null,
              priority: this.element("management-action-priority").value,
              due_at: dueValue ? new Date(dueValue).toISOString() : null,
              source_ref: {
                kind: this.element("management-action-source-kind").value,
                source: "executive-brief",
              },
            }),
          });
          this.toast(this.t("actionCreated"));
        } else if (mode === "edit") {
          const dueValue = this.element("management-action-due").value;
          const action = this.state.executiveActions.find(
            item => item.id === actionId
          );
          await this.api(
            `${this.apiBase}/executive/management-actions/${encodeURIComponent(actionId)}`,
            {
              method: "PATCH",
              body: JSON.stringify({
                status: action?.status || "open",
                ...(action?.status === "resolved"
                  ? {resolution: action.resolution || null}
                  : {}),
                title: this.element("management-action-title").value.trim(),
                description:
                  this.element("management-action-description").value.trim()
                  || null,
                owner_subject:
                  this.element("management-action-owner").value.trim()
                  || null,
                owner_unit:
                  this.element("management-action-owner-unit").value.trim()
                  || null,
                priority: this.element("management-action-priority").value,
                due_at: dueValue ? new Date(dueValue).toISOString() : null,
              }),
            }
          );
          this.toast(this.t("managementActionSaved"));
        } else {
          const resolution = resolutionInput.value.trim();
          if (mode === "resolved" && !resolution) {
            resolutionInput.focus();
            return;
          }
          await this.api(
            `${this.apiBase}/executive/management-actions/${encodeURIComponent(actionId)}`,
            {
              method: "PATCH",
              body: JSON.stringify({
                status: mode,
                resolution: resolution || null,
              }),
            }
          );
          this.toast(
            mode === "resolved"
              ? this.t("actionResolved")
              : this.t("actionCancelled")
          );
        }
        bootstrap.Modal
          .getOrCreateInstance(this.element("management-action-modal"))
          .hide();
        await this.loadExecutiveWorkspace();
      } catch (error) {
        this.toast(error.message, "danger");
      } finally {
        submit.disabled = false;
      }
    }

    async changeStatus(actionId, status) {
      if (status === "resolved" || status === "cancelled") {
        const action = this.state.executiveActions.find(
          item => item.id === actionId
        );
        await this.open(status, action);
        return;
      }
      try {
        await this.api(
          `${this.apiBase}/executive/management-actions/${encodeURIComponent(actionId)}`,
          {
            method: "PATCH",
            body: JSON.stringify({status}),
          }
        );
        this.toast(
          status === "in_progress"
            ? this.t("actionStarted")
            : this.t("managementActionSaved")
        );
        await this.loadExecutiveWorkspace();
      } catch (error) {
        this.toast(error.message, "danger");
      }
    }

    setFilter(filter) {
      this.state.managementActionFilter = filter;
      if (this.state.executiveBriefData) {
        const content = this.element("executive-content");
        content.innerHTML = this.renderExecutiveBrief(
          this.state.executiveBriefData
        );
        this.bindExecutiveBriefActions(content);
      }
    }
  }

  window.LeoDashboardManagementActions = ManagementActionsController;
})();
