import { day } from "./stats.mjs";
export const dateKeys = ["a0", "a1", "b0", "b1"];
export const defaults = {
  events: false,
  context: "",
  asset: "both",
  metric: "TxCnt",
  range: "90D",
  ma: 0,
  corr: 0,
  base: false,
  z: false,
  log: false,
  sort: "date",
  dir: "desc",
};
const allowed = {
  asset: ["both", "btc", "eth"],
  metric: ["TxCnt", "AdrActCnt", "ratio"],
  range: ["30D", "90D", "1Y", "ALL", "Custom"],
  ma: ["0", "7", "30", "90"],
  corr: ["0", "30", "90"],
  sort: ["date", "asset", "raw", "display"],
  dir: ["asc", "desc"],
};
export const toggles = ["base", "log", "z", "events"],
  size = 12;

export const valid = (d) =>
  /^\d{4}-\d\d-\d\d$/.test(d) &&
  Number.isFinite(Date.parse(d)) &&
  d >= "2000-01-01" &&
  d <= "2100-12-31" &&
  day(d, 0) === d;
export function read(search = location.search) {
  const p = new URLSearchParams(search.length <= 512 ? search : "");
  const a = { ...defaults };
  for (const [k, options] of Object.entries(allowed)) {
    const v = p.get(k);
    if (options.includes(v)) a[k] = typeof a[k] === "number" ? Number(v) : v;
  }
  for (const k of toggles) a[k] = p.get(k) === "1";
  if (a.range === "Custom") {
    if (
      ["from", "to"].every((k) => valid(p.get(k))) &&
      p.get("from") <= p.get("to")
    ) {
      a.from = p.get("from");
      a.to = p.get("to");
    } else a.range = "90D";
  }
  const preset = {
    range: "Custom",
    from: "2026-05-17",
    to: "2026-05-23",
    asset: "both",
    metric: "TxCnt",
    ma: "0",
    log: "0",
    events: "0",
    base: "0",
    z: "0",
    corr: "0",
  };
  if (
    p.get("context") === "activity-week" &&
    p.getAll("context").length === 1 &&
    Object.entries(preset).every(
      ([k, v]) =>
        p.getAll(k).length <= 1 &&
        (p.get(k) ?? String(defaults[k] === false ? 0 : defaults[k])) === v,
    )
  )
    a.context = "activity-week";
  const supply = p.get("dataset") === "supply";
  const r = supply
    ? {
        dataset: "supply",
        pair: ["usdc", "usdt", "cross"].includes(p.get("pair"))
          ? p.get("pair")
          : "pair",
        srange: ["30", "365", "all"].includes(p.get("srange"))
          ? p.get("srange")
          : "90",
      }
    : a;
  if (
    supply &&
    p.get("srange") === "fixed" &&
    valid(p.get("from")) &&
    valid(p.get("to")) &&
    p.get("from") <= p.get("to")
  )
    Object.assign(r, { srange: "fixed", from: p.get("from"), to: p.get("to") });
  const mode = p.get("compare");
  if (
    ["7", "30", "90", "365"].includes(mode) ||
    (mode === "custom" &&
      dateKeys.every((k) => valid(p.get(k))) &&
      p.get("a0") <= p.get("a1") &&
      p.get("a1") < p.get("b0") &&
      p.get("b0") <= p.get("b1"))
  ) {
    const c = supply
      ? { dataset: "supply", pair: r.pair }
      : { asset: a.asset, metric: a.metric };
    c.compare = mode;
    if (mode === "custom") for (const k of dateKeys) c[k] = p.get(k);
    return c;
  }
  return r;
}

export function query(s) {
  const p = new URLSearchParams();
  for (const k of Object.keys(defaults).concat([
    "dataset",
    "pair",
    "srange",
    "compare",
    ...dateKeys,
  ]))
    if (s[k] !== undefined && s[k] !== defaults[k])
      p.set(k, s[k] === true ? "1" : s[k]);
  if (s.range === "Custom" || s.srange === "fixed") {
    p.set("from", s.from);
    p.set("to", s.to);
  }
  return p.toString();
}
export function write(s, push) {
  const q = query(s),
    url =
      location.pathname +
      (q ? "?" + q : "") +
      (push || location.hash === "#explorer" ? "#explorer" : location.hash);
  if (push && url !== location.pathname + location.search + location.hash)
    history.pushState(null, "", url);
  else history.replaceState(null, "", url);
}
