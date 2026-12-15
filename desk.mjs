import { query, read } from "./state.mjs";
import { version, metrics } from "./registry.mjs";
import { compare, render } from "./period.mjs";
const el = (id) => document.getElementById(id);
const key = "erer.evidence.views.v" + version;
function saved(get) {
  let views = [];
  const tell = (t) => (el("saveStatus").textContent = t);
  function load() {
    try {
      const raw = localStorage.getItem(key) || "[]";
      if (raw.length > 20000) throw Error();
      const list = JSON.parse(raw);
      if (
        !Array.isArray(list) ||
        list.length > 20 ||
        list.some(
          (v) =>
            typeof v.name !== "string" ||
            v.name.length > 60 ||
            !v.name.trim() ||
            typeof v.q !== "string" ||
            v.q !== query(read(v.q)),
        )
      )
        throw Error();
      views = list;
    } catch {
      tell("Saved views unavailable or damaged. Links still work.");
    }
  }
  function commit(next) {
    try {
      localStorage.setItem(key, JSON.stringify(next));
      views = next;
      tell("Saved views updated.");
      draw();
    } catch {
      tell("Storage unavailable or full. Use Copy link instead.");
    }
  }
  function store(name, index, rename = false) {
    name = name?.trim();
    if (!name || name.length > 60) return tell("Enter 1–60 characters.");
    if (
      views.some(
        (v, i) => i !== index && name.toLowerCase() === v.name.toLowerCase(),
      )
    )
      return tell("Name in use. Choose another or update the existing view.");
    if (index >= 20) return tell("20 views saved. Delete one first.");
    let q;
    if (rename) q = views[index].q;
    else {
      const d = get();
      if (!d) return tell("Wait for available observations.");
      const s = { ...d.settings };
      if (el("fixed").checked) {
        if (s.compare) {
          s.compare = "custom";
          Object.assign(s, d.result.dates);
        } else {
          if (s.dataset) {
            s.srange = "fixed";
            s.from = d.result.lines[0][0].date;
            s.to = d.result.lines[0].at(-1).date;
          } else s.range = "Custom";
        }
      }
      q = query(s);
    }
    const next = views.slice();
    next[index] = { name, q };
    commit(next);
  }
  function draw() {
    const list = el("savedList");
    list.replaceChildren();
    if (!views.length) list.textContent = "No saved views on this device.";
    views.forEach(({ name, q }, i) => {
      const row = document.createElement("div"),
        a = document.createElement("a");
      a.textContent =
        name +
        " · " +
        (/Custom|fixed|custom/.test(q) ? "Fixed dates" : "Rolling");
      a.href = "index.html" + (q ? "?" + q : "") + "#explorer";
      row.append(a);
      for (const [label, action] of [
        ["Update", () => store(name, i)],
        [
          "Rename",
          () => {
            const n = prompt("New name", name);
            if (n !== null) store(n, i, true);
          },
        ],
        ["Delete", () => commit(views.filter((_, j) => j !== i))],
      ]) {
        const b = document.createElement("button");
        b.textContent = label;
        b.onclick = action;
        row.append(b);
      }
      list.append(row);
    });
  }
  el("saveForm").onsubmit = (e) => {
    e.preventDefault();
    store(el("viewName").value, views.length);
  };
  load();
  draw();
}
export function init(save, go) {
  let selected;
  saved(() => selected);
  el("formats").append(el("exports"), el("sdownloads"));
  el("exportOpen").onclick = () => {
    el("download").open = true;
    el("download").querySelector("summary").focus();
  };
  function select(d) {
    selected = d;
    el("exportOpen").disabled =
      el("pack").disabled =
      el("python").disabled =
        !d;
    if (!d) el("download").open = false;
  }
  for (const k of ["pack", "python"])
    el(k).onclick = async () => {
      if (!selected) return;
      const { chart, settings, result, unit, inputs } = selected;
      const figure = el(chart).querySelector("svg")?.cloneNode(true);
      if (!figure) return;
      figure.querySelector("#cursor,#sCursor")?.remove();
      const frozen = structuredClone({ settings, result, unit, inputs });
      el(k).disabled = true;
      try {
        const m = await import("./pack.mjs");
        await m.exportFiles(k, frozen, figure, save);
        el("receipt").textContent =
          "Downloaded the selection captured at click.";
      } catch {
        el("receipt").textContent =
          "Export failed. Reload this release and try again.";
      } finally {
        el(k).disabled = !selected;
      }
    };
  function period(settings, activity, supply) {
    const inputs = settings.dataset
      ? settings.pair === "cross"
        ? { supply, activity }
        : { supply }
      : { activity };
    const result = compare(inputs, settings);
    render(result, settings, go);
    select({
      settings,
      result,
      inputs,
      chart: "comparison",
      unit: metrics.delta[1],
    });
  }
  return { select, period };
}
