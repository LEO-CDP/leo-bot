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
      renderTemplate,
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
      this.render = renderTemplate;
      this.clearError = clearError;
      this.showError = showError;
      this.messageSequence = 0;
      this.mathRenderQueue = Promise.resolve();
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
      this.dom.select("pre > code.language-mermaid", fragment).each((_, code) => {
        const pre = code.parentElement;
        const chart = document.createElement("div");
        chart.className = "enterprise-mermaid-card";
        const surface = document.createElement("div");
        surface.className = "mermaid enterprise-mermaid";
        surface.textContent = code.textContent;
        chart.appendChild(surface);
        pre.replaceWith(chart);
      });
      this.dom.select("table", fragment).each((_, table) => {
        const wrapper = document.createElement("div");
        wrapper.className = "enterprise-chat-table-wrap";
        wrapper.tabIndex = 0;
        wrapper.setAttribute("role", "region");
        wrapper.setAttribute("aria-label", "Scrollable analytics table");
        table.classList.add("enterprise-chat-table");
        table.parentNode.insertBefore(wrapper, table);
        wrapper.appendChild(table);
        this.dom.select("tbody td", table).each((_, cell) => {
          const text = cell.textContent.trim();
          if (
            /^(?:[+-]?\d[\d.,]*(?:\s*(?:%|VND|USD|đ))?|\d[\d.,]*\s*-\s*\d[\d.,]*)$/i
              .test(text)
          ) {
            cell.classList.add("is-numeric");
          }
        });
      });
      return {
        content: fragment.body,
        types: this.responseTypes(fragment.body, source),
      };
    }

    responseTypes(content, source) {
      const types = [];
      const textLength = content.textContent.trim().length;
      const hasTable = Boolean(content.querySelector("table"));
      const hasList = Boolean(content.querySelector("ul, ol"));
      const hasMermaid = Boolean(content.querySelector(".enterprise-mermaid"));
      if (hasTable) types.push("table");
      if (hasList) types.push("list");
      if (hasMermaid) types.push("mermaid");
      if (!hasTable && !hasList && !hasMermaid && textLength <= 320) {
        types.push("short");
      } else if (!hasTable && !hasList && !hasMermaid
        && (textLength > 900 || source.split(/\n\s*\n/).length > 4)) {
        types.push("long");
      }
      return types;
    }

    async renderMermaid(body) {
      const charts = this.dom.select(".enterprise-mermaid", body).toArray();
      if (!charts.length || !window.mermaid?.run) return;
      window.mermaid.initialize({
        startOnLoad: false,
        securityLevel: "strict",
        theme: "base",
        themeVariables: {
          fontFamily: "Inter, system-ui, sans-serif",
          primaryColor: "#eaf2ff",
          primaryTextColor: "#1d2939",
          primaryBorderColor: "#93b4ea",
          lineColor: "#64748b",
          secondaryColor: "#f8fafc",
          tertiaryColor: "#f1f5f9",
        },
      });
      await Promise.all(charts.map(async chart => {
        const source = chart.textContent;
        try {
          await window.mermaid.run({nodes: [chart]});
        } catch (error) {
          chart.classList.add("enterprise-mermaid-error");
          chart.textContent = source;
          console.warn("Unable to render enterprise Mermaid chart.", error);
        }
      }));
    }

    async renderMath(body) {
      if (!window.MathJax) return;
      this.mathRenderQueue = this.mathRenderQueue
        .catch(() => {})
        .then(async () => {
          try {
            if (window.MathJax.startup?.promise) {
              await window.MathJax.startup.promise;
            }
            if (!window.MathJax.typesetPromise) return;
            await window.MathJax.typesetPromise([body]);
          } catch (error) {
            console.warn("Unable to render enterprise chat mathematics.", error);
          }
        });
      await this.mathRenderQueue;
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

    appendMessage(
      role,
      text,
      evidence = [],
      agentType = "auto",
      entityResolution = null
    ) {
      const template = document.createElement("template");
      template.innerHTML = this.render("enterprise-chat-message", {
        messageClass: `enterprise-message enterprise-message-${role}${agentType === "auto" ? "" : ` enterprise-agent-${agentType}`}`,
        author: role === "user" ? this.t("you") : "LEO",
        channel: role === "user"
          ? this.t("executiveWorkspaceLabel", {role: this.state.role})
          : this.agentLabel(agentType),
      });
      const article = template.content.firstElementChild;
      const messageId = `enterprise-message-${++this.messageSequence}`;
      article.id = messageId;
      const body = this.dom.one(".enterprise-message-body", article);
      if (role === "assistant") {
        const rendered = this.renderMarkdown(text);
        if (typeof rendered === "string") {
          body.textContent = rendered;
        } else {
          rendered.types.forEach(type => article.classList.add(
            `enterprise-response-${type}`
          ));
          while (rendered.content.firstChild) {
            body.appendChild(rendered.content.firstChild);
          }
        }
        if (entityResolution?.primary_entity) {
          article.classList.add("enterprise-response-entity-detail");
        }
      } else {
        body.textContent = text;
      }

      if (role === "assistant" && evidence.length) {
        article.appendChild(this.createEvidence(evidence, messageId));
        this.linkEvidenceCitations(body, evidence, messageId);
      }
      if (role === "assistant" && entityResolution?.primary_entity) {
        article.appendChild(this.createEntityResolution(entityResolution));
      }
      const messages = this.dom.byId("enterprise-chat-messages");
      messages.classList.add("has-conversation");
      messages.appendChild(article);
      if (role === "assistant") {
        void Promise.allSettled([
          this.renderMermaid(body),
          this.renderMath(body),
        ]).then(() => {
          messages.scrollTop = messages.scrollHeight;
        });
      } else {
        messages.scrollTop = messages.scrollHeight;
      }
      return article;
    }

    createEvidence(evidence, messageId) {
      const template = document.createElement("template");
      template.innerHTML = this.render("enterprise-chat-evidence", {
        summary: this.t("evidenceReferences", {count: evidence.length}),
        evidence: evidence.map(item => ({
          reference: item.reference,
          targetId: `${messageId}-evidence-${item.reference}`,
          title: item.title,
          source: item.resource
            ? this.humanize(item.resource)
            : this.humanize(item.kind),
          snippet: item.snippet || "",
        })),
      });
      return template.content.firstElementChild;
    }

    linkEvidenceCitations(body, evidence, messageId) {
      const references = new Set(
        evidence.map(item => String(item.reference || ""))
      );
      const walker = document.createTreeWalker(
        body,
        NodeFilter.SHOW_TEXT,
        {
          acceptNode(node) {
            if (
              !node.nodeValue?.includes("[E")
              || node.parentElement?.closest("a, code, pre, script, style")
            ) {
              return NodeFilter.FILTER_REJECT;
            }
            return NodeFilter.FILTER_ACCEPT;
          },
        }
      );
      const nodes = [];
      while (walker.nextNode()) nodes.push(walker.currentNode);
      nodes.forEach(node => {
        const text = node.nodeValue;
        const fragment = document.createDocumentFragment();
        let cursor = 0;
        let matched = false;
        for (const match of text.matchAll(/\[(E\d+)\]/g)) {
          const reference = match[1];
          if (!references.has(reference)) continue;
          matched = true;
          fragment.append(text.slice(cursor, match.index));
          const link = document.createElement("a");
          link.className = "enterprise-citation";
          link.href = `#${messageId}-evidence-${reference}`;
          link.dataset.evidenceReference = reference;
          link.textContent = `[${reference}]`;
          link.setAttribute(
            "aria-label",
            `${reference} ${this.t("evidenceReference")}`
          );
          fragment.appendChild(link);
          cursor = match.index + match[0].length;
        }
        if (!matched) return;
        fragment.append(text.slice(cursor));
        node.replaceWith(fragment);
      });
      body.addEventListener("click", event => {
        const link = event.target.closest?.(".enterprise-citation");
        if (!link || !link.hash) return;
        const target = document.getElementById(link.hash.slice(1));
        if (!target) return;
        event.preventDefault();
        const details = target.closest("details");
        if (details) details.open = true;
        target.scrollIntoView({behavior: "smooth", block: "center"});
        target.focus({preventScroll: true});
        target.classList.add("is-highlighted");
        window.setTimeout(() => target.classList.remove("is-highlighted"), 1600);
      });
    }

    createEntityResolution(resolution) {
      const primary = resolution.primary_entity;
      const sources = resolution.knowledge_sources || [];
      const section = document.createElement("section");
      section.className = "enterprise-entity-resolution";
      const heading = document.createElement("strong");
      heading.textContent = this.t("entityResolved");
      const body = document.createElement("div");
      const identity = document.createElement("span");
      identity.className = "enterprise-entity-identity";
      const type = document.createElement("span");
      type.className = "enterprise-entity-type";
      type.textContent = this.humanize(primary.resource);
      const title = document.createElement("strong");
      title.textContent = [primary.code, primary.title].filter(Boolean).join(" · ");
      identity.append(type, title);
      body.appendChild(identity);
      if (primary.location) {
        const location = document.createElement("span");
        location.className = "enterprise-entity-location";
        location.textContent = primary.location;
        body.appendChild(location);
      }
      if (Number.isFinite(primary.confidence)) {
        const confidence = document.createElement("small");
        confidence.className = "enterprise-entity-confidence";
        confidence.textContent = this.t(
          "entityMatchConfidence",
          {value: Math.round(primary.confidence * 100)}
        );
        body.appendChild(confidence);
      }
      section.append(heading, body);
      if (sources.length) {
        const sourceLine = document.createElement("small");
        sourceLine.textContent = `${this.t("linkedKnowledgeSources")}: `
          + sources.map(source => source.name || source.code_name).join(", ");
        section.appendChild(sourceLine);
      }
      if (resolution.ambiguous) {
        const warning = document.createElement("small");
        warning.className = "enterprise-entity-resolution-warning";
        warning.textContent = this.t("entityResolutionAmbiguous");
        section.appendChild(warning);
      }
      return section;
    }

    appendLoading(agentType = "auto") {
      const article = this.appendMessage("assistant", "", [], agentType);
      article.setAttribute("aria-busy", "true");
      const body = this.dom.one(".enterprise-message-body", article);
      body.classList.add("enterprise-message-loading");
      body.innerHTML = this.render("enterprise-chat-loading", {
        label: this.t("consultingInternalData"),
      });
      return article;
    }

    async send(agentType = "auto", questionId = undefined) {
      const input = this.dom.byId("enterprise-chat-input");
      const button = this.dom.byId("enterprise-chat-send");
      const question = input.value.trim();
      if (!question || button.disabled) return;
      this.clearError();
      this.appendMessage("user", question);
      input.value = "";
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
            source_ids: this.state.enterpriseKnowledge.documentScoped
              ? this.state.enterpriseKnowledge.items
                .filter(source =>
                  source.kind === "document"
                  && this.state.enterpriseKnowledge.selectedIds.has(String(source.id))
                )
                .map(source => source.id)
              : undefined,
            data_source_ids: this.state.enterpriseKnowledge.documentScoped
              ? this.state.enterpriseKnowledge.items
                .filter(source =>
                  source.kind === "data"
                  && this.state.enterpriseKnowledge.selectedIds.has(String(source.id))
                )
                .map(source => source.data_source_id)
              : undefined,
            question_id: questionId || undefined,
          }),
        });
        loading.remove();
        this.appendMessage(
          "assistant",
          result.answer,
          result.evidence || [],
          result.agent_type,
          result.entity_resolution || null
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
