import assert from "node:assert/strict";
import { derive } from "./stats.mjs";
import { readFileSync } from "node:fs";
const doc = {
  start: "2024-01-01",
  rows: Array.from({ length: 100 }, (_, i) => [i, 2, 200 - 2 * i, 1]),
};
const s = {
  metric: "TxCnt",
  asset: "both",
  ma: 7,
  z: true,
  corr: 30,
  base: false,
  from: "2024-02-01",
  to: "2024-03-01",
};
const a = derive(doc, s).lines[0][0];
assert.equal(a.smooth, 28);
assert.equal(a.correlation, -1);
assert.ok(Math.abs(a.z - 15.5 / Math.sqrt(899 / 12)) < 1e-12);
assert.equal(derive(doc, { ...s, ma: 90 }).lines[0][0].display, null);
assert.equal(derive(doc, { ...s, base: true }).anchor, s.from);
doc.rows[28][0] = null;
assert.equal(derive(doc, s).lines[0][0].smooth, null);
if (process.argv.includes("--parity"))
  console.log(
    JSON.stringify(JSON.parse(readFileSync(0)).map(([d, s]) => derive(d, s))),
  );
const gaps = {
  start: "2024-02-28",
  rows: [
    [2, 0, 0, 3],
    [0, 1, 9, 3],
    [2, 1, 6, 2],
    [4, 1, 3, 3],
  ],
};
const pair = derive(gaps, {
  ...s,
  ma: 0,
  base: true,
  metric: "ratio",
  to: "2024-03-02",
});
assert.equal(pair.anchor, "2024-03-01");
assert.equal(pair.lines[0][0].raw, null);
assert.equal(pair.lines[0][1].date, "2024-02-29");
assert.equal(pair.lines[1][1].display, null);
assert.equal(pair.lines[0][3].display, 200);
assert.equal(pair.kpis[0].change, null);
const constant = derive({ ...doc, rows: doc.rows.map(() => [4, 4, 4, 4]) }, s)
  .lines[0][0];
assert.equal(constant.correlation, null);
assert.equal(constant.z, null);

import { csvCell, csv } from "./pack.mjs";
for (const payload of [
  "=CMD|'/C calc'!A0",
  "+1+1",
  "-2+3",
  "@SUM(A1)",
  "\t=1+1",
  "\r=1+1",
  "  =HYPERLINK()",
]) {
  assert.ok(
    csvCell(payload).startsWith('"\''),
    "Expected formula neutralization for " + JSON.stringify(payload),
  );
}
assert.equal(csvCell(-1.25), "-1.25");
assert.equal(csvCell("2026-12-13"), '"2026-12-13"');
assert.equal(csvCell(null), "");
const packedCsv = csv({
  lines: [[{ date: "2026-12-13", asset: "=BTC", raw: -3.5 }]],
});
assert.ok(packedCsv.includes('"\'=BTC"'));
assert.ok(packedCsv.includes("-3.5"));

// Verify stale threshold (+66h from end 00:00Z = +42h after end day ends = 18:00 UTC).
const end = "2026-12-13";
const staleAt = (iso) => Date.parse(iso) - Date.parse(end) - 86400000 > 42 * 3600000;
assert.equal(staleAt("2026-12-15T14:37:00Z"), false);
assert.equal(staleAt("2026-12-15T17:59:59Z"), false);
assert.equal(staleAt("2026-12-15T18:00:01Z"), true);
