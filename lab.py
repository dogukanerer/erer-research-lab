"""Offline analysis and bounded Coin Metrics archive collector."""

import csv
import hashlib
import io
import json
import re
import sys
import time
import urllib.request
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from tempfile import NamedTemporaryFile

ROOT = Path("data")
ASSETS = ("btc", "eth")
FIELDS = ("TxCnt", "AdrActCnt")
SOURCE = "https://github.com/coinmetrics/data"
LICENSE = "https://creativecommons.org/licenses/by-nc/4.0/"
SITE = "https://dogukanerer.github.io/erer-research-lab/"
NOTICE = {
    "creator": "Coin Metrics, Inc",
    "license": LICENSE,
    "source": SOURCE,
    "changes": "Selected seven complete UTC dates for BTC and ETH, retained TxCnt and AdrActCnt as integers and reshaped CSV to JSON.",
}
LIMIT = 8_000_000


def read(url, limit=LIMIT):
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=12) as r:
                if r.status != 200 or r.url != url:
                    raise ValueError("Unexpected response")
                raw = r.read(limit + 1)
                if not raw or len(raw) > limit:
                    raise ValueError("Invalid size")
                return raw
        except urllib.error.HTTPError as e:
            if e.code < 500 or attempt == 2:
                raise
        except OSError:
            if attempt == 2:
                raise
        time.sleep(2**attempt)


def revision(sha):
    if not re.fullmatch("[a-f0-9]{40}", sha):
        raise ValueError("Bad revision")
    return sha


def series(raw):
    reader = csv.DictReader(io.StringIO(raw.decode("utf8"), newline=""), strict=True)
    keys = reader.fieldnames or []
    if len(set(keys)) != len(keys) or not {"time", *FIELDS} <= set(keys):
        raise ValueError("Bad header")
    result = {}
    for r in reader:
        day = date.fromisoformat(r["time"])
        if day in result or None in r or None in r.values() or len(result) >= 20000:
            raise ValueError("Malformed date or row")
        result[day] = [r[k] for k in FIELDS]
    if not result:
        raise ValueError("Empty CSV")
    return result


def validate(doc):
    if set(doc) != {*NOTICE, "revision", "collected", "rows"} or any(
        doc[k] != v for k, v in NOTICE.items()
    ):
        raise ValueError("Missing provenance")
    revision(doc["revision"])
    stamp = datetime.strptime(doc["collected"], "%Y-%m-%dT%H:%M:%SZ").replace(
        tzinfo=UTC
    )
    if (
        stamp > datetime.now(UTC)
        or stamp.strftime("%Y-%m-%dT%H:%M:%SZ") != doc["collected"]
    ):
        raise ValueError("Invalid clock")
    rows = doc["rows"]
    if len(rows) != 14:
        raise ValueError("Coverage loss")
    end = date.fromisoformat(rows[0]["day"])
    if end >= stamp.date():
        raise ValueError("Incomplete day")
    for i, r in enumerate(rows):
        if (
            set(r) != {"asset", "day", *FIELDS}
            or r["asset"] != ASSETS[i % 2]
            or r["day"] != (end - timedelta(days=i // 2)).isoformat()
        ):
            raise ValueError("Unexpected identity")
        if any(type(r[k]) is not int or not 0 <= r[k] < 10**14 for k in FIELDS):
            raise ValueError("Invalid count")
    return doc


def build(sha, files, collected):
    tables = {a: series(files[a]) for a in ASSETS}
    ends = {max(t) for t in tables.values()}
    if len(ends) != 1:
        raise ValueError("Mismatched dates")
    end = ends.pop()
    # Archive may append a price-only row for the open day.
    if all(t[end] == ["", ""] for t in tables.values()):
        end -= timedelta(days=1)
    rows = []
    for i in range(7):
        day = end - timedelta(days=i)
        for a, t in tables.items():
            pair = t.get(day)
            if not pair or not all(re.fullmatch("[0-9]{1,14}", v) for v in pair):
                raise ValueError("Missing or invalid count")
            rows.append(
                dict(asset=a, day=day.isoformat(), **dict(zip(FIELDS, map(int, pair))))
            )
    return validate(dict(**NOTICE, revision=sha, collected=collected, rows=rows))


def collect():
    sha = revision(
        json.loads(
            read(
                "https://api.github.com/repos/coinmetrics/data/git/ref/heads/master",
                500000,
            )
        )["object"]["sha"]
    )
    files = {
        a: read(f"https://raw.githubusercontent.com/coinmetrics/data/{sha}/csv/{a}.csv")
        for a in ASSETS
    }
    return build(sha, files, datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"))


def atomic(path, doc):
    with NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(
            (json.dumps(doc, sort_keys=True, allow_nan=False, indent=2) + "\n").encode()
        )
    Path(f.name).replace(path)


def update(root=ROOT, loader=collect):
    path = root / "latest.json"
    flag = root / "failed.json"
    try:
        new = validate(loader())
        if path.exists():
            old = validate(json.loads(path.read_bytes()))
            if (
                new["rows"][0]["day"] < old["rows"][0]["day"]
                or new["collected"] < old["collected"]
            ):
                raise ValueError("Regression")
            if new["revision"] == old["revision"] and new["rows"] != old["rows"]:
                raise ValueError("Revision conflict")
        atomic(path, new)
        flag.unlink(missing_ok=True)
    except Exception:
        atomic(flag, {"failed": True})
        raise


def study(path=ROOT / "study.json"):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Study hash mismatch")
    rows = validate(json.loads(raw))["rows"]
    return {
        a: [sum(r[k] for r in rows if r["asset"] == a) for k in FIELDS] for a in ASSETS
    }


DIGEST = "58dd3e0629a2389ddbb515e51ac26a562fda2796e8fb41aab1bf2bbb6d4cd8a3"
if __name__ == "__main__":
    if sys.argv[1] == "study":
        print(study())
    else:
        raise SystemExit("Use study or run feed.py for production refresh")
