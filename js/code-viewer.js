// Editor-style source viewer. File contents come from js/sources.js
// (generated from the src/ folder), so the viewer also works when the
// site is opened directly from disk.
(function () {
  "use strict";
  const sources = window.SOURCES || {};
  const list = document.getElementById("fileList");
  const view = document.getElementById("codeView");
  const nameEl = document.getElementById("fileName");
  const raw = document.getElementById("rawLink");
  if (!list || !view) return;

  const groups = {
    analysis: "Analysis",
    control_app: "Control application (Pi)",
    database_app: "Database application",
    database: "Database (SQL)",
    webapp: "Web application"
  };

  const esc = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

  // Very small highlighter: comments, strings and a few keywords.
  function highlight(line, ext) {
    let comment = null;
    if (ext === "py" || ext === "service" || ext === "txt") comment = "#";
    if (ext === "cs" || ext === "js") comment = "//";
    if (ext === "sql") comment = "--";
    let code = line, tail = "";
    if (comment) {
      // ignore comment markers inside simple quoted strings
      let inStr = null;
      for (let i = 0; i < line.length; i++) {
        const c = line[i];
        if (inStr) { if (c === inStr) inStr = null; continue; }
        if (c === '"' || c === "'") { inStr = c; continue; }
        if (line.startsWith(comment, i)) { code = line.slice(0, i); tail = line.slice(i); break; }
      }
    }
    // One pass so that keywords inside strings (or inside the inserted
    // span tags) are never matched.
    let html = esc(code).replace(
      /("[^"]*"|'[^']*')|\b(def|class|return|import|from|if|elif|else|for|while|try|except|with|as|in|not|and|or|None|True|False|self|public|private|async|await|var|new|const|using|namespace|CREATE|TABLE|PROCEDURE|VIEW|SELECT|FROM|WHERE|INSERT|INTO|VALUES|GRANT|ON|TO|AS|BEGIN|END|IF|NOT|NULL|PRIMARY|KEY|REFERENCES|JOIN|ORDER|BY|EXECUTE|USER|WITH|PASSWORD)\b/g,
      (m, str, kw) => str ? '<span class="tok-str">' + str + "</span>" : '<span class="tok-kw">' + kw + "</span>");
    if (tail) html += '<span class="tok-com">' + esc(tail) + "</span>";
    return html;
  }

  function show(path) {
    if (!(path in sources)) return;
    const ext = path.split(".").pop();
    const lines = sources[path].replace(/\r\n/g, "\n").split("\n");
    if (lines[lines.length - 1] === "") lines.pop();
    view.innerHTML = "<code>" + lines.map((l) => '<span class="ln">' + (highlight(l, ext) || " ") + "</span>").join("") + "</code>";
    view.scrollTop = 0;
    nameEl.textContent = "src/" + path;
    raw.href = "src/" + path;
    list.querySelectorAll("button").forEach((b) => b.classList.toggle("active", b.dataset.path === path));
    if (location.hash.slice(1) !== path) history.replaceState(null, "", "#" + path);
  }

  Object.keys(groups).forEach((g) => {
    const files = Object.keys(sources).filter((p) => p.startsWith(g + "/"));
    if (!files.length) return;
    const h = document.createElement("div");
    h.className = "group"; h.textContent = groups[g];
    list.appendChild(h);
    files.forEach((p) => {
      const b = document.createElement("button");
      b.type = "button"; b.dataset.path = p; b.textContent = p.split("/").pop();
      b.addEventListener("click", () => show(p));
      list.appendChild(b);
    });
  });

  window.addEventListener("hashchange", () => show(decodeURIComponent(location.hash.slice(1))));
  const initial = decodeURIComponent(location.hash.slice(1));
  show(initial in sources ? initial : "control_app/control_app.py");
})();
