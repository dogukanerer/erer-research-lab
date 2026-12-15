export const version = 1;
export const metrics = {
  TxCnt: [
    "Transactions",
    "Flow · transactions/day",
    "Confirmed network transactions. Sum over complete days. Batching and contract calls limit comparisons.",
  ],
  AdrActCnt: [
    "Active addresses",
    "Daily count · addresses/day",
    "Addresses participating that day. Summing yields address-days. One address can recur or represent many people.",
  ],
  ratio: [
    "Transactions per active address",
    "Ratio · transactions/address",
    "Daily TxCnt divided by AdrActCnt. Zero denominator gives a gap. Average daily ratios, never divide period totals.",
  ],
  SplyCur: [
    "USDC and USDT on Ethereum",
    "Stock · native tokens",
    "End-of-day SplyCur for usdc_eth and usdt_eth. Never sum across days. Excludes other chains and measures neither USD nor capital flows.",
  ],
  ma: [
    "Moving average",
    "Statistic · input units",
    "Mean of 7, 30 or 90 complete consecutive days including today.",
  ],
  base: [
    "Base 100",
    "Index · points",
    "100 × value / first shared positive value after smoothing. Earlier dates remain blank.",
  ],
  corr: [
    "Pearson correlation",
    "Statistic · coefficient",
    "30 or 90 paired raw BTC and ETH levels through today. Constant series are undefined. Trends may inflate correlation and cannot establish cause.",
  ],
  z: [
    "Unusual activity",
    "Statistic · standard deviations",
    "Subtract the previous 30-day mean and divide by their population standard deviation. Zero spread gives a gap. Flag absolute scores of at least two.",
  ],
  variability: [
    "Daily variability",
    "Statistic · percent",
    "Sample standard deviation of adjacent daily fractional changes with positive prior values. Requires two changes. This is network activity, not investment returns.",
  ],
  delta: [
    "Period change",
    "Difference · input units and percent",
    "B minus A for daily means or closing stocks. Relative change is 100 × (B/A − 1) for positive A. Within-period stock change uses closing minus opening observations. Incomplete windows have no headline.",
  ],
};
export const presets = [
  [
    "growth",
    "Indexed transactions",
    "Which network grew faster?",
    "BTC + ETH · TxCnt · Base 100 · 90D",
    "base=1",
  ],
  [
    "tokens",
    "Ethereum token supply",
    "How has stablecoin supply changed?",
    "USDC + USDT · Ethereum only · Base 100 · 1Y",
    "dataset=supply&srange=365",
  ],
  [
    "period",
    "Period comparison",
    "How do the last two 30-day periods compare?",
    "Transactions/day · latest vs previous",
    "compare=30",
  ],
  [
    "addresses",
    "Active addresses",
    "How many addresses were active each day?",
    "BTC + ETH · addresses/day · 1Y · may repeat",
    "metric=AdrActCnt&range=1Y",
  ],
  [
    "outliers",
    "Transaction anomalies",
    "Which days stand out?",
    "TxCnt · prior 30-day z score · 90D",
    "z=1",
  ],
  [
    "paired",
    "Rolling correlation",
    "Do the networks move together?",
    "Raw TxCnt · 90-day Pearson · trends can mislead",
    "corr=90&range=1Y",
  ],
  [
    "intensity",
    "Transactions per address",
    "",
    "Daily ratio · BTC + ETH · 90D",
    "metric=ratio",
  ],
  [
    "trend",
    "Smoothed activity",
    "",
    "Transactions/day · MA30 · 1Y",
    "range=1Y&ma=30",
  ],
].map(([id, title, question, scope, query]) => ({
  id,
  title,
  question,
  scope,
  href: "index.html?" + query + "#explorer",
}));
if (new Set(presets.map((p) => p.id)).size !== presets.length)
  throw Error("Duplicate figure");
export const commands = [
  ...presets.map((p) => [p.title + " · " + p.question, p.href]),
  ...Object.entries(metrics).map(([k, v]) => [
    "Method · " + k + " · " + v[0],
    "notes.html#method-" + k,
  ]),
];
if (typeof document !== "undefined") {
  const el = (id) => document.getElementById(id);
  for (const id of ["questions", "library"]) {
    const box = el(id);
    if (!box) continue;
    for (const p of presets.filter((p) => id === "library" || p.question)) {
      const a = document.createElement("a");
      a.href = p.href;
      a.id = id + "-" + p.id;
      for (const text of [id === "questions" ? p.question : p.title, p.scope]) {
        const span = document.createElement("span");
        span.textContent = text;
        a.append(span);
      }
      box.append(a);
    }
  }
  if (el("dictionary"))
    for (const [key, [name, kind, body]] of Object.entries(metrics)) {
      const h = document.createElement("h3"),
        p = document.createElement("p");
      h.id = "method-" + key;
      h.textContent = name + " · " + key;
      p.textContent = kind + ". " + body;
      el("dictionary").append(h, p);
    }
}
