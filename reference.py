"""Independent reference for calendar arrays, using the Python standard library.

Code license: MIT License (Erer Research Lab).
Data license: Coin Metrics, Inc. Community Data under CC BY-NC 4.0 (NonCommercial)
https://creativecommons.org/licenses/by-nc/4.0/
"""

import itertools
import statistics as st
from datetime import date, timedelta


def derive(d, s):
    days = [
        (date.fromisoformat(d["start"]) + timedelta(days=i)).isoformat()
        for i in range(len(d["rows"]))
    ]

    def value(t, a):
        if s["metric"] == "ratio":
            return t / a if a and t is not None else None
        return t if s["metric"] == "TxCnt" else a

    xs = [[value(*r[j : j + 2]) for r in d["rows"]] for j in [0, 2]]
    lines = []
    kpis = []
    for j, asset in enumerate(["btc", "eth"]):
        if s["asset"] not in ("both", asset):
            continue
        l = []
        for i, day in enumerate(days):
            if not s["from"] <= day <= s["to"]:
                continue
            raw = xs[j][i]
            n = s["ma"] or 1
            w = xs[j][max(0, i + 1 - n) : i + 1]
            m = st.fmean(w) if len(w) == n and None not in w else None
            p = xs[j][max(0, i - 30) : i]
            z = None
            if (
                s["z"]
                and i >= 30
                and raw is not None
                and None not in p
                and st.pstdev(p)
            ):
                z = (raw - st.fmean(p)) / st.pstdev(p)
            c = s["corr"]
            corr = None
            if c and i + 1 >= c:
                pair = [x[i + 1 - c : i + 1] for x in xs]
                if all(None not in a and len(set(a)) > 1 for a in pair):
                    corr = st.correlation(*pair)
            l.append(
                {
                    "date": day,
                    "asset": asset,
                    "TxCnt": d["rows"][i][j * 2],
                    "AdrActCnt": d["rows"][i][j * 2 + 1],
                    "raw": raw,
                    "smooth": m if s["ma"] else None,
                    "display": m,
                    "z": z,
                    "flag": z is not None and abs(z) >= 2,
                    "correlation": corr,
                }
            )
        lines.append(l)
        v = [r["raw"] for r in l if r["raw"] is not None]
        changes = [
            b["raw"] / a["raw"] - 1
            for a, b in itertools.pairwise(l)
            if a["raw"] and b["raw"] is not None
        ]
        kpis.append(
            {
                "asset": asset,
                "n": len(v),
                "days": len(l),
                "latest": v[-1] if v else None,
                "date": next(
                    (r["date"] for r in reversed(l) if r["raw"] is not None), None
                ),
                "mean": st.fmean(v) if v else None,
                "median": st.median(v) if v else None,
                "min": min(v, default=None),
                "max": max(v, default=None),
                "change": v[-1] / v[0] - 1 if len(v) > 1 and v[0] else None,
                "variability": st.stdev(changes) if len(changes) >= 2 else None,
            }
        )
    anchor = None
    if s["base"]:
        for group in zip(*lines):
            if all((r["display"] or 0) > 0 for r in group):
                anchor = group[0]["date"]
                break
        for l in lines:
            b = next((r["display"] for r in l if r["date"] == anchor), None)
            for r in l:
                r["display"] = (
                    100 * r["display"] / b
                    if anchor and r["date"] >= anchor and r["display"] is not None
                    else None
                )
    return {"anchor": anchor, "lines": lines, "kpis": kpis}
