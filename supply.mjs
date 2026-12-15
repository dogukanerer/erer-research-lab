import { day } from "./stats.mjs";
import { draw, png } from "./plot.mjs";
const el = (id) => document.getElementById(id);
export function series(doc, activity, mode, range, fixed) {
  const cross = mode === "cross",
    indexed = cross || mode === "pair";
  const rows = doc.rows
    .map((r, i) => {
      const date = day(doc.start, i);
      const j = cross
        ? (Date.parse(date) - Date.parse(activity.start)) / 86400000
        : 0;
      return { date, pair: [r[0], cross ? activity.rows[j]?.[2] : r[1]] };
    })
    .filter((r) => r.pair[1] !== undefined);
  const selected =
    range === "fixed"
      ? rows.filter((r) => r.date >= fixed.from && r.date <= fixed.to)
      : range === "all"
        ? rows
        : rows.slice(-Number(range));
  const anchor = indexed
    ? selected.find((r) => r.pair.every((x) => Number(x) > 0))
    : null;
  const lines = (indexed ? [0, 1] : [Number(mode === "usdt")]).map((j) =>
    selected.map(({ date, pair }) => {
      const raw = pair[j],
        value = raw === null ? null : Number(raw);
      return {
        date,
        asset: j ? (cross ? "ETH tx" : "USDT") : "USDC",
        tone: j ? "eth" : "btc",
        raw,
        unit: j && cross ? "transactions" : "tokens",
        display: !indexed
          ? value
          : !anchor || date < anchor.date || value === null
            ? null
            : (100 * value) / Number(anchor.pair[j]),
      };
    }),
  );
  return { lines, anchor: anchor?.date ?? null, indexed };
}
export async function mount(activity, save, cell, num) {
  const response = await fetch("data/supply.json", {
    signal: AbortSignal.timeout(12000),
  });
  if (!response.ok) throw Error();
  const doc = await response.json();
  if (
    doc.schema !== "supply-1" ||
    doc.columns.join() !== "usdc_eth,usdt_eth" ||
    doc.metric !== "SplyCur" ||
    doc.network !== "Ethereum" ||
    doc.source !==
      "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics" ||
    doc.creator !== "Coin Metrics, Inc" ||
    doc.license !== "https://creativecommons.org/licenses/by-nc/4.0/" ||
    !/^[0-9a-f]{64}$/.test(doc.digest) ||
    !["UPDATED", "SAME_SOURCE_NO_NEW_DATA", "REFRESH_FAILED"].includes(
      doc.outcome,
    ) ||
    !["checked", "collected"].every(
      (k) => new Date(doc[k]).toISOString() === doc[k].replace("Z", ".000Z"),
    ) ||
    doc.checked < doc.collected ||
    day(doc.start, 0) !== doc.start ||
    !doc.release ||
    doc.release !==
      document.querySelector('meta[name="lab-release"]').content ||
    !/^([0-9a-f]{40})$/.test(doc.release) ||
    !Array.isArray(doc.rows) ||
    doc.rows.length < 455 ||
    doc.rows.length > 1095 ||
    day(doc.start, doc.rows.length - 1) !== doc.end ||
    doc.end >= doc.collected.slice(0, 10) ||
    !doc.rows.every(
      (r) =>
        Array.isArray(r) &&
        r.length === 2 &&
        r.every(
          (v) =>
            v === null ||
            (typeof v === "string" && /^\d{1,15}(\.\d{1,24})?$/.test(v)),
        ),
    )
  )
    throw Error();
  let view, rows, page, meta;
  const plot = () => {
    if (rows?.length && !el("supply").hidden)
      draw(el("splot"), view, { readout: "sread" }, num);
  };
  function table() {
    const body = el("srows").tBodies[0];
    body.replaceChildren();
    for (const r of rows.slice(page * 12, page * 12 + 12)) {
      const tr = body.insertRow();
      for (const v of [
        r.date,
        r.asset,
        r.raw === null ? "—" : num(Number(r.raw)),
        num(r.display),
      ])
        tr.insertCell().textContent = v;
    }
    el("spage").textContent = rows.length
      ? page + 1 + " / " + Math.ceil(rows.length / 12)
      : "0 / 0";
    el("sprev").disabled = page === 0;
    el("snext").disabled = (page + 1) * 12 >= rows.length;
  }
  let settings, notify;
  function show(next, select) {
    settings = next;
    notify = select;
    el("pair").value = next.pair;
    el("srange").value = next.srange;
    el("pinned").hidden = next.srange !== "fixed";

    const mode = el("pair").value,
      cross = mode === "cross";
    view = series(doc, activity, mode, next.srange, next);
    rows = view.lines.flat().sort((a, b) => a.date.localeCompare(b.date));
    page = 0;
    const { rows: unused, ...info } = doc;
    meta = {
      ...info,
      columns: doc.columns.join(" "),
      selection: mode,
      first: rows[0]?.date,
      last: rows.at(-1)?.date,
      anchor: view.anchor,
      displayUnit: view.indexed ? "Base 100" : "tokens",
      transform: view.indexed
        ? "100 × raw / shared-date raw"
        : "Raw native token units",
    };
    if (cross)
      Object.assign(meta, {
        activityMetric: "eth.TxCnt",
        activitySource: activity.source,
        activityCreator: activity.creator,
        activityLicense: activity.license,
        activityCollected: activity.collected,
        activityDigest: activity.digest,
        activityOutcome: activity.outcome,
      });
    el("slegend").textContent = !rows.length
      ? ""
      : view.lines
          .map((l) => l[0].asset + (l[0].tone === "btc" ? " solid" : " dashed"))
          .join("  /  ");
    el("sdates").textContent = !rows.length
      ? "No overlapping dates. Choose a single token."
      : meta.first +
        " — " +
        meta.last +
        " UTC · " +
        (el("srange").value !== "all" &&
        view.lines[0].length < Number(el("srange").value)
          ? "Partial overlap · "
          : "") +
        (view.indexed
          ? view.anchor
            ? "Base 100 on " + view.anchor
            : "No common positive date. Only raw values are available."
          : "Native token units");
    el("smeta").textContent =
      doc.start +
      " — " +
      doc.end +
      " · " +
      doc.rows.length +
      " days. Collected " +
      doc.collected +
      " · Checked " +
      doc.checked +
      " · API SHA-256 " +
      doc.digest +
      (cross
        ? " · ETH transactions from Coin Metrics Community, " +
          activity.collected +
          " · " +
          activity.outcome +
          " · " +
          activity.digest
        : "");
    el("splot").hidden = el("sread").hidden = !rows.length;
    for (const b of el("sdownloads").children)
      b.disabled =
        !rows.length ||
        (b.textContent === "PNG" && view.indexed && !view.anchor);
    table();
    plot();
    notify(
      rows.length
        ? {
            settings,
            inputs: cross ? { supply: doc, activity } : { supply: doc },
            result: view,
            chart: "splot",
            unit: meta.displayUnit,
          }
        : null,
    );
    el("latestStock").textContent = rows.length
      ? view.lines
          .map(
            (l) =>
              l[0].asset +
              " · latest " +
              num(Number(l.at(-1).raw ?? NaN)) +
              " " +
              l[0].unit,
          )
          .join(" / ")
      : "";
  }
  el("sprev").onclick = () => {
    page--;
    table();
  };
  el("snext").onclick = () => {
    page++;
    table();
  };
  for (const b of el("sdownloads").children)
    b.onclick = async () => {
      const type = b.textContent;
      try {
        if (type === "PNG")
          return save(
            await png(el("splot"), [
              "Erer Research Lab   /   Ethereum   /   " +
                el("slegend").textContent,
              el("sdates").textContent,
              "Daily SplyCur" +
                (meta.activityMetric ? " and ETH TxCnt" : "") +
                " adapted from Coin Metrics, Inc · CC BY-NC 4.0 · " +
                doc.license,
              doc.source + " · Chart only · " + doc.collected,
            ]),
            "supply.png",
          );
        if (type === "JSON")
          return save(
            new Blob([JSON.stringify({ ...meta, rows })], {
              type: "application/json",
            }),
            "supply.json",
          );
        const csv = [
          [...Object.keys(rows[0]), ...Object.keys(meta)],
          ...rows.map((r) => [...Object.values(r), ...Object.values(meta)]),
        ]
          .map((r) => r.map(cell).join(","))
          .join("\r\n");
        save(new Blob([csv], { type: "text/csv;charset=utf-8" }), "supply.csv");
      } catch {
        el("supplyStatus").textContent = "Download failed. Try another format.";
      }
    };
  function clock() {
    const age = Date.now() - Date.parse(doc.end) - 86400000;
    el("supplyStatus").textContent =
      (doc.outcome === "REFRESH_FAILED"
        ? "Refresh failed · "
        : doc.outcome.replaceAll("_", " ") + " · ") +
      (age < 0 || Date.parse(doc.checked) > Date.now()
        ? "Clock mismatch · "
        : age > 42 * 3600000
          ? "Stale · "
          : "") +
      "Latest " +
      doc.end +
      " UTC";
  }
  clock();
  setInterval(clock, 60000);
  if (!activity || activity.release !== doc.release) {
    const cross = el("pair").querySelector('[value="cross"]');
    cross.disabled = true;
    cross.textContent = "ETH comparison unavailable";
    el("pair").value = "pair";
  }
  new ResizeObserver(plot).observe(el("splot"));
  new MutationObserver(plot).observe(document.documentElement, {
    attributes: true,
    attributeFilter: ["data-theme"],
  });
  return { doc, show, state: () => settings };
}
