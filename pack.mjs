import { metrics, version } from "./registry.mjs";
import { query } from "./state.mjs";
const encoder = new TextEncoder(),
  bytes = (s) => encoder.encode(s);
const digest = async (s) =>
  Array.from(
    new Uint8Array(await crypto.subtle.digest("SHA-256", bytes(s))),
    (n) => n.toString(16).padStart(2, "0"),
  ).join("");
function crc(data) {
  let n = -1;
  for (const v of data) {
    n ^= v;
    for (let j = 0; j < 8; j++) n = (n >>> 1) ^ (n & 1 ? 0xedb88320 : 0);
  }
  return ~n;
}
function header(...fields) {
  const out = [];
  for (const [n, size] of fields)
    for (let i = 0; i < size; i++) out.push((n >>> (8 * i)) & 255);
  return new Uint8Array(out);
}
export function archive(files) {
  const parts = [],
    directory = [];
  let offset = 0,
    length = 0;
  for (const [name, text] of Object.entries(files)) {
    if (!/^[a-zA-Z]+\.[a-z]+$/.test(name)) throw Error();
    const data = bytes(text),
      id = bytes(name);
    const common = [
      [20, 2],
      [0, 2],
      [0, 2],
      [0, 2],
      [33, 2],
      [crc(data), 4],
      [data.length, 4],
      [data.length, 4],
      [id.length, 2],
      [0, 2],
    ];
    const local = header([0x04034b50, 4], ...common);
    const entry = header(
      [0x02014b50, 4],
      [20, 2],
      ...common,
      [0, 2],
      [0, 2],
      [0, 2],
      [0, 4],
      [offset, 4],
    );
    parts.push(local, id, data);
    directory.push(entry, id);
    offset += local.length + id.length + data.length;
    length += entry.length + id.length;
    if (offset > 8000000 || directory.length > 16) throw Error();
  }
  const count = directory.length / 2;
  return new Blob(
    [
      ...parts,
      ...directory,
      header(
        [0x06054b50, 4],
        [0, 2],
        [0, 2],
        [count, 2],
        [count, 2],
        [length, 4],
        [offset, 4],
        [0, 2],
      ),
    ],
    { type: "application/zip" },
  );
}
export function csvCell(x) {
  if (x === null || x === undefined) return "";
  if (typeof x !== "string") return String(x);
  const safe = /^[\t\r]|^[\s]*[=+@-]/.test(x) ? "'" + x : x;
  return '"' + safe.replaceAll('"', '""') + '"';
}
export function csv(result) {
  const rows = result.windows
    ? result.windows.flatMap((w, i) =>
        w.selected.flat().map((r) => ({ period: i ? "B" : "A", ...r })),
      )
    : result.lines.flat();
  const keys = Object.keys(rows[0] || { period: 0, date: 0, asset: 0, raw: 0 });
  return (
    [keys, ...rows.map((r) => keys.map((k) => r[k] ?? ""))]
      .map((line) => line.map(csvCell).join(","))
      .join("\r\n") + "\r\n"
  );
}
export async function exportFiles(kind, d, figure, save) {
  const res = await fetch("reproduce.py", {
    signal: AbortSignal.timeout(12000),
  });
  if (!res.ok) throw Error();
  const script = await res.text();
  if (
    (await digest(script)) !==
    document.querySelector('meta[name="reference"]').content
  )
    throw Error();
  if (kind === "python") return save(new Blob([script]), "reproduce.py");
  const { settings: s, result, inputs, unit } = d;
  const sources = Object.values(inputs).map(({ rows, ...meta }) => meta);
  const dates = result.windows
    ? result.dates
    : { from: result.lines[0][0].date, to: result.lines[0].at(-1).date };
  const title = [
    s.compare ? "Period compare" : "Daily UTC",
    s.metric || s.pair,
    unit,
    Object.values(dates).join(" / "),
    "Coin Metrics, Inc · CC BY-NC 4.0 (NonCommercial)",
  ].join(" · ");
  const caption = document.createElementNS(
    "http://www.w3.org/2000/svg",
    "title",
  );
  caption.textContent = title;
  figure.prepend(caption);
  figure.removeAttribute("aria-hidden");
  const method = Object.entries(metrics)
    .map(([k, v]) => k + " — " + v.join(". "))
    .join("\n\n");
  const details =
    "Code (reproduce.py): MIT License (Erer Research Lab).\n" +
    "Data: Coin Metrics, Inc · CC BY-NC 4.0 (NonCommercial) · https://creativecommons.org/licenses/by-nc/4.0/\n" +
    sources
      .map(
        (x) =>
          x.source +
          " · collected " +
          x.collected +
          " · API SHA-256 " +
          x.digest +
          " · release " +
          x.release,
      )
      .join("\n") +
    "\nFiltered and transformed by Erer Research Lab for noncommercial research. UTC. Mutable snapshots can differ from the fixed May 2026 paper. No filling. Log only affects the plot. Daily data include prior warmup in inputs.json.\n";
  const json = (x) => JSON.stringify(x) + "\n";
  const files = {
    "observations.csv": csv(result),
    "inputs.json": json(inputs),
    "analysis.json": json({
      version,
      mathVersion: 1,
      settings: s,
      query: query(s),
      dataset: s.dataset || "activity",
      unit,
      dates,
      sources,
      missing: "null, no fill, complete paired windows",
      expected: result,
    }),
    "figure.svg": new XMLSerializer().serializeToString(figure) + "\n",
    "reproduce.py": script,
    "methodology.md": details + "\n" + method + "\n",
    "README.md":
      "# Evidence Desk\n\n" +
      title +
      "\n\nExtract together. Run python reproduce.py (Python 3.11+, standard library) here to verify and write results.json. Float tolerance 1e-9 absolute or 1e-10 relative. Raw amounts, dates and counts are exact. SHA-256 in manifest.json covers exported bytes, not source authenticity or accuracy. Only run trusted code.\n\n" +
      details,
  };
  const hashes = {};
  for (const [k, v] of Object.entries(files)) hashes[k] = await digest(v);
  files["manifest.json"] = json(hashes);
  save(archive(files), "evidence.zip");
}
