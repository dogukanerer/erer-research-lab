import { annotate } from "./events.mjs";
import { derive, day } from "./stats.mjs";
import { draw, png } from "./plot.mjs";
const el = (id) => document.getElementById(id);
const fmt = new Intl.NumberFormat("en-US", { maximumFractionDigits: 3 });
const num = (v) => (Number.isFinite(v) ? fmt.format(v) : "—");
const concise = new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 });
const pct = (v) => (v === null ? "—" : concise.format(100 * v) + "%");
import { read, write, defaults, toggles, valid, query } from "./state.mjs";
import { init } from "./desk.mjs";
const size = 12;
let data, s, view, rows, page, unit;
function navigate(push = true) {
  if (s.range !== "Custom") {
    s.to = data.end;
    s.from =
      s.range === "ALL"
        ? data.start
        : day(data.end, 1 - { "30D": 30, "90D": 90, "1Y": 365 }[s.range]);
  }
  if (
    s.range !== "Custom" ||
    s.from !== "2026-05-17" ||
    s.to !== "2026-05-23" ||
    s.asset !== "both" ||
    s.metric !== "TxCnt" ||
    s.ma ||
    s.log ||
    s.events ||
    s.base ||
    s.z ||
    s.corr
  )
    s.context = "";
  el("paper").hidden = !s.context;
  current = s;
  write(s, push);
  el("method").href =
    "notes.html#method-" + (s.corr ? "corr" : s.z ? "z" : s.metric);
  for (const k of ["asset", "metric", "ma", "corr", "from", "to"])
    el(k).value = s[k];
  for (const k of toggles) el(k).checked = s[k];
  for (const b of el("ranges").children)
    b.setAttribute("aria-pressed", b.textContent === s.range);
  el("custom").hidden = s.range !== "Custom";
  view = derive(data, s);
  page = 0;
  el("legend").children[0].hidden = s.asset === "eth";
  el("legend").children[1].hidden = s.asset === "btc";
  rows = view.lines.flat().sort((a, b) => {
    const x = a[s.sort],
      y = b[s.sort];
    if (x === y) return 0;
    if (x === null) return 1;
    if (y === null) return -1;
    return (x > y ? 1 : -1) * (s.dir === "asc" ? 1 : -1);
  });
  unit = el("metric").selectedOptions[0].text;
  const lines = view.lines[0],
    span = lines.length
      ? lines[0].date + " — " + lines.at(-1).date
      : "No overlap";
  el("extent").textContent = span;
  el("units").textContent = s.base
    ? "Index · base 100"
    : s.metric === "ratio"
      ? "Transactions per active address"
      : "Count per day";
  el("title").textContent =
    unit +
    (s.ma ? " · MA" + s.ma : "") +
    (s.base ? " · Index" : "") +
    (s.log ? " · Log" : "");
  el("detail").textContent = [
    s.base ? "Base 100 · " + (view.anchor || "No positive common anchor") : "",
    s.log ? "Log excludes zero, negative and missing points." : "",
    s.z ? "Dots flag |z| ≥ 2 against the prior 30 days." : "",
    s.corr
      ? "BTC × ETH · " +
        s.corr +
        " paired levels. Trend can inflate correlation."
      : "",
    s.range === "Custom" && (s.from < data.start || s.to > data.end)
      ? "Clipped to available dates."
      : "",
  ]
    .filter(Boolean)
    .join(" ");
  el("summary").innerHTML = view.kpis
    .map(
      (k) =>
        '<section class="' +
        k.asset +
        '"><h3>' +
        k.asset.toUpperCase() +
        " <small>" +
        (k.date || "") +
        "</small></h3><dl>" +
        Object.entries({
          Latest: num(k.latest),
          "Period change": pct(k.change),
          "Daily variability": pct(k.variability),
          Coverage: k.n + " / " + k.days,
          Mean:
            k.mean === null
              ? "—"
              : s.metric === "ratio"
                ? num(k.mean)
                : concise.format(k.mean),
          Median: num(k.median),
          Low: num(k.min),
          High: num(k.max),
        })
          .map(
            ([name, value]) =>
              "<div><dt>" + name + "</dt><dd>" + value + "</dd></div>",
          )
          .join("") +
        "</dl></section>",
    )
    .join("");
  el("stage").hidden = !rows.length;
  el("count").textContent = rows.length
    ? rows.length +
      " daily rows · " +
      unit +
      " · " +
      (s.ma ? "MA" + s.ma : "Raw") +
      (s.base ? " indexed" : "")
    : "No observations match. Reset to the latest 90 days.";
  for (const b of el("exports").children) b.disabled = !rows.length;
  plot();
  table();
  desk.select(
    rows.length
      ? {
          settings: s,
          inputs: { activity: data },
          result: view,
          chart: "chart",
          unit,
        }
      : null,
  );
}
function plot() {
  if (rows?.length && !el("workbench").hidden) {
    draw(el("chart"), view, s, num);
    annotate(view.lines[0], s);
  }
}
function table() {
  const body = el("values").tBodies[0];
  body.replaceChildren();
  for (const r of rows.slice(page * size, (page + 1) * size)) {
    const tr = body.insertRow();
    for (const x of [
      r.date,
      r.asset.toUpperCase(),
      num(r.raw),
      num(r.display),
      num(r.z) + (r.flag ? " *" : ""),
      num(r.correlation),
    ])
      tr.insertCell().textContent = x;
  }
  for (const b of document.querySelectorAll("[data-sort]")) {
    b.parentNode.removeAttribute("aria-sort");
    if (b.dataset.sort === s.sort)
      b.parentNode.setAttribute(
        "aria-sort",
        s.dir === "asc" ? "ascending" : "descending",
      );
  }
  el("page").textContent = rows.length
    ? page + 1 + " / " + Math.ceil(rows.length / size)
    : "0 / 0";
  el("prev").disabled = !page;
  el("next").disabled = (page + 1) * size >= rows.length;
}
function save(blob, name) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
function cell(x) {
  if (x === null) return "";
  if (typeof x !== "string") return String(x);
  return (
    '"' +
    (/^[\t\r]|^[\s]*[=+@-]/.test(x) ? "'" : "") +
    x.replaceAll('"', '""') +
    '"'
  );
}
async function download(type) {
  const { rows: ignored, ...info } = data;
  const meta = {
    ...info,
    columns: data.columns.join(" "),
    ...s,
    unit,
    anchor: view.anchor,
    visibleStart: view.lines[0][0].date,
    visibleEnd: view.lines[0].at(-1).date,
    changes:
      info.changes +
      " Filtered and derived in Erer Research Lab. MA includes target. z uses prior 30 population SD. Pearson uses raw paired levels. Log is visual only.",
  };
  try {
    if (type === "png")
      return save(
        await png(el("chart"), [
          "Erer Research Lab  /  " +
            el("title").textContent +
            "  /  " +
            el("extent").textContent,
          view.kpis
            .map((k) => (k.asset === "btc" ? "BTC solid" : "ETH dashed"))
            .join("   ·   ") +
            "   " +
            el("detail").textContent,
          "Daily UTC counts adapted from Coin Metrics, Inc · CC BY-NC 4.0 · " +
            info.license,
          info.source + " · Chart only, see JSON for full data.",
        ]),
        "activity.png",
      );
    if (type === "json")
      return save(
        new Blob([JSON.stringify({ ...meta, rows })], {
          type: "application/json",
        }),
        "activity.json",
      );
    const csv = [
      [
        ...Object.keys(rows[0]),
        ...Object.keys(meta).map((k) =>
          Object.hasOwn(rows[0], k) ? "option_" + k : k,
        ),
      ],
      ...rows.map((r) => [...Object.values(r), ...Object.values(meta)]),
    ]
      .map((row) => row.map(cell).join(","))
      .join("\r\n");
    save(new Blob([csv], { type: "text/csv;charset=utf-8" }), "activity.csv");
  } catch {
    el("count").textContent =
      "Download failed. Retry or choose another format.";
  }
}
function clock() {
  const age = Date.now() - Date.parse(data.end) - 86400000;
  el("status").textContent =
    (data.outcome === "REFRESH_FAILED" ? "Refresh failed · " : "") +
    (age < 0 || Date.parse(data.checked) > Date.now()
      ? "Clock mismatch"
      : age > 42 * 3600000
        ? "Stale"
        : "Within 42h") +
    " · Latest " +
    data.end +
    " UTC";
}
async function start() {
  const res = await fetch("data/latest.json", {
    signal: AbortSignal.timeout(12000),
  });
  if (!res.ok) throw Error();
  data = await res.json();
  if (
    !/^[0-9a-f]{40}$/.test(data.release) ||
    data.release !==
      document.querySelector('meta[name="lab-release"]').content ||
    data.schema !== 5 ||
    data.creator !== "Coin Metrics, Inc" ||
    data.source !==
      "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics" ||
    data.license !== "https://creativecommons.org/licenses/by-nc/4.0/" ||
    data.columns.join() !== "btc.TxCnt,btc.AdrActCnt,eth.TxCnt,eth.AdrActCnt" ||
    !valid(data.start) ||
    !valid(data.end) ||
    !valid(data.requestedEnd) ||
    day(data.start, 1094) !== data.requestedEnd ||
    !["collected", "checked"].every(
      (k) => new Date(data[k]).toISOString() === data[k].replace("Z", ".000Z"),
    ) ||
    data.checked < data.collected ||
    data.end > data.requestedEnd ||
    data.requestedEnd >= data.collected.slice(0, 10) ||
    !["UPDATED", "SAME_SOURCE_NO_NEW_DATA", "REFRESH_FAILED"].includes(
      data.outcome,
    ) ||
    !/^[a-f0-9]{64}$/.test(data.digest) ||
    !Array.isArray(data.rows) ||
    data.rows.length < 455 ||
    data.rows.length > 1095 ||
    day(data.start, data.rows.length - 1) !== data.end ||
    data.rows.at(-1).includes(null) ||
    !data.rows.every(
      (r) =>
        r.length === 4 &&
        r.every((x) => x === null || (Number.isSafeInteger(x) && x >= 0)),
    )
  )
    throw Error();
  const paired = data.rows.filter((r) => !r.includes(null)).length;
  if (paired < Math.max(455, data.rows.length * 0.99)) throw Error();
  el("info").textContent =
    data.start +
    " — " +
    data.end +
    " · " +
    paired +
    " paired days / " +
    data.rows.length +
    " calendar days. Collected " +
    data.collected +
    " · Checked " +
    data.checked +
    " · " +
    data.outcome;
  el("digest").textContent =
    "API response SHA-256 " + data.digest + " · Release " + data.release;
  el("span").textContent =
    data.rows.length.toLocaleString("en-US") +
    " days  /  " +
    data.start +
    " – " +
    data.end +
    " UTC";
  clock();
  setInterval(clock, 60000);
  window.addEventListener("pageshow", clock);
  for (const k of ["asset", "metric", "ma", "corr", ...toggles])
    el(k).onchange = (e) => {
      s[k] = toggles.includes(k)
        ? e.target.checked
        : typeof defaults[k] === "number"
          ? Number(e.target.value)
          : e.target.value;
      navigate();
    };
  for (const b of el("ranges").children)
    b.onclick = () => {
      if (b.textContent === "Custom") {
        el("custom").hidden = false;
        el("from").focus();
        return;
      }
      s.range = b.textContent;
      navigate();
    };
  el("custom").onsubmit = (e) => {
    e.preventDefault();
    const a = el("from").value,
      b = el("to").value;
    if (!valid(a) || !valid(b) || a > b) {
      el("count").textContent = "Choose a valid date range in order.";
      return;
    }
    Object.assign(s, { range: "Custom", from: a, to: b });
    navigate();
  };
  el("reset").onclick = () => {
    s = { ...defaults };
    navigate();
  };
  el("clearPaper").onclick = () => {
    el("reset").click();
    el("networkTab").focus();
  };

  el("prev").onclick = () => {
    page--;
    table();
  };
  el("next").onclick = () => {
    page++;
    table();
  };
  for (const b of document.querySelectorAll("[data-sort]"))
    b.onclick = () => {
      s.dir = s.sort === b.dataset.sort && s.dir === "asc" ? "desc" : "asc";
      s.sort = b.dataset.sort;
      navigate();
    };
  for (const b of el("exports").children) b.onclick = () => download(b.id);
  new ResizeObserver(plot).observe(el("chart"));
  new MutationObserver(plot).observe(document.documentElement, {
    attributes: true,
    attributeFilter: ["data-theme"],
  });
}

