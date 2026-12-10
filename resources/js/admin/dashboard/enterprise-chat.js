(() => {
  "use strict";

  class EnterpriseChatController {
    constructor({
      state,
      dom,
      api,
      apiBase,
      userRoles,
      translate,
      humanize,
      clearError,
      showError,
    }) {
      this.state = state;
      this.dom = dom;
      this.api = api;
      this.apiBase = apiBase;
      this.userRoles = userRoles;
      this.t = translate;
      this.humanize = humanize;
      this.clearError = clearError;
      this.showError = showError;
    }

    renderMarkdown(markdown) {
      const source = typeof markdown === "string" ? markdown : String(markdown ?? "");
      if (!window.marked?.parse) return source;
      const fragment = new DOMParser().parseFromString(
        marked.parse(source, {gfm: true, breaks: true}),
        "text/html"
      );
      this.dom.select(
        "script, iframe, object, embed, style, form, input, button",
        fragment
      ).remove();
      this.dom.select("*", fragment).each((_, node) => {
        [...node.attributes].forEach(attribute => {
          const name = attribute.name.toLowerCase();
          const value = attribute.value.trim().toLowerCase();
          if (
            name.startsWith("on")
            || name === "srcdoc"
            || name === "style"
            || (["href", "src"].includes(name) && value.startsWith("javascript:"))
          ) {
            node.removeAttribute(attribute.name);
          }
        });
      });
      this.dom.select("a", fragment).attr({
        target: "_blank",
        rel: "noopener noreferrer",
      });
      return fragment.body;
    }

    agentLabel(agentType) {
      return this.t({
        executive_overview: "executiveOverview",
        sales_project_performance: "salesProjectPerformance",
        projects_inventory: "agentProjectsInventory",
        unit_inventory: "unitInventory",
        investment_deals: "agentInvestmentDeals",
        legal_entities: "agentLegalEntities",
        business_kpis: "agentBusinessKpis",
        profiles: "customerProfile",
        surveys: "surveys",
      }[agentType] || "internalDataAgent");
    }

    appendMessage(role, text, evidence = [], agentType = "auto") {
      const article = document.createElement("article");
      article.className = `enterprise-message enterprise-message-${role}${agentType === "auto" ? "" : ` enterprise-agent-${agentType}`}`;
      const meta = document.createElement("div");
      meta.className = "enterprise-message-meta";
      const author = document.createElement("span");
      author.textContent = role === "user" ? this.t("you") : "LEO";
      const channel = document.createElement("span");
      channel.textContent = role === "user"
        ? this.t("executiveWorkspaceLabel", {role: this.state.role})
        : this.agentLabel(agentType);
      meta.append(author, channel);

      const body = document.createElement("div");
      body.className = "enterprise-message-body";
      if (role === "assistant") {
        const rendered = this.renderMarkdown(text);
        if (typeof rendered === "string") body.textContent = rendered;
        else while (rendered.firstChild) body.appendChild(rendered.firstChild);
      } else {
        body.textContent = text;
      }
      article.append(meta, body);

      if (role === "assistant" && evidence.length) {
        article.appendChild(this.createEvidence(evidence));
      }
      const messages = this.dom.byId("enterprise-chat-messages");
      messages.classList.add("has-conversation");
      messages.appendChild(article);
      messages.scrollTop = messages.scrollHeight;
      return article;
    }

    createEvidence(evidence) {
      const details = this.dom.create("details", {class: "enterprise-evidence"});
      const summary = this.dom.create("summary");
      summary.textContent = this.t("evidenceReferences", {count: evidence.length});
      const list = this.dom.create("ul", {class: "enterprise-evidence-list"});
      evidence.forEach(item => {
        const row = this.dom.create("li", {
          class: "enterprise-evidence-item card border-0",
        });
        row.innerHTML = `
          <div class="card-body p-2 d-flex align-items-start gap-2">
            <span class="enterprise-evidence-reference"></span>
            <div class="min-w-0 flex-grow-1">
              <strong></strong>
              <span class="enterprise-evidence-source badge text-bg-light border"></span>
              <p></p>
            </div>
          </div>`;
        this.dom.one(".enterprise-evidence-reference", row).textContent = item.reference;
        this.dom.one("strong", row).textContent = item.title;
        this.dom.one(".enterprise-evidence-source", row).textContent =
          item.resource ? this.humanize(item.resource) : this.humanize(item.kind);
        this.dom.one("p", row).textContent = item.snippet || "";
        list.appendChild(row);
      });
      details.append(summary, list);
      return details;
    }

    appendLoading(agentType = "auto") {
      const article = this.appendMessage("assistant", "", [], agentType);
      article.setAttribute("aria-busy", "true");
      const body = this.dom.one(".enterprise-message-body", article);
      body.classList.add("enterprise-message-loading");
      body.innerHTML = `
        <span class="spinner-border spinner-border-sm text-primary" aria-hidden="true"></span>
        <span></span>`;
      this.dom.one("span:last-child", body).textContent =
        this.t("consultingInternalData");
      return article;
    }

    async send(agentType = "auto") {
      const input = this.dom.byId("enterprise-chat-input");
      const button = this.dom.byId("enterprise-chat-send");
      const question = input.value.trim();
      if (!question || button.disabled) return;
      this.clearError();
      this.appendMessage("user", question);
      input.value = "";
      delete input.dataset.questionId;
      input.dispatchEvent(new Event("input", {bubbles: true}));
      button.disabled = true;
      this.dom.byId("enterprise-chat-form").setAttribute("aria-busy", "true");
      const loading = this.appendLoading(agentType);
      try {
        const result = await this.api(`${this.apiBase}/enterprise-chat`, {
          method: "POST",
          body: JSON.stringify({
            question,
            language: this.state.language,
            agent_type: agentType,
            role: this.userRoles.includes(this.state.role)
              ? this.state.role
              : undefined,
            source_ids: this.state.enterpriseKnowledge.items.length
              ? [...this.state.enterpriseKnowledge.selectedIds]
              : undefined,
            question_id: input.dataset.questionId || undefined,
          }),
        });
        loading.remove();
        this.appendMessage(
          "assistant",
          result.answer,
          result.evidence || [],
          result.agent_type
        );
      } catch (error) {
        loading.remove();
        const message = this.t("enterpriseChatFailed", {message: error.message});
        const article = this.appendMessage("assistant", message);
        article.classList.add("enterprise-message-error");
        this.showError(message);
      } finally {
        button.disabled = false;
        this.dom.byId("enterprise-chat-form").removeAttribute("aria-busy");
        input.focus();
      }
    }

    startNew() {
      const messages = this.dom.byId("enterprise-chat-messages");
      this.dom.all(".enterprise-message", messages).forEach(message => message.remove());
      messages.classList.remove("has-conversation");
      this.dom.byId("enterprise-chat-input").value = "";
      this.dom.byId("enterprise-chat-input").dispatchEvent(
        new Event("input", {bubbles: true})
      );
      this.clearError();
      this.dom.byId("enterprise-chat-input").focus();
    }
  }

  window.LeoEnterpriseChatController = EnterpriseChatController;
})();
