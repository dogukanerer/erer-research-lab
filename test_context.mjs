import assert from "node:assert/strict";
import { groups, events } from "./events.mjs";
import { series } from "./supply.mjs";
assert.equal(new Set(events.map((e) => e.id)).size, events.length);
for (const e of events) {
  assert.ok(
    ["www.sec.gov", "blog.ethereum.org"].includes(
      new URL(e.source_url).hostname,
    ),
  );
  assert.equal(new Date(e.date).toISOString().slice(0, 10), e.date);
}
assert.equal(groups(events, "2030-01-01", "2030-02-01", "both", 320).length, 0);
assert.equal(
  groups([...events, events[0]], "2024-01-10", "2024-01-10", "btc", 320)[0]
    .events.length,
  2,
);
const d = {
  start: "2026-02-01",
  rows: [
    ["0", "1"],
    [null, "2"],
    ["4", "0"],
    ["5", "1"],
    ["6", "2"],
  ],
};
const result = series(d, null, "pair", "all");
assert.equal(result.anchor, "2026-02-04");
assert.deepEqual(
  result.lines[0].map((x) => x.display),
  [null, null, null, 100, 120],
);
assert.equal(series(d, null, "usdc", "all").lines[0][0].display, 0);
const cross = series(
  d,
  {
    start: "2026-02-02",
    rows: [
      [0, 0, 2],
      [0, 0, 4],
      [0, 0, 8],
    ],
  },
  "cross",
  "all",
);
assert.equal(cross.anchor, "2026-02-03");
assert.equal(cross.lines[1][2].display, 200);
assert.equal(
  series(d, { start: "2026-03-02", rows: [[0, 0, 2]] }, "cross", "all").lines[0]
    .length,
  0,
);
