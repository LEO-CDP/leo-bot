(() => {
  "use strict";

  class KnowledgeSourceController {
    constructor({state, dom, api, apiBase, translate, escapeHtml, humanize, canAccess, canManage}) {
      this.state = state;
      this.dom = dom;
      this.api = api;
      this.apiBase = apiBase;
      this.t = translate;
      this.escapeHtml = escapeHtml;
      this.humanize = humanize;
      this.canAccess = canAccess;
      this.canManage = canManage || (() => false);
    }

    icon(sourceType) {
      return {
        book_summary: "bi-book",
        ebook: "bi-book",
        textbook: "bi-book",
        course_lecture: "bi-mortarboard",
        presentation_slides: "bi-easel",
        manual: "bi-journal-text",
        faq: "bi-question-circle",
        policy_document: "bi-shield-check",
        white_paper: "bi-file-earmark-text",
        news_article: "bi-newspaper",
        image: "bi-image",
        property_listing: "bi-house",
        project_brochure: "bi-buildings",
        floor_plan: "bi-map",
        property_valuation: "bi-currency-dollar",
        market_analysis: "bi-bar-chart-line",
        sales_contract: "bi-file-earmark-check",
        lease_agreement: "bi-file-earmark-lock",
        zoning_approval: "bi-map-fill",
        construction_spec: "bi-tools",
        handover_document: "bi-box-arrow-in-right",
        hotel_property_profile: "bi-building",
        room_inventory: "bi-door-open",
        travel_itinerary: "bi-signpost-split",
        tour_package: "bi-compass",
        reservation_policy: "bi-calendar-check",
        guest_review: "bi-chat-square-heart",
        hospitality_sop: "bi-person-workspace",
        destination_guide: "bi-geo-alt",
        homestay_guesthouse_profile: "bi-house-heart",
        restaurant_profile: "bi-cup-hot",
        cafe_bar_profile: "bi-cup-straw",
        banquet_service: "bi-calendar2-event",
        travel_agency_profile: "bi-briefcase",
        travel_transport: "bi-airplane",
        amusement_park_profile: "bi-balloon",
        spa_wellness_profile: "bi-droplet",
        cruise_profile: "bi-water",
        event_service: "bi-calendar-event",
        course_syllabus: "bi-list-columns",
        lesson_plan: "bi-journal-check",
        lecture_notes: "bi-pencil-square",
        exam_paper: "bi-clipboard-check",
        student_handbook: "bi-person-vcard",
        admissions_guide: "bi-person-plus",
        curriculum: "bi-diagram-3",
        training_material: "bi-mortarboard",
        report_analytics: "bi-file-earmark-bar-graph",
        uploaded_document: "bi-file-earmark-text",
        web_page: "bi-globe2",
        research_paper: "bi-mortarboard",
        knowledge_base_article: "bi-journal-richtext",
        dataset: "bi-table",
        code_repository: "bi-git",
        api_documentation: "bi-braces",
        meeting_transcript: "bi-mic",
        video_transcript: "bi-camera-video",
        audio_transcript: "bi-headphones",
      }[sourceType] || "bi-file-earmark-text";
    }

    subtitle(source) {
      return this.localized(source, "description")
        || source.metadata?.document?.file_name
        || source.owner_unit
        || (source.code_name ? this.humanize(source.code_name) : "")
        || this.humanize(source.source_type || "uploaded_document");
    }

    visibleSources() {
      const query = this.element("enterprise-source-search")
        .value.trim().toLocaleLowerCase();
      return this.state.enterpriseKnowledge.items.filter(source => [
        this.sourceName(source),
        source.code_name,
        source.source_type,
        this.subtitle(source),
      ].some(value => String(value || "").toLocaleLowerCase().includes(query)));
    }

    renderSelection() {
      const {items, selectedIds} = this.state.enterpriseKnowledge;
      const selected = items.filter(item => selectedIds.has(String(item.id)));
      const allSelected = items.length > 0 && selected.length === items.length;
      this.element("enterprise-source-toggle-label").textContent = !items.length || allSelected
        ? this.t("allKnowledgeSources")
        : this.t("selectedKnowledgeSources", {count: selected.length});
      this.element("enterprise-source-toggle-count").textContent = String(items.length);
      this.element("enterprise-knowledge-active-count").textContent = String(items.length);
      this.element("enterprise-knowledge-selected-count").textContent = String(selected.length);
      this.element("enterprise-knowledge-summary-subtitle").textContent = items.length
        ? this.t("knowledgeSourcesSelectedHint", {count: selected.length})
        : this.t("knowledgeSourcesChatHint");

      const chips = selected.slice(0, 3).map(source => {
        const chip = this.dom.create("span", {
          class: "enterprise-selected-source-chip",
          title: this.sourceName(source),
        });
        this.dom.select(chip).html(
            `<i class="bi ${this.sourceIcon(source)}" aria-hidden="true"></i>`
        );
          chip.append(document.createTextNode(this.sourceName(source)));
        return chip;
      });
      if (selected.length > 3) {
        const more = this.dom.create("span", {class: "enterprise-selected-source-more"});
        more.textContent = `+${selected.length - 3}`;
        chips.push(more);
      }
      this.dom.select(this.element("enterprise-selected-sources")).empty().append(chips);
      this.element("enterprise-chat-send").disabled = (
        this.state.enterpriseKnowledge.loaded
        && items.length > 0
        && selected.length === 0
      );
    }

    renderPicker() {
      const knowledge = this.state.enterpriseKnowledge;
      const list = this.element("enterprise-source-list");
      const visible = this.visibleSources();
      const query = this.element("enterprise-source-search").value.trim();
      if (knowledge.loading) {
        list.innerHTML = `<div class="enterprise-source-state"><span class="spinner-border spinner-border-sm text-primary" aria-hidden="true"></span><span>${this.escapeHtml(this.t("loadingKnowledgeSources"))}</span></div>`;
      } else if (knowledge.error) {
        list.innerHTML = `<div class="enterprise-source-state enterprise-source-state-error"><i class="bi bi-exclamation-triangle" aria-hidden="true"></i><span>${this.escapeHtml(knowledge.error)}</span></div>`;
      } else if (!visible.length) {
        list.innerHTML = `<div class="enterprise-source-state"><i class="bi bi-search" aria-hidden="true"></i><span>${this.escapeHtml(query ? this.t("noKnowledgeSourcesMatch") : this.t("noActiveKnowledgeSources"))}</span></div>`;
      } else {
        list.innerHTML = visible.map(source => {
          const id = String(source.id);
          const isData = source.kind === "data";
          return `
            <label class="enterprise-source-option ${isData ? "enterprise-source-option-data" : ""}">
              <input class="form-check-input" type="checkbox" value="${this.escapeHtml(id)}" ${knowledge.draftIds.has(id) ? "checked" : ""}>
              <span class="enterprise-source-option-icon"><i class="bi ${this.sourceIcon(source)}" aria-hidden="true"></i></span>
              <span class="min-w-0">
                <strong>${this.escapeHtml(this.sourceName(source))}</strong>
                <small>${this.escapeHtml(this.subtitle(source))}</small>
              </span>
              <span class="enterprise-source-status ${isData ? "enterprise-source-status-data" : ""}"><i class="bi bi-circle-fill" aria-hidden="true"></i>${this.escapeHtml(this.t(isData ? "liveData" : "active"))}</span>
            </label>`;
        }).join("");
      }

      const checkedVisible = visible.filter(source =>
        knowledge.draftIds.has(String(source.id))
      ).length;
      const selectAll = this.element("enterprise-source-select-all");
      selectAll.checked = visible.length > 0 && checkedVisible === visible.length;
      selectAll.indeterminate = checkedVisible > 0 && checkedVisible < visible.length;
      selectAll.disabled = knowledge.loading || Boolean(knowledge.error) || !visible.length;
      this.element("enterprise-source-selection-count").textContent = this.t(
        "knowledgeSourcesSelected",
        {count: knowledge.draftIds.size}
      );
      this.element("enterprise-source-apply").disabled =
        knowledge.draftIds.size === 0 || knowledge.loading;
      this.element("enterprise-source-manage").classList.toggle(
        "d-none",
        !this.canManage()
      );
    }

    setPickerOpen(open) {
      const picker = this.element("enterprise-source-picker");
      const willOpen = typeof open === "boolean"
        ? open
        : picker.classList.contains("d-none");
      picker.classList.toggle("d-none", !willOpen);
      this.element("enterprise-source-toggle").setAttribute(
        "aria-expanded",
        String(willOpen)
      );
      if (willOpen) {
        this.state.enterpriseKnowledge.draftIds = new Set(
          this.state.enterpriseKnowledge.selectedIds
        );
        void this.load({force: true, preserveSelection: true});
        this.dom.select("#enterprise-source-search").trigger("focus");
      }
    }

    toggleAll(checked) {
      this.visibleSources().forEach(source => {
        const id = String(source.id);
        if (checked) this.state.enterpriseKnowledge.draftIds.add(id);
        else this.state.enterpriseKnowledge.draftIds.delete(id);
      });
      this.renderPicker();
    }

    setDraft(id, checked) {
      if (checked) this.state.enterpriseKnowledge.draftIds.add(id);
      else this.state.enterpriseKnowledge.draftIds.delete(id);
      this.renderPicker();
    }

    apply() {
      const knowledge = this.state.enterpriseKnowledge;
      knowledge.selectedIds = new Set(
        knowledge.draftIds
      );
      knowledge.documentScoped = true;
      this.setPickerOpen(false);
      this.renderSelection();
    }

    async load({force = false, preserveSelection = true} = {}) {
      if (!this.canAccess()) return;
      const knowledge = this.state.enterpriseKnowledge;
      if (knowledge.loading || (knowledge.loaded && !force)) {
        this.renderSelection();
        return;
      }
      const previousSelectedIds = preserveSelection
        ? new Set(knowledge.selectedIds)
        : null;
      const previousDraftIds = preserveSelection
        ? new Set(knowledge.draftIds)
        : null;
      const hasSelectionState = (
        knowledge.loaded
        || knowledge.selectedIds.size > 0
        || knowledge.draftIds.size > 0
      );
      knowledge.loading = true;
      knowledge.error = "";
      this.renderPicker();
      try {
        const result = await this.api(`${this.apiBase}/enterprise-chat/sources`);
        knowledge.items = result.items || [];
        const itemIds = new Set(
          knowledge.items.map(source => String(source.id))
        );
        if (force && preserveSelection && hasSelectionState) {
          knowledge.selectedIds = new Set(
            [...previousSelectedIds].filter(id => itemIds.has(id))
          );
          knowledge.draftIds = new Set(
            [...previousDraftIds].filter(id => itemIds.has(id))
          );
        } else {
          knowledge.selectedIds = new Set(itemIds);
          knowledge.draftIds = new Set(itemIds);
          knowledge.documentScoped = false;
        }
        knowledge.loaded = true;
      } catch (error) {
        knowledge.error = this.t("knowledgeSourcesLoadFailed", {message: error.message});
      } finally {
        knowledge.loading = false;
        this.renderSelection();
        this.renderPicker();
      }
    }

    async refresh() {
      return this.load({force: true, preserveSelection: true});
    }

    element(id) {
      return this.dom.byId(id);
    }

    localized(source, field) {
      if (this.state.language === "vi" && source[`${field}_vi`]) {
        return source[`${field}_vi`];
      }
      return source[field] || "";
    }

    sourceName(source) {
      return this.localized(source, "name");
    }

    sourceIcon(source) {
      return source.icon || this.icon(source.source_type);
    }
  }

  window.LeoEnterpriseKnowledgeSourceController = KnowledgeSourceController;
})();
