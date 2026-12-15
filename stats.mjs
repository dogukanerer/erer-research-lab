export const day = (start, i) =>
  new Date(Date.parse(start) + i * 86400000).toISOString().slice(0, 10);
const ok = Number.isFinite;
const mean = (xs) => xs.reduce((s, x) => s + x, 0) / xs.length;
const squares = (xs) => xs.reduce((s, x) => s + x * x, 0);
function centered(xs) {
  const m = mean(xs.map((x) => x - xs[0]));
  return xs.map((x) => x - xs[0] - m);
}
function windowAt(xs, i, n) {
  if (i + 1 < n) return null;
  const a = xs.slice(i + 1 - n, i + 1);
  return a.every(ok) ? a : null;
}
function pearson(x, y) {
  if (!x || !y) return null;
  const a = centered(x),
    b = centered(y);
  const r =
    a.reduce((s, v, i) => s + v * b[i], 0) / Math.sqrt(squares(a) * squares(b));
  return ok(r) && Math.abs(r) <= 1 + 1e-12
    ? Math.max(-1, Math.min(1, r))
    : null;
}
function summary(asset, list) {
  const rows = list.filter((r) => ok(r.raw)),
    xs = rows.map((r) => r.raw),
    n = xs.length;
  const sorted = [...xs].sort((x, y) => x - y),
    changes = [];
  list.forEach((r, i) => {
    if (i && list[i - 1].raw > 0 && ok(r.raw))
      changes.push(r.raw / list[i - 1].raw - 1);
  });
  return {
    asset,
    n,
    days: list.length,
    latest: xs.at(-1) ?? null,
    date: rows.at(-1)?.date ?? null,
    mean: n ? mean(xs) : null,
    median: n ? (sorted[n >> 1] + sorted[(n - 1) >> 1]) / 2 : null,
    min: sorted[0] ?? null,
    max: sorted.at(-1) ?? null,
    change: n >= 2 && xs[0] > 0 ? xs.at(-1) / xs[0] - 1 : null,
    variability:
      changes.length > 1
        ? Math.sqrt(squares(centered(changes)) / (changes.length - 1))
        : null,
  };
}
export function derive(doc, s) {
  const dates = doc.rows.map((_, i) => day(doc.start, i));
  const values = [0, 2].map((j) =>
    doc.rows.map((r) =>
      s.metric === "ratio"
        ? r[j + 1] > 0 && ok(r[j])
          ? r[j] / r[j + 1]
          : null
        : r[j + Number(s.metric === "AdrActCnt")],
    ),
  );
  const ids = s.asset === "both" ? [0, 1] : [Number(s.asset === "eth")];
  const idx = dates
    .map((_, i) => i)
    .filter((i) => dates[i] >= s.from && dates[i] <= s.to);
  const lines = ids.map((j) =>
    idx.map((i) => {
      const xs = values[j],
        raw = xs[i],
        ma = windowAt(xs, i, s.ma || 1);
      const prior = s.z ? windowAt(xs, i - 1, 30) : null;
      const sd = prior ? Math.sqrt(squares(centered(prior)) / 30) : 0;
      const z = sd && ok(raw) ? (raw - mean(prior)) / sd : null;
      const corr = s.corr
        ? pearson(...values.map((a) => windowAt(a, i, s.corr)))
        : null;
      return {
        date: dates[i],
        asset: j ? "eth" : "btc",
        TxCnt: doc.rows[i][2 * j],
        AdrActCnt: doc.rows[i][2 * j + 1],
        raw,
        smooth: s.ma && ma ? mean(ma) : null,
        display: ma ? mean(ma) : null,
        z,
        flag: z !== null && Math.abs(z) >= 2,
        correlation: corr,
      };
    }),
  );
  const anchor = s.base
    ? idx.findIndex((_, k) => lines.every((l) => l[k].display > 0))
    : -1;
  if (s.base)
    for (const line of lines) {
      const b = line[anchor]?.display;
      line.forEach((r, k) => {
        r.display =
          b && k >= anchor && ok(r.display) ? (100 * r.display) / b : null;
      });
    }
  return {
    anchor: lines[0][anchor]?.date ?? null,
    lines,
    kpis: lines.map((l, i) => summary(ids[i] ? "eth" : "btc", l)),
  };
}
