const fusaka =
  "https://blog.ethereum.org/2025/11/06/fusaka-mainnet-announcement";
export const events = [
  {
    id: "spot-btc",
    date: "2024-01-10",
    category: "Regulation",
    assets: ["btc"],
    title: "Spot bitcoin ETP approval",
    summary:
      "The US SEC approved exchange listings for a group of spot bitcoin products.",
    source_url:
      "https://www.sec.gov/newsroom/speeches-statements/gensler-statement-spot-bitcoin-011023",
  },
  {
    id: "dencun",
    date: "2024-03-13",
    category: "Protocol",
    assets: ["eth"],
    title: "Dencun",
    summary:
      "Ethereum introduced blobs, a separate way for rollups to publish data.",
    source_url:
      "https://blog.ethereum.org/2024/02/27/dencun-mainnet-announcement",
  },
  {
    id: "pectra",
    date: "2025-05-07",
    category: "Protocol",
    assets: ["eth"],
    title: "Pectra",
    summary:
      "The upgrade expanded account functionality and raised the effective balance limit for validators.",
    source_url: "https://blog.ethereum.org/2025/04/23/pectra-mainnet",
  },
  {
    id: "fusaka",
    date: "2025-12-03",
    category: "Protocol",
    assets: ["eth"],
    title: "Fusaka",
    summary:
      "PeerDAS introduced sampling of blob data so nodes can verify availability without downloading every blob.",
    source_url: fusaka,
  },
  {
    id: "bpo1",
    date: "2025-12-09",
    category: "Parameters",
    assets: ["eth"],
    title: "First blob parameter fork",
    summary:
      "Ethereum scheduled a separate increase in blob capacity following Fusaka.",
    source_url: fusaka,
  },
];
export function groups(items, first, last, asset, width) {
  const result = [];
  const start = Date.parse(first),
    duration = Date.parse(last) - start;
  for (const event of items
    .filter(
      (e) =>
        e.date >= first &&
        e.date <= last &&
        (asset === "both" || e.assets.includes(asset)),
    )
    .sort((a, b) => a.date.localeCompare(b.date))) {
    const x =
      60 +
      (width - 72) *
        (duration ? (Date.parse(event.date) - start) / duration : 0.5);
    const group = result.at(-1);
    if (group && x - group.x < 38) group.events.push(event);
    else result.push({ x, events: [event] });
  }
  return result;
}
export function annotate(line, options) {
  const rail = document.getElementById("markers"),
    note = document.getElementById("eventnote");
  rail.replaceChildren();
  note.replaceChildren();
  rail.hidden = note.hidden = !options.events || !line.length;
  if (rail.hidden) return;
  const items = groups(
    events,
    line[0].date,
    line.at(-1).date,
    options.asset,
    rail.clientWidth,
  );
  if (!items.length) {
    rail.hidden = true;
    note.append("No matching events in this window. ");
    const all = document.createElement("button");
    all.textContent = "View all dates";
    all.onclick = () =>
      document.querySelector("#ranges button:nth-child(4)").click();
    note.append(all);
    return;
  }
  note.textContent =
    "Select a marker for context. Timing alone cannot establish cause.";
  items.forEach((g, i) => {
    const b = document.createElement("button");
    b.style.left = g.x + "px";
    b.textContent = g.events.length > 1 ? g.events.length + "×" : String(i + 1);
    b.setAttribute(
      "aria-label",
      g.events.map((e) => e.date + " " + e.title).join(", "),
    );
    b.setAttribute("aria-controls", "eventnote");
    b.onclick = () => {
      note.replaceChildren();
      for (const e of g.events) {
        const p = document.createElement("p"),
          a = document.createElement("a");
        a.href = e.source_url;
        a.textContent = e.title;
        p.append(e.date + " UTC · " + e.category + " · ", a, " — " + e.summary);
        note.append(p);
      }
      note.append("These dates do not establish causation.");
    };
    rail.append(b);
  });
}
