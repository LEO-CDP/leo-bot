(() => {
  "use strict";
  const $ = window.jQuery;
  const $messages = $("#public-knowledge-messages");
  const $form = $("#public-knowledge-chat-form");
  const $input = $("#public-knowledge-chat-input");
  const $send = $("#public-knowledge-chat-send");
  const $language = $("#public-knowledge-language");
  let source = null;
  let busy = false;
  const storageKey = "leo_public_knowledge_language";
  const texts = {
    vi: {
      online:"Đang trực tuyến", publicDocument:"Tài liệu công khai", loading:"Đang tải tài liệu…",
      chatTitle:"Trò chuyện với tài liệu", chatStatus:"Hãy hỏi bất kỳ điều gì có trong tài liệu này.",
      newChat:"Cuộc trò chuyện mới", welcome:"Xin chào! Tôi chỉ sử dụng nội dung của tài liệu này để trả lời.",
      welcomeTitle:"Mình đã sẵn sàng. Bạn muốn tìm hiểu điều gì?", welcomeKicker:"Tài liệu đã được xác minh",
      trust:"Chỉ sử dụng tài liệu đã được phê duyệt", toSend:"gửi", newLine:"xuống dòng",
      suggestedSummarize:"Tóm tắt nội dung chính", suggestedImportant:"Điểm quan trọng", suggestedRelated:"Thông tin liên quan",
      summarizeQuestion:"Tóm tắt nội dung chính của tài liệu này", importantQuestion:"Các điểm quan trọng và lưu ý là gì?",
      relatedQuestion:"Tài liệu này có những thông tin nào liên quan đến tôi?", evidence:"Nguồn bằng chứng",
      suggestedQuestions:"Câu hỏi gợi ý", placeholder:"Hỏi về tài liệu này…", send:"Gửi",
      disclaimer:"Phạm vi trả lời chỉ giới hạn trong tài liệu đã được phê duyệt.",
      scope:"Phạm vi trò chuyện: {name}", approved:"Đã phê duyệt", sections:"{count} phần nội dung",
      loadError:"Không thể tải tài liệu ({status}).", loadTimeout:"Tải tài liệu quá thời gian chờ. Vui lòng thử lại.",
      answerError:"Không thể trả lời ({status}).", answerTimeout:"Trả lời quá thời gian chờ. Vui lòng thử lại.",
    },
    en: {
      online:"Online", publicDocument:"Public document", loading:"Loading document…",
      chatTitle:"Chat with this document", chatStatus:"Ask anything contained in this document.",
      newChat:"New conversation", welcome:"Hello! I will only use the approved content in this document.",
      welcomeTitle:"I'm ready. What would you like to understand?", welcomeKicker:"Verified document source",
      trust:"Uses only the approved document", toSend:"send", newLine:"new line",
      suggestedSummarize:"Summarize the main content", suggestedImportant:"Key points", suggestedRelated:"Related information",
      summarizeQuestion:"Summarize the main content of this document", importantQuestion:"What are the key points and considerations?",
      relatedQuestion:"What information in this document is relevant to me?", evidence:"Evidence sources",
      suggestedQuestions:"Suggested questions", placeholder:"Ask about this document…", send:"Send",
      disclaimer:"Answers are limited to the approved document.",
      scope:"Conversation scope: {name}", approved:"Approved", sections:"{count} sections",
      loadError:"Could not load the document ({status}).", loadTimeout:"Loading the document timed out. Please try again.",
      answerError:"Could not answer ({status}).", answerTimeout:"The response timed out. Please try again.",
    },
  };
  const copy = () => texts[$language.val()] || texts.vi;
  const format = (text, values = {}) => Object.entries(values).reduce((result, [key, value]) => result.replace(`{${key}}`, String(value)), text);

  function scrollMessagesToBottom(animate = true) {
    const element = $messages[0];
    if (!element) return;
    window.requestAnimationFrame(() => {
      window.requestAnimationFrame(() => {
        if (animate) {
          $messages.stop().animate({scrollTop:element.scrollHeight},180);
        } else {
          element.scrollTop = element.scrollHeight;
        }
      });
    });
  }

  function restoreWelcome() {
    const t = copy();
    $(document.body).removeClass("public-knowledge-conversation-active");
    $messages.removeClass("has-conversation").html(`
      <div class="public-knowledge-welcome-state">
        <div class="public-knowledge-message assistant public-knowledge-welcome-message">
          <span class="public-knowledge-avatar" aria-hidden="true"><i class="bi bi-stars"></i></span>
          <div class="public-knowledge-welcome-content">
            <span id="public-knowledge-welcome-kicker" class="public-knowledge-welcome-kicker">${t.welcomeKicker}</span>
            <div class="public-knowledge-bubble">
              <h3 id="public-knowledge-welcome-title">${t.welcomeTitle}</h3>
              <p id="public-knowledge-welcome-copy">${t.welcome}</p>
            </div>
          </div>
        </div>
        <div id="public-knowledge-suggested-questions" class="public-knowledge-suggested-questions" aria-label="${t.suggestedQuestions}">
          <button type="button" data-public-question="${t.summarizeQuestion}"><i class="bi bi-list-ul"></i><span>${t.suggestedSummarize}</span></button>
          <button type="button" data-public-question="${t.importantQuestion}"><i class="bi bi-lightbulb"></i><span>${t.suggestedImportant}</span></button>
          <button type="button" data-public-question="${t.relatedQuestion}"><i class="bi bi-search"></i><span>${t.suggestedRelated}</span></button>
        </div>
      </div>`);
    scrollMessagesToBottom(false);
  }

  function renderMarkdown(text) {
    if (!window.marked?.parse) return $("<div>").text(text)[0];
    const fragment = new DOMParser().parseFromString(marked.parse(String(text || ""), {gfm:true, breaks:true}), "text/html");
    fragment.querySelectorAll("script, iframe, object, embed, style, form, input, button").forEach(node => node.remove());
    fragment.querySelectorAll("*").forEach(node => [...node.attributes].forEach(attribute => {
      const name = attribute.name.toLowerCase(), value = attribute.value.trim().toLowerCase();
      if (name.startsWith("on") || name === "srcdoc" || name === "style" || (["href","src"].includes(name) && value.startsWith("javascript:"))) node.removeAttribute(attribute.name);
    }));
    $(fragment).find("a").attr({target:"_blank", rel:"noopener noreferrer"});
    return fragment.body;
  }

  function appendMessage(role, text, evidence = []) {
    $(document.body).addClass("public-knowledge-conversation-active");
    $messages.addClass("has-conversation");
    const $row = $('<div>').addClass(`public-knowledge-message ${role}`);
    const $avatar = $('<span>').addClass("public-knowledge-avatar").html(role === "user" ? '<i class="bi bi-person-fill"></i>' : '<i class="bi bi-stars"></i>');
    const $body = $("<div>");
    const $bubble = $('<div>').addClass("public-knowledge-bubble");
    if (role === "assistant") $bubble.append(renderMarkdown(text));
    else $bubble.text(text).css("whiteSpace", "pre-wrap");
    $body.append($bubble);
    if (evidence.length) {
      const $details = $('<details>').addClass("public-knowledge-evidence");
      $details.append($("<summary>").text(`${copy().evidence} (${evidence.length})`));
      const $list = $('<div>').addClass("public-knowledge-evidence-list");
      evidence.forEach(item => $list.append(
        $("<div>").addClass("public-knowledge-citation")
          .append($("<strong>").text(`[${item.reference}]`))
          .append($("<span>").text(item.snippet || item.title || ""))
      ));
      $details.append($list);
      $body.append($details);
    }
    $messages.append($row.append($avatar, $body));
    scrollMessagesToBottom();
  }

  function applyLanguage() {
    const t = copy();
    document.documentElement.lang = $language.val();
    $(".public-knowledge-brand small").contents().last()[0].textContent = t.online;
    $(".public-knowledge-eyebrow").text(t.publicDocument);
    $("#public-knowledge-chat-title").text(t.chatTitle);
    $("#public-knowledge-new-chat span").text(t.newChat);
    $("#public-knowledge-welcome-kicker").text(t.welcomeKicker);
    $("#public-knowledge-welcome-title").text(t.welcomeTitle);
    $("#public-knowledge-welcome-copy").text(t.welcome);
    $(".public-knowledge-composer-footer small").eq(0).html(`<i class="bi bi-shield-check"></i> ${t.trust}`);
    $(".public-knowledge-composer-footer small").eq(1).html(`<kbd>Enter</kbd> ${t.toSend} <span aria-hidden="true">·</span> <kbd>Shift</kbd> + <kbd>Enter</kbd> ${t.newLine}`);
    const suggested = [[t.summarizeQuestion,t.suggestedSummarize,"bi-list-ul"],[t.importantQuestion,t.suggestedImportant,"bi-lightbulb"],[t.relatedQuestion,t.suggestedRelated,"bi-search"]];
    $("[data-public-question]").each(function(index) {
      const [question,label,icon] = suggested[index] || suggested[0];
      $(this).data("publicQuestion", question).attr("data-public-question", question).html(`<i class="bi ${icon}"></i><span>${label}</span>`);
    });
    $input.attr({placeholder:t.placeholder, "aria-label":t.placeholder});
    if (!busy) $send.find(".public-knowledge-send-label").text(t.send);
    $send.attr({"aria-label":t.send, title:t.send});
    if (!source) {
      $("#public-knowledge-title").text(t.loading);
      $("#public-knowledge-chat-status").text(t.chatStatus);
    } else renderSourceMeta();
    try { localStorage.setItem(storageKey, $language.val()); } catch {}
  }

  function renderSourceMeta() {
    if (!source) return;
    const t = copy();
    $("#public-knowledge-chat-status").text(format(t.scope,{name:source.name}));
    $("#public-knowledge-welcome-title").text(
      $language.val() === "en"
        ? `I'm back from ${source.name}. What do you need help with?`
        : `Mình đã xem ${source.name}. Bạn cần hỗ trợ điều gì?`
    );
    $("#public-knowledge-meta").empty().append(
      $("<span>").text(source.qr_label || source.code_name || t.publicDocument),
      $("<span>").text(source.source_type || "Knowledge source"),
      $("<span>").text(format(t.sections,{count:source.chunk_count || 0})),
      $("<span>").text(t.approved)
    );
  }

  function errorMessage(payload, fallback) {
    if (typeof payload?.detail === "string") return payload.detail;
    if (Array.isArray(payload?.detail)) return payload.detail.map(item => item.msg || String(item)).join("; ");
    return fallback;
  }

  function setBusy(value) {
    busy = value;
    $input.prop("disabled",value);
    $send.prop("disabled",value);
    $language.prop("disabled",value);
    $form.toggleClass("is-busy",value);
    $send.html(value ? '<span class="spinner" aria-hidden="true"></span>' : `<span class="public-knowledge-send-label">${copy().send}</span><i class="bi bi-arrow-up"></i>`);
  }

  async function loadSource() {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(),10000);
    try {
      const response = await fetch(document.body.dataset.knowledgeApiUrl,{cache:"no-store",headers:{Accept:"application/json"},signal:controller.signal});
      source = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(errorMessage(source,format(copy().loadError,{status:response.status})));
      $("#public-knowledge-title").text(source.name);
      $("#public-knowledge-summary").text(source.summary || "");
      document.title = `${source.name} · LEO Knowledge`;
      renderSourceMeta();
    } catch (error) {
      $("#public-knowledge-chat-status").text(error.name === "AbortError" ? copy().loadTimeout : error.message);
      $input.prop("disabled",true); $send.prop("disabled",true);
    } finally { clearTimeout(timeout); }
  }

  async function ask(question) {
    if (!source || busy) return;
    appendMessage("user",question);
    $input.val("").css("height","auto");
    setBusy(true);
    const $thinking = $('<div>').addClass("public-knowledge-message assistant is-thinking")
      .append($('<span>').addClass("public-knowledge-avatar").html('<i class="bi bi-stars"></i>'))
      .append($('<div>').addClass("public-knowledge-bubble").append("<span></span><span></span><span></span>"));
    $messages.append($thinking);
    scrollMessagesToBottom();
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(),60000);
    try {
      const tenant = document.body.dataset.publicTenant, slug = document.body.dataset.publicSlug;
      const response = await fetch(`/api/v1/public/knowledge/${encodeURIComponent(slug)}/chat?tenant=${encodeURIComponent(tenant)}`,{
        method:"POST", headers:{"Content-Type":"application/json",Accept:"application/json"}, signal:controller.signal,
        body:JSON.stringify({question,language:$language.val()}),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(errorMessage(payload,format(copy().answerError,{status:response.status})));
      $thinking.remove();
      appendMessage("assistant",payload.answer,payload.evidence || []);
    } catch (error) {
      $thinking.remove();
      appendMessage("assistant",error.name === "AbortError" ? copy().answerTimeout : error.message);
    } finally {
      clearTimeout(timeout); setBusy(false); $input.trigger("focus");
    }
  }

  $form.on("submit", event => {
    event.preventDefault();
    const question = $input.val().trim();
    if (question) void ask(question);
  });
  $input.on("input", function() {
    this.style.height = "auto";
    this.style.height = `${Math.min(this.scrollHeight,150)}px`;
  }).on("keydown", function(event) {
    if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); $form.trigger("submit"); }
  });
  $("#public-knowledge-new-chat").on("click", () => { if (!busy) { restoreWelcome(); $input.trigger("focus"); } });
  $messages.on("click","[data-public-question]", function() {
    if (busy) return;
    $input.val($(this).data("publicQuestion") || $(this).attr("data-public-question") || "");
    $input.trigger("input");
    $form.trigger("submit");
  });
  $language.on("change",applyLanguage);
  $("#public-knowledge-brand").on("click", event => {
    event.preventDefault();
    window.location.reload();
  });
  try { const savedLanguage=localStorage.getItem(storageKey); if (texts[savedLanguage]) $language.val(savedLanguage); } catch {}
  applyLanguage();
  void loadSource();
  function fitMobileViewport() {
    if (!window.visualViewport || window.innerWidth > 700) return;
    const visibleHeight = Number.isFinite(window.visualViewport.height)
      ? window.visualViewport.height
      : window.innerHeight;
    if (!Number.isFinite(visibleHeight) || visibleHeight <= 0) return;
    const keyboardOpen = visibleHeight < window.innerHeight * 0.78;
    document.documentElement.style.setProperty(
      "--public-knowledge-viewport-height",
      `${Math.round(visibleHeight)}px`
    );
    document.body.classList.toggle("public-knowledge-keyboard-open", keyboardOpen);
    const bottomGap = Math.max(0, window.innerHeight - visibleHeight);
    document.documentElement.style.setProperty(
      "--public-knowledge-keyboard-gap",
      `${Math.round(bottomGap)}px`
    );
    scrollMessagesToBottom(false);
  }
  $input.on("focus", () => window.requestAnimationFrame(fitMobileViewport));
  $input.on("blur", () => window.setTimeout(fitMobileViewport, 150));
  window.visualViewport?.addEventListener("resize",fitMobileViewport);
  window.addEventListener("orientationchange",fitMobileViewport);
  fitMobileViewport();
})();
