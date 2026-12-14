(() => {
  "use strict";

  window.MathJax = {
    tex: {
      inlineMath: [["$", "$"], ["\\(", "\\)"]],
      displayMath: [["$$", "$$"], ["\\[", "\\]"]],
      processEscapes: true,
      packages: {
        "[+]": [
          "ams",
          "newcommand",
          "autoload",
          "configmacros",
          "textmacros",
          "boldsymbol",
          "bbox",
          "braket",
          "cancel",
          "color",
          "mhchem",
          "physics",
          "unicode"
        ]
      },
      macros: {
        R: "\\mathbb{R}",
        N: "\\mathbb{N}",
        VND: "\\text{VND}",
        USD: "\\text{USD}",
        percent: "\\%",
        degree: "^\\circ"
      }
    },
    loader: {
      versionWarnings: false,
      load: [
        "[tex]/ams",
        "[tex]/newcommand",
        "[tex]/autoload",
        "[tex]/configmacros",
        "[tex]/textmacros",
        "[tex]/boldsymbol",
        "[tex]/bbox",
        "[tex]/braket",
        "[tex]/cancel",
        "[tex]/color",
        "[tex]/mhchem",
        "[tex]/physics",
        "[tex]/unicode"
      ]
    },
    startup: {
      typeset: false
    },
    options: {
      skipHtmlTags: ["script", "noscript", "style", "textarea", "pre", "code"],
      processHtmlClass: "tex2jax_process",
      ignoreHtmlClass: "tex2jax_ignore"
    }
  };
})();
