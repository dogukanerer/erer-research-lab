"""Build the V5 archive independently of the immutable V3 study."""

import hashlib
import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from lab import ASSETS, FIELDS, LICENSE, SOURCE, read, revision, series

HISTORY = Path("data/history.json")
NOTICE = {
    "creator": "Coin Metrics, Inc",
    "license": LICENSE,
    "source": SOURCE,
    "changes": "Aligned daily BTC and ETH counts on shared UTC dates; compacted to integer arrays, retaining zeros and null gaps.",
}
COLUMNS = [f"{a}.{k}" for a in ASSETS for k in FIELDS]


def validate_history(doc):
    if set(doc) != {*NOTICE, "revision", "start", "end", "columns", "rows"}:
        raise ValueError("Unexpected history schema")
    if any(doc[k] != v for k, v in NOTICE.items()):
        raise ValueError("Missing provenance")
    revision(doc["revision"])
    if doc["columns"] != COLUMNS:
        raise ValueError("Unexpected columns")
    start, end = (date.fromisoformat(doc[k]) for k in ("start", "end"))
    if start.isoformat() != doc["start"] or end.isoformat() != doc["end"]:
        raise ValueError("Noncanonical date")
    days = (end - start).days + 1
    if end >= datetime.now(UTC).date() or not 1 <= days <= 20000:
        raise ValueError("Invalid date range")
    if len(doc["rows"]) != days:
        raise ValueError("Date coverage mismatch")
    for row in doc["rows"]:
        if not isinstance(row, list) or len(row) != 4:
            raise ValueError("Invalid row")
        if any(
            n is not None and (type(n) is not int or not 0 <= n < 10**14) for n in row
        ):
            raise ValueError("Invalid count")
    if any(n is None for n in doc["rows"][-1]):
        raise ValueError("Incomplete final date")
    return doc


def build_history(sha, files):
    tables = {a: series(files[a]) for a in ASSETS}
    start = max(min(t) for t in tables.values())
    common = set.intersection(*(set(t) for t in tables.values()))

    def value(raw):
        if raw == "":
            return None
        if not raw.isascii() or not raw.isdecimal() or len(raw) > 14:
            raise ValueError("Invalid count")
        return int(raw)

    def row(day):
        return [value(v) for a in ASSETS for v in tables[a].get(day, ["", ""])]

    complete = [day for day in common if all(n is not None for n in row(day))]
    if not complete:
        raise ValueError("No common complete observations")
    end = max(complete)
    days = (end - start).days + 1
    if not 1 <= days <= 20000:
        raise ValueError("Invalid date range")
    return validate_history(
        dict(
            **NOTICE,
            revision=sha,
            start=start.isoformat(),
            end=end.isoformat(),
            columns=COLUMNS,
            rows=[row(start + timedelta(days=i)) for i in range(days)],
        )
    )


def load(path=HISTORY):
    raw = path.read_bytes()
    return validate_history(json.loads(raw)), hashlib.sha256(raw).hexdigest()


def encode(doc):
    return (json.dumps(doc, separators=(",", ":"), allow_nan=False) + "\n").encode()


def verify_upstream(path=HISTORY):
    doc, digest = load(path)
    sha = revision(doc["revision"])
    files = {
        a: read(f"https://raw.githubusercontent.com/coinmetrics/data/{sha}/csv/{a}.csv")
        for a in ASSETS
    }
    if encode(build_history(sha, files)) != path.read_bytes():
        raise ValueError("Archive does not match pinned upstream")
    return digest


if __name__ == "__main__":
    import sys

    doc, digest = load()
    if sys.argv[1:] == ["--verify-upstream"]:
        digest = verify_upstream()
    elif sys.argv[1:]:
        raise SystemExit("Use history.py [--verify-upstream]")
    print(doc["start"], doc["end"], len(doc["rows"]), digest)
