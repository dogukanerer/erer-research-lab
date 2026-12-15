"""Offline Evidence Desk reference, appended to reference.py during release."""

import hashlib
import json
import math
from datetime import date, timedelta
from decimal import Decimal, localcontext
from pathlib import Path

from reference import derive


def shift(day, n):
    return (date.fromisoformat(day) + timedelta(days=n)).isoformat()


def stock(inputs, s, period=False):
    d = inputs["supply"]
    a = inputs.get("activity")
    mode = s["pair"]
    cross = mode == "cross"
    indexed = cross or mode == "pair"
    points = []
    for i, (x, y) in enumerate(d["rows"]):
        day = shift(d["start"], i)
        if cross:
            if not a["start"] <= day <= a["end"]:
                if not period:
                    continue
                y = None
            else:
                y = a["rows"][
                    (date.fromisoformat(day) - date.fromisoformat(a["start"])).days
                ][2]
        points.append((day, x, y))
    if not period:
        r = s["srange"]
        if r == "fixed":
            points = [p for p in points if s["from"] <= p[0] <= s["to"]]
        elif r != "all":
            points = points[-int(r) :]
    anchor = next(
        (p for p in points if indexed and all(float(v or 0) > 0 for v in p[1:])), None
    )
    lines = []
    for j in [1, 2] if indexed else [2 if mode == "usdt" else 1]:
        line = []
        for p in points:
            tx = cross and j == 2
            row = {
                "date": p[0],
                "asset": "USDC" if j == 1 else "ETH tx" if tx else "USDT",
                "unit": "transactions" if tx else "tokens",
                "raw": p[j],
            }
            if not period:
                value = None if p[j] is None else float(p[j])
                row.update(
                    tone="btc" if j == 1 else "eth",
                    display=value
                    if not indexed
                    else 100 * value / float(anchor[j])
                    if anchor and p[0] >= anchor[0] and value is not None
                    else None,
                )
            line.append(row)
        lines.append(line)
    return {"lines": lines, "anchor": anchor[0] if anchor else None, "indexed": indexed}


def subtract(b, a):
    with localcontext() as ctx:
        ctx.prec = 50
        return format((Decimal(b) - Decimal(a)).normalize(), "f")


def periods(inputs, s):
    end = min(d["end"] for d in inputs.values())
    if s["compare"] == "custom":
        days = [s[k] for k in ("a0", "a1", "b0", "b1")]
    else:
        n = int(s["compare"])
        days = [shift(end, i) for i in (1 - 2 * n, -n, 1 - n, 0)]
    if "supply" in inputs:
        lines = stock(inputs, s, True)["lines"]
        names = [line[0]["asset"] for line in lines]
    else:
        opts = dict(s, ma=0, corr=0, z=False, base=False, to=days[3])
        opts["from"] = days[0]
        source = derive(inputs["activity"], opts)
        lines = source["lines"]
        names = [x["asset"] for x in source["kpis"]]
    windows = []
    for lo, hi in [days[:2], days[2:]]:
        selected = [[r for r in line if lo <= r["date"] <= hi] for line in lines]
        dates = [
            rs[0]["date"]
            for rs in zip(*selected)
            if all(r["raw"] is not None for r in rs)
        ]
        expected = (date.fromisoformat(hi) - date.fromisoformat(lo)).days + 1
        stats = []
        for name, line in zip(names, selected):
            token = name in ("USDC", "USDT")
            unit = (
                "tokens"
                if token
                else {"AdrActCnt": "addresses/day", "ratio": "tx/address"}.get(
                    s.get("metric"), "transactions/day"
                )
            )
            row = {"asset": name, "unit": unit, "value": None}
            if expected == len(dates):
                values = [r["raw"] for r in line]
                if token:
                    a, b = values[0], values[-1]
                    net = subtract(b, a)
                    row.update(
                        start=a,
                        value=b,
                        net=net,
                        percent=100 * float(net) / float(a) if float(a) > 0 else None,
                    )
                else:
                    row["value"] = sum(values) / expected
                    if unit == "transactions/day":
                        row["total"] = sum(values)
            stats.append(row)
        windows.append(
            {
                "from": lo,
                "to": hi,
                "count": len(dates),
                "expected": expected,
                "selected": selected,
                "stats": stats,
                "first": dates[0] if dates else None,
                "last": dates[-1] if dates else None,
            }
        )
    changes = []
    for x, y in zip(*(w["stats"] for w in windows)):
        a, b = x["value"], y["value"]
        delta = (
            None
            if None in (a, b)
            else subtract(b, a)
            if x["unit"] == "tokens"
            else b - a
        )
        changes.append(
            {
                "asset": x["asset"],
                "unit": x["unit"],
                "delta": delta,
                "percent": 100 * float(delta) / float(a)
                if delta is not None and float(a) > 0
                else None,
            }
        )
    return {
        "dates": dict(zip(("a0", "a1", "b0", "b1"), days)),
        "windows": windows,
        "changes": changes,
    }


def calculate(inputs, s):
    if s.get("compare"):
        return periods(inputs, s)
    if "supply" in inputs:
        return stock(inputs, s)
    return derive(inputs["activity"], s)


def equal(a, b):
    if isinstance(a, dict):
        return (
            isinstance(b, dict)
            and a.keys() == b.keys()
            and all(equal(v, b[k]) for k, v in a.items())
        )
    if isinstance(a, list):
        return (
            isinstance(b, list)
            and len(a) == len(b)
            and all(equal(x, y) for x, y in zip(a, b))
        )
    if isinstance(a, float):
        return type(b) in (float, int) and math.isclose(
            a, b, rel_tol=1e-10, abs_tol=1e-9
        )
    return type(a) is type(b) and a == b


def main():
    names = {
        "observations.csv",
        "analysis.json",
        "inputs.json",
        "figure.svg",
        "methodology.md",
        "README.md",
        "reproduce.py",
    }
    manifest = json.loads(Path("manifest.json").read_bytes())
    if set(manifest) != names:
        raise SystemExit("Unexpected member list")
    for name in names:
        if hashlib.sha256(Path(name).read_bytes()).hexdigest() != manifest[name]:
            raise SystemExit("Integrity failure: " + name)
    spec = json.loads(Path("analysis.json").read_bytes())
    result = calculate(json.loads(Path("inputs.json").read_bytes()), spec["settings"])
    if not equal(result, spec["expected"]):
        raise SystemExit("Result mismatch")
    Path("results.json").write_text(
        json.dumps(result, ensure_ascii=False, allow_nan=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print("Verified all members and reproduced results.json")


if __name__ == "__main__":
    main()
