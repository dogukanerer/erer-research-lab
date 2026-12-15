(() => {
  const root = document.documentElement;
  const THEME_KEY = "erer.research-lab.appearance.v1";
  const LEGACY_THEME_KEY = "appearance";
  let mode;
  try {
    mode = localStorage.getItem(THEME_KEY);
    if (!["dark", "light"].includes(mode)) {
      const legacy = localStorage.getItem(LEGACY_THEME_KEY);
      if (["dark", "light"].includes(legacy)) {
        mode = legacy;
        try {
          localStorage.setItem(THEME_KEY, mode);
        } catch {}
      }
    }
  } catch {}
  const system = matchMedia("(prefers-color-scheme: dark)");
  const apply = () =>
    (root.dataset.theme = ["dark", "light"].includes(mode)
      ? mode
      : system.matches
        ? "dark"
        : "light");
  apply();
  system.addEventListener("change", apply);
  document.addEventListener("DOMContentLoaded", () => {
    const id = (k) => document.getElementById(k);
    function label() {
      id("theme").textContent =
        root.dataset.theme === "dark" ? "Light" : "Dark";
    }
    function toggle() {
      mode = root.dataset.theme === "dark" ? "light" : "dark";
      apply();
      label();
      try {
        localStorage.setItem(THEME_KEY, mode);
      } catch {}
    }
    label();
    id("theme").onclick = toggle;
    const dialog = document.createElement("dialog");
    dialog.setAttribute("aria-label", "Commands");
    dialog.innerHTML =
      '<label>Find a page or action<input type="search" id="query" autocomplete="off"></label><div id="results"></div><button id="close">Close</button>';
    document.body.append(dialog);
    let prior;
    let commands = [];
    import("./registry.mjs").then((m) => {
      commands = m.commands;
      if (dialog.open) search();
    });
    function search() {
      const q = id("query").value.trim().toLowerCase();
      const items = [
        ...commands,
        ["Overview · Evidence Desk", "index.html"],
        ["Research · Seven-day study", "research.html"],
        ["Projects · Equity Evidence Lens", "projects.html"],
        ["NextMove evidence", "nextmove/evidence.html"],
        ["Notes · Methods", "notes.html#methods"],
        ["About", "about.html"],
        ["90D · Indexed addresses", "index.html?metric=AdrActCnt&base=1"],
        ["Explore · Network activity", "index.html#explorer"],
        ["Saved views", "index.html#saved"],
        ["Switch theme", toggle],
      ];
      for (const k of ["json", "csv", "png"])
        if (
          !id("workbench")?.hidden &&
          id(k) &&
          !id(k).disabled &&
          id("values").tBodies[0].rows.length
        )
          items.push(["Export " + k.toUpperCase(), () => id(k).click()]);
      const results = id("results");
      results.replaceChildren();
      for (const [name, action] of items)
        if (name.toLowerCase().includes(q)) {
          const b = document.createElement("button");
          b.textContent = name;
          b.onclick = () => {
            dialog.close();
            typeof action === "string" ? location.assign(action) : action();
          };
          results.append(b);
        }
      if (!results.children.length)
        results.textContent = "No matches. Try research or theme.";
    }
    function open() {
      prior = document.activeElement;
      id("query").value = "";
      search();
      dialog.showModal();
      id("query").focus();
    }
    id("query").oninput = search;
    id("close").onclick = () => dialog.close();
    dialog.onclose = () => prior?.focus();
    id("find").onclick = open;
    document.addEventListener("keydown", (e) => {
      if (dialog.open) {
        if (e.key === "Escape") {
          e.preventDefault();
          dialog.close();
          return;
        }
        const buttons = [...dialog.querySelectorAll("input,button")],
          i = buttons.indexOf(e.target);
        if (e.key === "Enter" && i === 0)
          id("results").firstElementChild?.click();
        if (e.key === "Tab" || ["ArrowUp", "ArrowDown"].includes(e.key)) {
          e.preventDefault();
          buttons[
            (i +
              buttons.length +
              (e.shiftKey || e.key === "ArrowUp" ? -1 : 1)) %
              buttons.length
          ].focus();
        }
        return;
      }
      if (e.target.closest("input,textarea,select,[contenteditable]")) return;
      if (
        ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") ||
        e.key === "/"
      ) {
        e.preventDefault();
        open();
      }
    });
    window.copyText = async (s, b) => {
      try {
        await navigator.clipboard.writeText(s);
        const old = b.textContent;
        b.textContent = "Copied";
        setTimeout(() => (b.textContent = old), 1400);
      } catch {
        window.prompt("Copy this text", s);
      }
    };
    const syncScroll = () => {
      for (const box of document.querySelectorAll(".scroll"))
        box.classList.toggle(
          "is-scrollable",
          box.scrollWidth > box.clientWidth + 1,
        );
    };
    syncScroll();
    window.addEventListener("resize", syncScroll);
    new MutationObserver(syncScroll).observe(document.body, {
      childList: true,
      subtree: true,
      attributes: true,
      attributeFilter: ["hidden"],
    });
    if (id("apa")) {
      const url =
        "https://dogukanerer.github.io/erer-research-lab/research.html";
      const title = "One week, two measures of activity";
      id("apa").onclick = () =>
        copyText(
          "Erer Research Lab. (2026, December 14). " + title + ". " + url,
          id("apa"),
        );
      id("bib").onclick = () =>
        copyText(
          "@misc{erer2026activity, author={{Erer Research Lab}}, title={" +
            title +
            "}, year={2026}, month=dec, url={" +
            url +
            "}}",
          id("bib"),
        );
    }
  });
})();
