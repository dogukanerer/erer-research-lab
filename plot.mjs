const f = new Intl.NumberFormat("en-US", {
  notation: "compact",
  maximumFractionDigits: 2,
});
export function draw(box, view, s, number) {
  const w = Math.max(260, box.clientWidth),
    left = 60,
    right = w - 12,
    top = 22,
    bottom = 245,
    H = s.corr ? 405 : 285;
  const n = view.lines[0].length,
    x = (i) => left + (right - left) * (n === 1 ? 0.5 : i / (n - 1));
  const css = getComputedStyle(document.documentElement),
    color = (k) => css.getPropertyValue("--" + k).trim();
  const fg = color("ink"),
    grid = color("line"),
    bg = color("paper");
  const transform = (v) =>
    v === null || (s.log && v <= 0) ? null : s.log ? Math.log10(v) : v;
  const nums = view.lines
    .flatMap((l) => l.map((r) => transform(r.display)))
    .filter(Number.isFinite);
  let lo = Math.min(...nums),
    hi = Math.max(...nums);
  if (!nums.length) {
    lo = 0;
    hi = 1;
  }
  if (lo === hi) {
    lo -= 0.5;
    hi += 0.5;
  }
  const y = (v) => bottom - ((bottom - top) * (v - lo)) / (hi - lo);
  const text = (x, y, str, align = "start") =>
    '<text x="' +
    x +
    '" y="' +
    y +
    '" text-anchor="' +
    align +
    '">' +
    str +
    "</text>";
  const rule = (y) =>
    '<path stroke="' + grid + '" d="M' + left + " " + y + "H" + right + '"/>';
  let svg =
    '<svg xmlns="http://www.w3.org/2000/svg" width="' +
    w +
    '" height="' +
    H +
    '" font-family="system-ui" font-size="12" fill="' +
    fg +
    '" aria-hidden="true"><rect width="100%" height="100%" fill="' +
    bg +
    '"/>';
  for (let j = 0; j <= 4; j++) {
    const v = lo + ((hi - lo) * j) / 4;
    svg +=
      rule(y(v)) +
      text(left - 6, y(v) + 4, f.format(s.log ? 10 ** v : v), "end");
  }
  const axis = Math.min(n, w < 520 ? 2 : w < 850 ? 4 : 6);
  for (let i = 0; i < Math.min(axis, n); i++) {
    const k = axis === 1 ? 0 : Math.round((i * (n - 1)) / (axis - 1));
    svg += text(
      x(k),
      bottom + 22,
      view.lines[0][k].date,
      i === 0 ? "start" : i === axis - 1 ? "end" : "middle",
    );
  }
  function path(line, get, stroke, dashed = false) {
    let d = "",
      move = true,
      dots = "";
    line.forEach((r, i) => {
      const v = get(r);
      if (v === null) {
        move = true;
        return;
      }
      const point = x(i).toFixed(2) + " " + v.toFixed(2);
      d += (move ? "M" : "L") + point;
      move = false;
      if (
        n === 1 ||
        (r.flag && get === level) ||
        ((!i || get(line[i - 1]) === null) &&
          (i === n - 1 || get(line[i + 1]) === null))
      )
        dots +=
          '<circle cx="' +
          x(i) +
          '" cy="' +
          v +
          '" r="3" fill="' +
          stroke +
          '"/>';
    });
    return (
      '<path d="' +
      d +
      '" stroke="' +
      stroke +
      '" stroke-width="2" fill="none" ' +
      (dashed ? 'stroke-dasharray="6 3"' : "") +
      "/>" +
      dots
    );
  }
  function level(r) {
    const v = transform(r.display);
    return v === null ? null : y(v);
  }
  for (const l of view.lines)
    svg += path(
      l,
      level,
      color(l[0].tone || l[0].asset),
      (l[0].tone || l[0].asset) === "eth",
    );
  if (!nums.length)
    svg += text((left + right) / 2, 137, "No plottable values", "middle");
  if (s.corr) {
    svg += text(left, 302, "Pearson r · " + s.corr + " days");
    for (const r of [-1, 0, 1])
      svg += rule(352 - 35 * r) + text(left - 6, 356 - 35 * r, r, "end");
    svg += path(
      view.lines[0],
      (r) => (r.correlation === null ? null : 352 - 35 * r.correlation),
      fg,
    );
  }
  box.innerHTML =
    svg +
    '<path id="cursor" stroke="' +
    fg +
    '" stroke-dasharray="3 3"/></svg>';
  const readout = document.getElementById(s.readout || "readout"),
    cursor = box.querySelector("#cursor");
  if (s.readout) cursor.id = "sCursor";
  let index = n - 1;
  function show(i, active = true) {
    index = Math.max(0, Math.min(n - 1, i));
    const rows = view.lines.map((l) => l[index]),
      r = rows[0];
    const content =
      r.date +
      "   " +
      rows
        .map(
          (a) =>
            a.asset.toUpperCase() +
            " " +
            number(a.display) +
            (s.z ? "  z " + number(a.z) : ""),
        )
        .join("   /   ") +
      (s.corr ? "   r " + number(r.correlation) : "");
    readout.textContent = content;
    box.setAttribute("aria-valuemax", n - 1);
    box.setAttribute("aria-valuenow", index);
    box.setAttribute("aria-valuetext", content);
    cursor.setAttribute(
      "d",
      active ? "M" + x(index) + " " + top + "V" + (s.corr ? 387 : bottom) : "",
    );
  }
  box.onpointermove = box.onpointerdown = (e) =>
    show(
      Math.round(
        ((e.clientX - box.getBoundingClientRect().left - left) /
          (right - left)) *
          (n - 1),
      ),
    );
  box.onpointerleave = (e) => {
    if (e.pointerType === "mouse") show(n - 1, false);
  };
  box.onkeydown = (e) => {
    const keys = {
      ArrowLeft: index - 1,
      ArrowRight: index + 1,
      ArrowUp: index + 1,
      ArrowDown: index - 1,
      Home: 0,
      End: n - 1,
      Escape: n - 1,
    };
    if (Object.hasOwn(keys, e.key)) {
      e.preventDefault();
      show(keys[e.key], e.key !== "Escape");
    }
  };
  show(index, false);
}
export async function png(box, lines) {
  const svg = box.querySelector("svg").cloneNode(true);
  svg.querySelector("#cursor,#sCursor").remove();
  const url = URL.createObjectURL(
    new Blob([new XMLSerializer().serializeToString(svg)], {
      type: "image/svg+xml",
    }),
  );
  try {
    const img = new Image();
    img.src = url;
    await img.decode();
    const c = document.createElement("canvas");
    c.width = Math.max(img.width, 960) * 2;
    c.height = (img.height + 145) * 2;
    const g = c.getContext("2d"),
      style = getComputedStyle(document.documentElement);
    g.scale(2, 2);
    g.fillStyle = style.getPropertyValue("--paper");
    g.fillRect(0, 0, c.width, c.height);
    g.drawImage(img, (c.width / 2 - img.width) / 2, 42);
    g.fillStyle = style.getPropertyValue("--ink");
    g.font = "16px sans-serif";
    lines.forEach((t, i) =>
      g.fillText(t, 16, i ? img.height + 44 + i * 21 : 26, c.width / 2 - 32),
    );
    return await new Promise((resolve, reject) =>
      c.toBlob((b) => (b ? resolve(b) : reject(Error()))),
    );
  } finally {
    URL.revokeObjectURL(url);
  }
}
