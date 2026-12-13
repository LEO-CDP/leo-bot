(() => {
  "use strict";

  const byId = id => document.getElementById(id);
  const messages = byId("public-knowledge-messages");
  const form = byId("public-knowledge-chat-form");
  const input = byId("public-knowledge-chat-input");
  const send = byId("public-knowledge-chat-send");
  let source = null;
  let busy = false;
  const storageKey = "leo_public_knowledge_language";
  const languageSelect = byId("public-knowledge-language");
  const texts = {
    vi: {
      online: "Đang trực tuyến",
      publicDocument: "Tài liệu công khai",
      loading: "Đang tải tài liệu…",
      chatTitle: "Trò chuyện với tài liệu",
      chatStatus: "Hãy hỏi bất kỳ điều gì có trong tài liệu này.",
      newChat: "Cuộc trò chuyện mới",
      welcome: "Xin chào! Tôi chỉ sử dụng nội dung của tài liệu này để trả lời.",
      placeholder: "Hỏi về tài liệu này…",
      send: "Gửi",
      disclaimer: "Phạm vi trả lời chỉ giới hạn trong tài liệu đã được phê duyệt.",
      scope: "Phạm vi trò chuyện: {name}",
      approved: "Đã phê duyệt",
      sections: "{count} phần nội dung",
      newConversation: "Đã bắt đầu cuộc trò chuyện mới. Hãy hỏi về tài liệu này.",
      loadError: "Không thể tải tài liệu ({status}).",
      loadTimeout: "Tải tài liệu quá thời gian chờ. Vui lòng thử lại.",
      answerError: "Không thể trả lời ({status}).",
      answerTimeout: "Trả lời quá thời gian chờ. Vui lòng thử lại.",
    },
    en: {
      online: "Online",
      publicDocument: "Public document",
      loading: "Loading document…",
      chatTitle: "Chat with this document",
      chatStatus: "Ask anything contained in this document.",
      newChat: "New conversation",
      welcome: "Hello! I will only use this document to answer.",
      placeholder: "Ask about this document…",
      send: "Send",
      disclaimer: "Answers are limited to the approved document.",
      scope: "Conversation scope: {name}",
      approved: "Approved",
      sections: "{count} content sections",
      newConversation: "A new conversation has started. Ask about this document.",
      loadError: "Could not load the document ({status}).",
      loadTimeout: "Loading the document timed out. Please try again.",
      answerError: "Could not answer ({status}).",
      answerTimeout: "The response timed out. Please try again.",
    },
  };

  function currentText() {
    return texts[languageSelect.value] || texts.vi;
  }

  function format(text, values = {}) {
    return Object.entries(values).reduce(
      (result, [key, value]) => result.replace(`{${key}}`, String(value)),
      text
    );
  }

  function applyLanguage({resetWelcome = false} = {}) {
    const copy = currentText();
    document.documentElement.lang = languageSelect.value;
    document.querySelector(".public-knowledge-brand small").lastChild.textContent =
      copy.online;
    document.querySelector(".public-knowledge-eyebrow").lastChild.textContent =
      copy.publicDocument;
    byId("public-knowledge-chat-title").textContent = copy.chatTitle;
    byId("public-knowledge-new-chat").querySelector("span").textContent =
      copy.newChat;
    input.placeholder = copy.placeholder;
    input.setAttribute("aria-label", copy.placeholder);
    if (!busy) {
      send.querySelector("span")?.replaceChildren(document.createTextNode(copy.send));
    }
    send.setAttribute("aria-label", copy.send);
    send.title = copy.send;
    document.querySelector(".public-knowledge-chat-disclaimer").lastChild.textContent =
      ` ${copy.disclaimer}`;
    if (!source) {
      byId("public-knowledge-title").textContent = copy.loading;
      byId("public-knowledge-chat-status").textContent = copy.chatStatus;
    } else {
      renderSourceMeta();
    }
    if (resetWelcome) {
      messages.innerHTML = "";
      appendMessage("assistant", copy.welcome);
    } else {
      const firstMessage = messages.querySelector(".assistant .public-knowledge-bubble");
      if (firstMessage && messages.children.length === 1) {
        firstMessage.textContent = copy.welcome;
      }
    }
    try {
      localStorage.setItem(storageKey, languageSelect.value);
    } catch {}
  }

  function renderSourceMeta() {
    if (!source) return;
    const copy = currentText();
    byId("public-knowledge-chat-status").textContent =
      format(copy.scope, {name: source.name});
    const meta = byId("public-knowledge-meta");
    meta.replaceChildren();
    appendText(meta, "span", "", source.qr_label || source.code_name || copy.publicDocument);
    appendText(meta, "span", "", source.source_type || "Knowledge source");
    appendText(meta, "span", "", format(copy.sections, {count: source.chunk_count || 0}));
    appendText(meta, "span", "", copy.approved);
  }

  function errorMessage(payload, fallback) {
    if (typeof payload?.detail === "string") return payload.detail;
    if (Array.isArray(payload?.detail)) {
      return payload.detail.map(item => item.msg || String(item)).join("; ");
    }
    return fallback;
  }

  const appendText = (parent, tag, className, text) => {
    const element = document.createElement(tag);
    if (className) element.className = className;
    element.textContent = text;
    parent.append(element);
    return element;
  };

  function appendMessage(role, text, evidence = []) {
    const row = document.createElement("div");
    row.className = `public-knowledge-message ${role}`;
    const avatar = document.createElement("span");
    avatar.className = "public-knowledge-avatar";
    avatar.innerHTML = role === "user"
      ? '<i class="bi bi-person-fill" aria-hidden="true"></i>'
      : '<i class="bi bi-stars" aria-hidden="true"></i>';
    const body = document.createElement("div");
    const bubble = appendText(body, "div", "public-knowledge-bubble", text);
    bubble.style.whiteSpace = "pre-wrap";
    if (evidence.length) {
      const citations = appendText(
        body,
        "div",
        "public-knowledge-citations",
        ""
      );
      evidence.forEach((item) => {
        appendText(
          citations,
          "span",
          "public-knowledge-citation",
          `[${item.reference}] ${item.snippet || item.title}`
        );
      });
    }
    row.append(avatar, body);
    messages.append(row);
    messages.scrollTop = messages.scrollHeight;
  }

  function fitMobileViewport() {
    if (!window.visualViewport || window.innerWidth > 700) return;
    document.documentElement.style.setProperty(
      "--public-knowledge-viewport-height",
      `${window.visualViewport.height}px`
    );
    window.requestAnimationFrame(() => {
      messages.scrollTop = messages.scrollHeight;
    });
  }

  function setBusy(value) {
    busy = value;
    input.disabled = value;
    send.disabled = value;
    languageSelect.disabled = value;
    form.classList.toggle("is-busy", value);
    send.innerHTML = value
      ? '<span class="spinner" aria-hidden="true"></span>'
      : `<span>${currentText().send}</span><i class="bi bi-arrow-up" aria-hidden="true"></i>`;
  }

  async function loadSource() {
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 10000);
    try {
      const response = await fetch(document.body.dataset.knowledgeApiUrl, {
        cache: "no-store",
        headers: {Accept: "application/json"},
        signal: controller.signal,
      });
      source = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(errorMessage(
          source,
          format(currentText().loadError, {status: response.status})
        ));
      }
      byId("public-knowledge-title").textContent = source.name;
      byId("public-knowledge-summary").textContent = source.summary || "";
      document.title = `${source.name} · LEO Knowledge`;
      renderSourceMeta();
    } catch (error) {
      byId("public-knowledge-chat-status").textContent =
        error.name === "AbortError"
          ? currentText().loadTimeout
          : error.message;
      input.disabled = true;
      send.disabled = true;
    } finally {
      window.clearTimeout(timeout);
    }
  }

  async function ask(question) {
    if (!source || busy) return;
    appendMessage("user", question);
    input.value = "";
    input.style.height = "auto";
    setBusy(true);
    const thinking = document.createElement("div");
    thinking.className = "public-knowledge-message assistant is-thinking";
    thinking.innerHTML = '<span class="public-knowledge-avatar"><i class="bi bi-stars" aria-hidden="true"></i></span><div class="public-knowledge-bubble"><span></span><span></span><span></span></div>';
    messages.append(thinking);
    messages.scrollTop = messages.scrollHeight;
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 60000);
    try {
      const tenant = document.body.dataset.publicTenant;
      const slug = document.body.dataset.publicSlug;
      const url = `/api/v1/public/knowledge/${encodeURIComponent(slug)}/chat?tenant=${encodeURIComponent(tenant)}`;
      const response = await fetch(url, {
        method: "POST",
        headers: {"Content-Type": "application/json", Accept: "application/json"},
        signal: controller.signal,
        body: JSON.stringify({
          question,
          language: byId("public-knowledge-language").value,
        }),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(errorMessage(
          payload,
          format(currentText().answerError, {status: response.status})
        ));
      }
      thinking.remove();
      appendMessage("assistant", payload.answer, payload.evidence || []);
    } catch (error) {
      thinking.remove();
      appendMessage(
        "assistant",
        error.name === "AbortError"
          ? currentText().answerTimeout
          : error.message
      );
    } finally {
      window.clearTimeout(timeout);
      setBusy(false);
      input.focus();
    }
  }

  form.addEventListener("submit", event => {
    event.preventDefault();
    const question = input.value.trim();
    if (question) void ask(question);
  });
  input.addEventListener("input", () => {
    input.style.height = "auto";
    input.style.height = `${Math.min(input.scrollHeight, 150)}px`;
  });
  window.visualViewport?.addEventListener("resize", fitMobileViewport);
  input.addEventListener("keydown", event => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      form.requestSubmit();
    }
  });
  byId("public-knowledge-new-chat").addEventListener("click", () => {
    if (busy) return;
    messages.innerHTML = "";
    appendMessage(
      "assistant",
      currentText().newConversation
    );
    input.focus();
  });

  languageSelect.addEventListener("change", () => applyLanguage());
  try {
    const savedLanguage = localStorage.getItem(storageKey);
    if (texts[savedLanguage]) languageSelect.value = savedLanguage;
  } catch {}
  applyLanguage();
  void loadSource();
  fitMobileViewport();
})();
