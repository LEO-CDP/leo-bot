(() => {
  "use strict";

  const byId = id => document.getElementById(id);

  class PublicShareController {
    constructor({translate = key => key, notify = () => {}} = {}) {
      this.t = translate;
      this.notify = notify;
      this.bound = false;
    }

    bind() {
      if (this.bound) return;
      byId("public-share-copy").addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(byId("public-share-url").value);
          this.notify(this.t("publicUrlCopied"), "success");
        } catch (error) {
          this.notify(error.message, "danger");
        }
      });
      byId("public-share-qr-image").addEventListener("load", () => {
        byId("public-share-qr-image").classList.remove("d-none");
        byId("public-share-qr-error").classList.add("d-none");
      });
      byId("public-share-qr-image").addEventListener("error", () => {
        byId("public-share-qr-image").classList.add("d-none");
        byId("public-share-qr-error").classList.remove("d-none");
      });
      this.bound = true;
    }

    open({title, url, qrUrl, filename = "leo-public-qr.png"}) {
      this.bind();
      const absoluteUrl = new URL(url, window.location.origin).toString();
      const qrImageUrl = new URL(qrUrl, window.location.origin).toString();
      byId("public-share-title").textContent = title;
      byId("public-share-url").value = absoluteUrl;
      byId("public-share-open").href = absoluteUrl;
      byId("public-share-download").href = qrImageUrl;
      byId("public-share-download").download = filename;
      const image = byId("public-share-qr-image");
      image.alt = this.t("publicQrFor", {title});
      image.classList.add("d-none");
      byId("public-share-qr-error").classList.add("d-none");
      image.src = qrImageUrl;
      bootstrap.Modal.getOrCreateInstance(byId("public-share-modal")).show();
    }
  }

  window.LeoPublicShareController = PublicShareController;
})();
