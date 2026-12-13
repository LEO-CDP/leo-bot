(() => {
  "use strict";

  const byId = id => document.getElementById(id);
  const appendText = (parent, tag, className, text) => {
    const element = document.createElement(tag);
    if (className) element.className = className;
    element.textContent = text;
    parent.append(element);
    return element;
  };

  async function load() {
    const content = byId("public-knowledge-content");
    try {
      const response = await fetch(document.body.dataset.knowledgeApiUrl, {
        cache: "no-store",
        headers: {Accept: "application/json"},
      });
      const source = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(source.detail || `Không thể tải tài liệu (${response.status}).`);
      }
      byId("public-knowledge-title").textContent = source.name;
      byId("public-knowledge-summary").textContent = source.summary || "";
      document.title = `${source.name} · LEO Knowledge`;
      const meta = byId("public-knowledge-meta");
      meta.replaceChildren();
      appendText(meta, "span", "", source.qr_label || source.code_name || "Public document");
      appendText(meta, "span", "", `${source.chunk_count || 0} phần nội dung`);
      content.replaceChildren();
      if (!source.chunks?.length) {
        appendText(content, "div", "public-knowledge-empty", "Tài liệu hiện chưa có nội dung hiển thị.");
        return;
      }
      source.chunks.forEach(chunk => {
        const article = appendText(
          content,
          "article",
          "public-knowledge-chunk",
          ""
        );
        appendText(
          article,
          "span",
          "public-knowledge-chunk-label",
          `Phần ${(chunk.chunk_sequence ?? 0) + 1}`
        );
        const paragraph = appendText(article, "p", "", "");
        paragraph.textContent = chunk.content;
      });
    } catch (error) {
      content.replaceChildren();
      appendText(content, "div", "public-knowledge-error", error.message);
    }
  }

  void load();
})();