let pending,
  adapter,
  generation = 0;
const desk = init(save, go);
function go(next, push = true) {
  const id = ++generation,
    isSupply = next.dataset === "supply",
    compare = !!next.compare;
  write(next, push);
  desk.select(null);
  el("receipt").textContent = "";
  el("workbench").hidden = isSupply || compare;
  el("supply").hidden = !isSupply;
  el("paper").hidden = true;
  el("periodDesk").hidden = !compare;
  el("periodDesk").classList.toggle("loading", compare);
  el("supply").classList.toggle("loading", isSupply && !compare);
  el("supply").hidden = !isSupply || compare;
  el("span").textContent = isSupply
    ? "Ethereum · Coin Metrics · UTC"
    : data
      ? data.start + " – " + data.end + " UTC"
      : "Loading coverage…";
  el("networkTab").setAttribute("aria-pressed", !isSupply);
  el("supplyTab").setAttribute("aria-pressed", isSupply);
  el("compare").setAttribute("aria-pressed", compare);
  el("compare").textContent = compare ? "Chart" : "Compare";
  el("exports").hidden = isSupply || compare;
  el("sdownloads").hidden = !isSupply || compare;
  el("retry").hidden = true;
  el("notice").textContent = "";
  el("supplyView").hidden = true;
  if (compare) el("periodDesk").replaceChildren();
  current = next;
  ready.then(async () => {
    if (id !== generation) return;
    if (isSupply) el("span").textContent = "Ethereum · Coin Metrics · UTC";
    if (isSupply && el("supplyTab").hidden) {
      el("notice").textContent = "Supply unavailable.";
      return;
    }
    if (isSupply) {
      if (!adapter) el("supplyStatus").textContent = "Loading Ethereum supply…";
      try {
        pending ??= import("./supply.mjs").then((m) =>
          m.mount(data, save, cell, num),
        );
        adapter = await pending;
      } catch {
        pending = null;
        if (id === generation) {
          el("periodDesk").classList.remove("loading");
          el("supply").classList.remove("loading");
          el("supply").hidden = false;
          el("supplyStatus").textContent = "Supply unavailable. Try again.";
          el("retry").hidden = false;
        }
        return;
      }
      if (id !== generation) return;
      if (next.pair === "cross" && !data) {
        el("notice").textContent =
          "ETH comparison unavailable. Choose Ethereum supply.";
        return;
      }
    } else if (!data) {
      el("notice").textContent = "Network activity unavailable.";
      return;
    }
    if (compare) {
      desk.period(next, data, adapter?.doc);
      el("periodDesk").classList.remove("loading");
    } else if (isSupply) {
      el("supplyView").hidden = false;
      adapter.show(next, desk.select);
      el("supply").classList.remove("loading");
    } else {
      s = next;
      navigate(false);
      el("advanced").open = Boolean(s.corr || s.ma || s.base || s.log || s.z);
    }
  });
}
let current;
el("networkTab").onclick = () => go(s || { ...defaults });
el("supplyTab").onclick = () =>
  go(adapter?.state() || { dataset: "supply", pair: "pair", srange: "90" });
el("retry").onclick = () => go(current, false);
el("compare").onclick = () => {
  const p = new URLSearchParams(query(current));
  if (current.compare) p.delete("compare");
  else p.set("compare", "30");
  go(read(p.toString()));
};
el("share").onclick = () => window.copyText(location.href, el("share"));
window.onpopstate = () => go(read(), false);
const ready = start().catch((e) => {
  data = null;
  el("span").textContent = "Network data unavailable";
  el("status").textContent =
    "Data unavailable. Reload or open the fixed study.";
  el("stage").hidden = true;
  document
    .querySelectorAll("#workbench button,#workbench input,#workbench select")
    .forEach((n) => (n.disabled = true));
});

const initial = read(),
  direct = !!location.search;
go(initial, false);
if (direct || location.hash === "#explorer") {
  el("explorer").focus({ preventScroll: true });
  el("explorer").scrollIntoView({ behavior: "instant" });
}
el("pair").onchange = el("srange").onchange = () =>
  go({ ...current, pair: el("pair").value, srange: el("srange").value });
