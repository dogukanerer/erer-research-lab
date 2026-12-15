"""Bounded Community API access and versioned explorer snapshots."""

import hashlib
import json
import re
import time
import urllib.error
import urllib.request
from datetime import UTC, date, datetime, timedelta
from email.utils import parsedate_to_datetime
from tempfile import NamedTemporaryFile
from urllib.parse import urlencode, urlsplit

from history import COLUMNS, encode
from lab import ASSETS, FIELDS, LICENSE, ROOT, SITE, validate

API = "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics"
META = {
    "schema": 5,
    "source": API,
    "creator": "Coin Metrics, Inc",
    "license": LICENSE,
    "columns": COLUMNS,
    "changes": "Paired daily BTC and ETH counts by UTC date, converted strings to integers and retained calendar gaps as nulls.",
}
DAYS = 1095
MAX_BYTES = 90000
FILE = ROOT / "latest.json"
ERRORS = (
    ValueError,
    TypeError,
    KeyError,
    OSError,
    IndexError,
    AttributeError,
    OverflowError,
)


class ColdStart(Exception):
    """Raised only when release.json returns HTTP 404 on initial deployment."""


class Strict(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("Redirect refused")


def yesterday_utc():
    return datetime.now(UTC).date() - timedelta(days=1)


def get(url, limit):
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.netloc not in (
        "community-api.coinmetrics.io",
        "dogukanerer.github.io",
    ):
        raise ValueError("Untrusted origin")
    for i in range(3):
        wait = 2**i
        try:
            with urllib.request.build_opener(Strict).open(url, timeout=14) as r:
                if r.status != 200 or r.url != url:
                    raise ValueError("Bad response")
                raw = r.read(limit + 1)
                if not raw or len(raw) > limit:
                    raise ValueError("Response size")
                return raw
        except urllib.error.HTTPError as e:
            if e.code != 429 and e.code < 500 or i == 2:
                raise
            delay = e.headers.get("Retry-After")
            if delay:
                wait = max(
                    wait,
                    int(delay)
                    if delay.isdecimal()
                    else (
                        parsedate_to_datetime(delay) - datetime.now(UTC)
                    ).total_seconds(),
                )
                if wait > 60:
                    raise
        except OSError:
            if i == 2:
                raise
        time.sleep(wait)


def now():
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def stamp(s):
    t = datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
    if t.strftime("%Y-%m-%dT%H:%M:%SZ") != s or t > datetime.now(UTC):
        raise ValueError("Invalid time")
    return t


def check(d):
    if set(d) != {
        *META,
        "start",
        "end",
        "collected",
        "checked",
        "outcome",
        "digest",
        "rows",
        "requestedEnd",
    } or any(d[k] != v for k, v in META.items()):
        raise ValueError("Invalid schema")
    a, b, c = [date.fromisoformat(d[k]) for k in ("start", "end", "requestedEnd")]
    if (
        [a.isoformat(), b.isoformat(), c.isoformat()]
        != [d[k] for k in ("start", "end", "requestedEnd")]
        or not a <= b <= c < stamp(d["collected"]).date()
        or stamp(d["checked"]) < stamp(d["collected"])
    ):
        raise ValueError("Invalid UTC coverage")
    if (
        (c - a).days != DAYS - 1
        or not re.fullmatch("[0-9a-f]{64}", d["digest"])
        or d["outcome"] not in ("UPDATED", "SAME_SOURCE_NO_NEW_DATA", "REFRESH_FAILED")
    ):
        raise ValueError("Provenance")
    rows = d["rows"]
    if not isinstance(rows, list) or len(rows) != (b - a).days + 1 or len(rows) < 455:
        raise ValueError("Coverage")
    for row in rows:
        if (
            not isinstance(row, list)
            or len(row) != 4
            or any(
                n is not None and (type(n) != int or not 0 <= n <= 9007199254740991)
                for n in row
            )
        ):
            raise ValueError("Bad counts")
    if (
        None in rows[-1]
        or sum(None not in row for row in rows) < max(455, len(rows) * 0.99)
        or len(encode(d)) > MAX_BYTES
    ):
        raise ValueError("Coverage loss")
    return d


def collect(fetch=get):
    end = datetime.now(UTC).date() - timedelta(days=1)
    start = end - timedelta(days=DAYS - 1)
    query = {
        "assets": "btc,eth",
        "metrics": "TxCnt,AdrActCnt",
        "frequency": "1d",
        "start_time": start.isoformat(),
        "end_time": end.isoformat(),
        "page_size": 1000,
    }
    seen = set()
    matrix = [[None] * 4 for _ in range(DAYS)]
    keys = set()
    digest = hashlib.sha256()
    for page in range(5):
        if page:
            time.sleep(0.7)
        raw = fetch(API + "?" + urlencode(query), 350000)
        digest.update(raw)
        part = json.loads(raw)
        if not isinstance(part["data"], list) or not 1 <= len(part["data"]) <= 1000:
            raise ValueError("Invalid page")
        for r in part["data"]:
            a = ASSETS.index(r["asset"])
            if not re.fullmatch(r"\d{4}-\d\d-\d\dT00:00:00(?:\.0{1,9})?Z", r["time"]):
                raise ValueError("Bad time")
            i = (date.fromisoformat(r["time"][:10]) - start).days
            if not 0 <= i < DAYS or (a, i) in keys:
                raise ValueError("Unexpected or duplicate day")
            keys.add((a, i))
            for j, k in enumerate(FIELDS):
                v = r[k]
                if v is not None:
                    if not isinstance(v, str) or not re.fullmatch("[0-9]{1,16}", v):
                        raise ValueError("Bad metric")
                    matrix[i][2 * a + j] = int(v)
        token = part.get("next_page_token")
        if token is None:
            if part.get("next_page_url"):
                raise ValueError("Missing cursor")
            break
        if not isinstance(token, str) or not 1 <= len(token) <= 2048 or token in seen:
            raise ValueError("Invalid cursor")
        seen.add(token)
        query["next_page_token"] = token
    else:
        raise ValueError("Page budget")
    while matrix and None in matrix[-1]:
        matrix.pop()
    t = now()
    return check(
        dict(
            **META,
            start=start.isoformat(),
            end=(start + timedelta(days=len(matrix) - 1)).isoformat(),
            requestedEnd=end.isoformat(),
            digest=digest.hexdigest(),
            collected=t,
            checked=t,
            rows=matrix,
            outcome="UPDATED",
        )
    )


def incumbent(raw):
    if len(raw) > MAX_BYTES:
        raise ValueError("Oversize snapshot")
    d = json.loads(raw)
    if "schema" in d:
        if not re.fullmatch("[0-9a-f]{40}", d.pop("release", "")):
            raise ValueError("Missing release")
        return check(d)
    if type(d.pop("failed", False)) != bool:
        raise ValueError("Legacy flag")
    return validate(d)


def recover(fetch=get):
    for i in range(3):
        try:
            manifest = fetch(SITE + "release.json", 64000)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise ColdStart("Initial deployment") from e
            raise
        m = json.loads(manifest)
        if not re.fullmatch("[a-f0-9]{40}", m["commit"]) or any(
            not re.fullmatch(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*", p)
            or ".." in p.split("/")
            or not re.fullmatch("[a-f0-9]{64}", h)
            for p, h in m["files"].items()
        ):
            raise ValueError("Unsafe manifest")
        data = fetch(SITE + "data/latest.json", MAX_BYTES)
        if (
            manifest == fetch(SITE + "release.json", 64000)
            and hashlib.sha256(data).hexdigest() == m["files"]["data/latest.json"]
        ):
            doc = incumbent(data)
            if "schema" in doc and json.loads(data)["release"] != m["commit"]:
                raise ValueError("Wrong generation")
            return doc
        time.sleep(i + 1)
    raise ValueError("Inconsistent generation")


def advance(old, loader=collect, force=False):
    if not force and old["end"] == yesterday_utc().isoformat():
        return check(dict(old, checked=now(), outcome="SAME_SOURCE_NO_NEW_DATA"))
    try:
        new = check(loader())
        if new["end"] < old["end"] or new["collected"] < old["collected"]:
            raise ValueError("Older observation")
        shift = (
            date.fromisoformat(new["start"]) - date.fromisoformat(old["start"])
        ).days
        if shift < 0:
            raise ValueError("Reversed calendar")
        for before, after in zip(old["rows"][shift:], new["rows"]):
            if any(x is not None and y is None for x, y in zip(before, after)):
                raise ValueError("Lost observations")
        if new["end"] == old["end"] and old["rows"][shift:] == new["rows"]:
            return check(dict(old, checked=now(), outcome="SAME_SOURCE_NO_NEW_DATA"))
        return new
    except ERRORS as e:
        print("::warning::REFRESH_FAILED", type(e).__name__)
        return check(dict(old, checked=now(), outcome="REFRESH_FAILED"))


def save(doc, path=FILE):
    body = encode(check(doc))
    with NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(body)
    fpath = path.parent / f.name
    fpath.replace(path)


def production(force=False):
    try:
        old = recover()
    except ColdStart:
        print("::notice::COLD_START_BOOTSTRAP_ACTIVITY")
        old = check(json.loads(FILE.read_bytes()))
    if "schema" not in old:
        seed = check(json.loads(FILE.read_bytes()))
        if seed["end"] < old["rows"][0]["day"]:
            raise ValueError("Older migration")
        old = seed
    result = advance(old, force=force)
    save(result)
    print(result["outcome"], result["checked"], result["end"])


if __name__ == "__main__":
    production()
