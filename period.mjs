import { day, derive } from "./stats.mjs";
import { dateKeys, read, query } from "./state.mjs";
import { metrics } from "./registry.mjs";
export function difference(b, a) {
  const scaled = (x) => {
    const [i, f = ""] = x.split(".");
    return BigInt(i + f.padEnd(24, "0"));
  };
  const d = scaled(b) - scaled(a),
    digits = String(d < 0n ? -d : d).padStart(25, "0");
  return (
    (d < 0n ? "-" : "") +
    digits.slice(0, -24) +
    ("." + digits.slice(-24)).replace(/0+$/, "").replace(/\.$/, "")
  );
}
function relative(b, a, delta) {
  return Number(a) > 0 ? (100 * Number(delta)) / Number(a) : null;
}
export function compare(inputs, s) {
  const { activity, supply } = inputs,
    stock = !!s.dataset,
    cross = s.pair === "cross";
  const end = stock
    ? cross && activity.end < supply.end
      ? activity.end
      : supply.end
    : activity.end;
  const n = Number(s.compare);
  const dates =
    s.compare === "custom"
      ? Object.fromEntries(dateKeys.map((k) => [k, s[k]]))
      : {
          a0: day(end, 1 - 2 * n),
          a1: day(end, -n),
          b0: day(end, 1 - n),
          b1: end,
        };
  const { a0, a1, b0, b1 } = dates;
  const lines = stock
    ? (["pair", "cross"].includes(s.pair)
        ? [0, 1]
        : [Number(s.pair === "usdt")]
      ).map((j) =>
        supply.rows.map((r, i) => {
          const date = day(supply.start, i),
            tx = cross && j === 1;
          const raw = tx
            ? (activity.rows[
                (Date.parse(date) - Date.parse(activity.start)) / 86400000
              ]?.[2] ?? null)
            : r[j];
          return {
            asset: j ? (tx ? "ETH tx" : "USDT") : "USDC",
            date,
            raw,
            unit: tx ? "transactions" : "tokens",
          };
        }),
      )
    : derive(activity, { asset: s.asset, metric: s.metric, from: a0, to: b1 })
        .lines;
  const names = stock
    ? s.pair === "pair"
      ? ["USDC", "USDT"]
      : cross
        ? ["USDC", "ETH tx"]
        : [s.pair.toUpperCase()]
    : s.asset === "both"
      ? ["btc", "eth"]
      : [s.asset];
  const windows = [
    [a0, a1],
    [b0, b1],
  ].map(([from, to]) => {
    const selected = lines.map((l) =>
      l.filter((r) => r.date >= from && r.date <= to),
    );
    const expected = 1 + (Date.parse(to) - Date.parse(from)) / 86400000;
    const paired = selected[0]
      .map((_, i) => i)
      .filter((i) => selected.every((l) => l[i].raw !== null));
    const count = paired.length;
    const stats = selected.map((l, i) => {
      const asset = names[i],
        token = stock && asset !== "ETH tx",
        unit = token
          ? "tokens"
          : stock || s.metric === "TxCnt"
            ? "transactions/day"
            : s.metric === "ratio"
              ? "tx/address"
              : "addresses/day";
      const row = { asset, unit, value: null };
      if (count !== expected) return row;
      if (token) {
        const start = l[0].raw,
          value = l.at(-1).raw,
          net = difference(value, start);
        return {
          ...row,
          start,
          value,
          net,
          percent: relative(value, start, net),
        };
      }
      const sum = l.reduce((a, b) => a + b.raw, 0);
      if (unit === "transactions/day") row.total = sum;
      row.value = sum / count;
      return row;
    });
    return {
      from,
      to,
      expected,
      count,
      first: selected[0][paired[0]]?.date ?? null,
      last: selected[0][paired.at(-1)]?.date ?? null,
      stats,
      selected,
    };
  });
  const changes = windows[0].stats.map(({ asset, unit, value: a }, i) => {
    const b = windows[1].stats[i].value;
    const delta =
      a === null || b === null
        ? null
        : unit === "tokens"
          ? difference(b, a)
          : b - a;
    return {
      asset,
      unit,
      delta,
      percent: delta === null ? null : relative(b, a, delta),
    };
  });
  return { dates, windows, changes };
}
const el = (id) => document.getElementById(id);
export function render(result, s, go) {
  const box = el("periodDesk"),
    { dates, windows, changes } = result;
  box.innerHTML =
    '<h2>Period compare</h2><form><label>Measure<select id="measure"></select></label><label>Days per period<select id="duration"></select></label><button>Apply comparison</button></form><p role="status" id="periodError"></p><div id="comparison"></div><div class="scroll" tabindex="0" role="region" aria-label="Period comparison"><table><caption>Common complete UTC observations · A then B</caption><thead><tr><th>Measure</th><th>A</th><th>B</th><th>B − A</th><th>Relative</th></tr></thead><tbody></tbody></table></div>';
  const form = box.querySelector("form"),
    btn = form.querySelector("button");
  for (const [v, t] of Object.entries(
    s.dataset
      ? {
          pair: "USDC + USDT",
          usdc: "USDC",
          usdt: "USDT",
          cross: "USDC and ETH transactions",
        }
      : {
          TxCnt: metrics.TxCnt[0],
          AdrActCnt: metrics.AdrActCnt[0],
          ratio: metrics.ratio[0],
        },
  ))
    el("measure").add(new Option(t, v));
  el("measure").value = s.pair || s.metric;
  for (const v of ["7", "30", "90", "365", "custom"])
    el("duration").add(new Option(v, v));
  el("duration").value = s.compare;
  for (const [i, k] of dateKeys.entries()) {
    const label = document.createElement("label"),
      input = document.createElement("input");
    input.type = "date";
    input.id = k;
    input.required = true;
    input.value = dates[k];
    label.append(["A start", "A end", "B start", "B end"][i], input);
    form.insertBefore(label, btn);
  }
  function custom() {
    for (const k of dateKeys)
      el(k).parentElement.hidden = el(k).disabled =
        el("duration").value !== "custom";
  }
  custom();
  el("duration").onchange = custom;
  form.onsubmit = (e) => {
    e.preventDefault();
    const next = {
      ...s,
      compare: el("duration").value,
      [s.dataset ? "pair" : "metric"]: el("measure").value,
    };
    for (const k of dateKeys) next[k] = el(k).value;
    const safe = read(query(next));
    if (!safe.compare) {
      el("periodError").textContent =
        "Check dates. A must finish before B starts.";
      return;
    }
    go(safe);
  };
  const add = (text) => {
    const p = document.createElement("p");
    p.textContent = text;
    box.append(p);
    return p;
  };
  const label = windows
    .map(
      (w, i) =>
        (i ? "B" : "A") +
        "  " +
        w.from +
        " – " +
        w.to +
        " · " +
        w.count +
        "/" +
        w.expected +
        " days" +
        (w.count < w.expected
          ? " · Unavailable. Common coverage " +
            (w.first ? w.first + " – " + w.last : "none")
          : ""),
    )
    .join("   /   ");
  form.after(add(label));
  const fmt = (v) =>
    v === null
      ? "—"
      : typeof v === "string"
        ? v
        : Number(v).toLocaleString("en-US", { maximumFractionDigits: 5 });
  const css = getComputedStyle(document.documentElement),
    c = (k) => css.getPropertyValue("--" + k).trim();
  const width = Math.max(270, box.clientWidth);
  let svg =
    '<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Period A and B by measure, independent scales" width="' +
    width +
    '" height="' +
    changes.length * 104 +
    '" font-family="system-ui" font-size="13" fill="' +
    c("ink") +
    '"><rect width="100%" height="100%" fill="' +
    c("paper") +
    '"/>';
  const row = (values) => {
    const tr = box.querySelector("tbody").insertRow();
    for (const v of values) tr.insertCell().textContent = v;
  };
  changes.forEach(({ asset, unit, delta, percent }, i) => {
    const stats = windows.map((w) => w.stats[i]),
      title =
        asset.toUpperCase() +
        " · " +
        (unit === "tokens" ? "closing tokens" : "mean " + unit),
      y = 104 * i + 22;
    svg += '<text x="0" y="' + y + '">' + title + "</text>";
    const max = Math.max(...stats.map((r) => Number(r.value)), 0);
    stats.forEach(({ value }, j) => {
      const w =
        value === null || !max ? 0 : ((width - 28) * Number(value)) / max;
      svg +=
        '<text x="0" y="' +
        (y + 28 + j * 28) +
        '">' +
        (j ? "B" : "A") +
        '</text><rect x="24" y="' +
        (y + 16 + j * 28) +
        '" height="12" width="' +
        w +
        '" fill="' +
        c(j ? "eth" : "btc") +
        '"/>';
    });
    row([
      title,
      ...stats.map((r) => fmt(r.value)),
      fmt(delta),
      percent === null ? "—" : fmt(percent) + "%",
    ]);
    for (const [k, t] of Object.entries(
      unit === "tokens"
        ? {
            start: "Opening tokens",
            net: "Within-period change",
            percent: "Within-period %",
          }
        : unit === "transactions/day"
          ? { total: "Transactions · total" }
          : {},
    ))
      row([
        asset + " · " + t,
        ...stats.map((r) => fmt(r[k] ?? null)),
        "—",
        "—",
      ]);
  });
  el("comparison").innerHTML = svg + "</svg>";
  add(
    "Coin Metrics · UTC · CC BY-NC 4.0 (NonCommercial) · Code: MIT. Each pair has its own zero-based scale. Only complete paired windows are compared. No filling. Unequal totals are not comparable. Changes use daily means or closing tokens. Ratios average daily values. Addresses can repeat. Ethereum stocks do not measure flows or USD.",
  );
  const a = document.createElement("a");
  a.href = "notes.html#method-delta";
  a.textContent = "Period methods →";
  box.append(a);
}
