"""Optional Ethereum-native supply series. No cross-chain totals."""

import hashlib
import json
import re
import time
import urllib.error
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlencode

from feed import (
    API,
    DAYS,
    ERRORS,
    LICENSE,
    ROOT,
    SITE,
    ColdStart,
    encode,
    get,
    now,
    stamp,
    yesterday_utc,
)

ENABLED = True
FILE = ROOT / "supply.json"
ASSETS = ("usdc_eth", "usdt_eth")
META = {
    "schema": "supply-1",
    "creator": "Coin Metrics, Inc",
    "source": API,
    "license": LICENSE,
    "columns": list(ASSETS),
    "metric": "SplyCur",
    "unit": "native tokens",
    "network": "Ethereum",
    "changes": "Selected Ethereum tokens. Aligned daily end-of-interval decimal strings in UTC. Missing entries remain null.",
}
LIMIT = 120000


def validate(d):
    if set(d) != {
        *META,
        "start",
        "end",
        "checked",
        "collected",
        "digest",
        "rows",
        "outcome",
    } or any(d[k] != v for k, v in META.items()):
        raise ValueError("Supply provenance")
    a, b = (date.fromisoformat(d[k]) for k in ("start", "end"))
    if (
        a.isoformat() != d["start"]
        or b.isoformat() != d["end"]
        or not a <= b < stamp(d["collected"]).date()
        or stamp(d["checked"]) < stamp(d["collected"])
    ):
        raise ValueError("Supply dates")
    if not re.fullmatch("[0-9a-f]{64}", d["digest"]) or d["outcome"] not in (
        "REFRESH_FAILED",
        "SAME_SOURCE_NO_NEW_DATA",
        "UPDATED",
    ):
        raise ValueError("Invalid supply status")
    rows = d["rows"]
    if not isinstance(rows, list) or not 455 <= len(rows) == (b - a).days + 1 <= DAYS:
        raise ValueError("Supply span")
    for row in rows:
        if (
            not isinstance(row, list)
            or len(row) != 2
            or any(
                v is not None
                and (
                    not isinstance(v, str)
                    or not re.fullmatch(r"[0-9]{1,15}(?:\.[0-9]{1,24})?", v)
                )
                for v in row
            )
        ):
            raise ValueError("Supply precision")
    if (
        None in rows[-1]
        or sum(None not in r for r in rows) < 0.99 * len(rows)
        or len(encode(d)) > LIMIT
    ):
        raise ValueError("Supply coverage")
    return d


def collect(fetch=get):
    end = datetime.now(UTC).date() - timedelta(days=1)
    start = end - timedelta(days=DAYS - 1)
    query = {
        "assets": ",".join(ASSETS),
        "metrics": "SplyCur",
        "frequency": "1d",
        "start_time": start.isoformat(),
        "end_time": end.isoformat(),
        "page_size": 1000,
    }
    matrix = [[None, None] for _ in range(DAYS)]
    keys = set()
    tokens = set()
    digest = hashlib.sha256()
    for page in range(5):
        if page:
            time.sleep(0.8)
        raw = fetch(API + "?" + urlencode(query), 250000)
        digest.update(raw)
        doc = json.loads(raw)
        if not isinstance(doc["data"], list) or not 1 <= len(doc["data"]) <= 1000:
            raise ValueError("Page")
        for r in doc["data"]:
            j = ASSETS.index(r["asset"])
            if not re.fullmatch(r"\d{4}-\d\d-\d\dT00:00:00(?:\.0{1,9})?Z", r["time"]):
                raise ValueError("UTC")
            i = (date.fromisoformat(r["time"][:10]) - start).days
            if not 0 <= i < DAYS or (i, j) in keys:
                raise ValueError("Supply identity")
            keys.add((i, j))
            matrix[i][j] = r["SplyCur"]
        token = doc.get("next_page_token")
        if token is None and not doc.get("next_page_url"):
            break
        if not isinstance(token, str) or not 1 <= len(token) <= 2048 or token in tokens:
            raise ValueError("Cursor")
        tokens.add(token)
        query["next_page_token"] = token
    else:
        raise ValueError("Pagination")
    while matrix and None in matrix[-1]:
        matrix.pop()
    t = now()
    return validate(
        dict(
            **META,
            start=start.isoformat(),
            end=(start + timedelta(days=len(matrix) - 1)).isoformat(),
            collected=t,
            checked=t,
            outcome="UPDATED",
            digest=digest.hexdigest(),
            rows=matrix,
        )
    )


def save(doc, path=FILE):
    with NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(encode(validate(doc)))
    Path(f.name).replace(path)


def recover(fetch=get):
    for i in range(3):
        try:
            raw = fetch(SITE + "release.json", 64000)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise ColdStart("Initial deployment") from e
            raise
        m = json.loads(raw)
        if not re.fullmatch("[a-f0-9]{40}", m["commit"]):
            raise ValueError("Release")
        if "data/supply.json" not in m["files"]:
            raise ValueError("Missing supply in manifest")
        body = fetch(SITE + "data/supply.json", LIMIT)
        if (
            raw == fetch(SITE + "release.json", 64000)
            and hashlib.sha256(body).hexdigest() == m["files"]["data/supply.json"]
        ):
            d = json.loads(body)
            if d.pop("release") != m["commit"]:
                raise ValueError("Generation")
            return validate(d)
        time.sleep(i + 1)
    raise ValueError("Supply integrity")


def snapshot(refresh=False, path=FILE, loader=collect, previous=recover, force=False):
    if not ENABLED:
        print("SUPPLY_DISABLED_LICENSE")
        return None
    if not refresh:
        return validate(json.loads(path.read_bytes())) if path.exists() else None
    try:
        old = previous()
    except ColdStart:
        print("::notice::COLD_START_BOOTSTRAP_SUPPLY")
        if not path.exists():
            raise
        old = validate(json.loads(path.read_bytes()))
    if old is None:
        raise ValueError("Missing incumbent supply")
    if not force and old["end"] == yesterday_utc().isoformat():
        result = validate(dict(old, checked=now(), outcome="SAME_SOURCE_NO_NEW_DATA"))
        save(result, path)
        return result
    try:
        new = validate(loader())
        shift = (
            date.fromisoformat(new["start"]) - date.fromisoformat(old["start"])
        ).days
        if (
            shift < 0
            or new["end"] < old["end"]
            or new["collected"] < old["collected"]
            or any(
                x is not None and y is None
                for a, b in zip(old["rows"][shift:], new["rows"])
                for x, y in zip(a, b)
            )
        ):
            raise ValueError("Supply regression")
        if old["rows"][shift:] == new["rows"]:
            new = dict(old, checked=now(), outcome="SAME_SOURCE_NO_NEW_DATA")
        save(new, path)
        return new
    except ERRORS as exc:
        print("SUPPLY_REFRESH_FAILED", type(exc).__name__)
        return validate(dict(old, checked=now(), outcome="REFRESH_FAILED"))
