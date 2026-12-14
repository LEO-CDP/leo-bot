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
      suggestedWhat:"Là gì?", whatQuestion:"Nội dung chính của tài liệu này là gì?",
      suggestedWho:"Liên quan ai?", whoQuestion:"Thông tin trong tài liệu liên quan đến những đối tượng hoặc bên nào?",
      suggestedWhen:"Khi nào?", whenQuestion:"Những mốc thời gian hoặc hạn quan trọng nào được đề cập?",
      suggestedWhere:"Ở đâu?", whereQuestion:"Thông tin hoặc phạm vi của tài liệu áp dụng ở đâu?",
      suggestedWhy:"Tại sao?", whyQuestion:"Mục đích, nguyên nhân hoặc lý do quan trọng đằng sau nội dung là gì?",
      suggestedHow:"Bằng cách nào?", howQuestion:"Nội dung được áp dụng hoặc thực hiện như thế nào?",
      evidence:"Nguồn bằng chứng",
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
      suggestedWhat:"What?", whatQuestion:"What is the main content of this document?",
      suggestedWho:"Who?", whoQuestion:"Who or which stakeholders are covered by this document?",
      suggestedWhen:"When?", whenQuestion:"Which important dates or deadlines are mentioned?",
      suggestedWhere:"Where?", whereQuestion:"Where does the information or scope apply?",
      suggestedWhy:"Why?", whyQuestion:"What is the purpose, rationale, or reason behind the content?",
      suggestedHow:"How?", howQuestion:"How is the content applied or carried out?",
      evidence:"Evidence sources",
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
          <button type="button" data-public-question="${t.whatQuestion}"><i class="bi bi-info-circle"></i><span>${t.suggestedWhat}</span></button>
          <button type="button" data-public-question="${t.whoQuestion}"><i class="bi bi-person"></i><span>${t.suggestedWho}</span></button>
          <button type="button" data-public-question="${t.whenQuestion}"><i class="bi bi-calendar3"></i><span>${t.suggestedWhen}</span></button>
          <button type="button" data-public-question="${t.whereQuestion}"><i class="bi bi-geo-alt"></i><span>${t.suggestedWhere}</span></button>
          <button type="button" data-public-question="${t.whyQuestion}"><i class="bi bi-question-circle"></i><span>${t.suggestedWhy}</span></button>
          <button type="button" data-public-question="${t.howQuestion}"><i class="bi bi-diagram-3"></i><span>${t.suggestedHow}</span></button>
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
    const suggested = [
      [t.whatQuestion,t.suggestedWhat,"bi-info-circle"],
      [t.whoQuestion,t.suggestedWho,"bi-person"],
      [t.whenQuestion,t.suggestedWhen,"bi-calendar3"],
      [t.whereQuestion,t.suggestedWhere,"bi-geo-alt"],
      [t.whyQuestion,t.suggestedWhy,"bi-question-circle"],
      [t.howQuestion,t.suggestedHow,"bi-diagram-3"],
    ];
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
