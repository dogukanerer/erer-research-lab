import hashlib
import json
import math
import random
import subprocess
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import feed
import reference


def seed():
    return json.loads(feed.FILE.read_bytes())


class Gate(unittest.TestCase):
    def test_vectors(self):
        rng = random.Random(42)
        vectors = []
        for i in range(18):
            rows = [[rng.randrange(1, 10**12) for _ in range(4)] for _ in range(120)]
            if i == 0:
                rows = [[0, 0, 1, 1]] * 120
            if i % 2:
                rows[20] = [None, 0, 0, None]
            if i == 2:
                rows = [[1, 1, 0, 0]]
            opts = {
                "asset": ["both", "btc", "eth"][i % 3],
                "metric": ["ratio", "TxCnt", "AdrActCnt"][i // 3 % 3],
                "ma": [0, 7, 30, 90][i % 4],
                "base": bool(i % 2),
                "z": True,
                "corr": [30, 90][i % 2],
                "from": "2024-01-01",
                "to": "2024-05-01",
            }
            vectors.append([{"start": "2024-01-01", "rows": rows}, opts])
        actual = json.loads(
            subprocess.check_output(
                ["node", "test_stats.mjs", "--parity"],
                input=json.dumps(vectors).encode(),
            )
        )

        def compare(a, b):
            if isinstance(a, list):
                self.assertEqual(len(a), len(b))
                for x, y in zip(a, b):
                    compare(x, y)
            elif isinstance(a, dict):
                self.assertEqual(set(a), set(b))
                for k in a:
                    compare(a[k], b[k])
            elif isinstance(a, float):
                self.assertTrue(math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-10), (a, b))
            else:
                self.assertEqual(a, b)

        compare([reference.derive(*v) for v in vectors], actual)

    def test_recovery(self):
        for f in ("data/study.json", "data/latest.json"):
            data = Path(f).read_bytes()
            expected = json.loads(data)
            if "schema" in expected:
                data = json.dumps(dict(expected, release="a" * 40)).encode()
            m = json.dumps(
                {
                    "commit": "a" * 40,
                    "files": {"data/latest.json": hashlib.sha256(data).hexdigest()},
                }
            ).encode()
            with patch("feed.time.sleep"):
                self.assertEqual(
                    feed.recover(
                        lambda url, n, data=data, m=m: (
                            data if url.endswith("latest.json") else m
                        )
                    ),
                    expected,
                )
                with self.assertRaises(ValueError):
                    feed.recover(
                        lambda url, n, m=m: b"{}" if url.endswith("latest.json") else m
                    )

    def test_status(self):
        d = seed()
        self.assertEqual(
            feed.advance(d, seed, force=True)["outcome"], "SAME_SOURCE_NO_NEW_DATA"
        )
        changed = seed()
        changed["rows"][1][1] += 1
        self.assertEqual(
            feed.advance(d, lambda: changed, force=True)["outcome"], "UPDATED"
        )
        for loader in (
            lambda: dict(d, end="2000-01-01"),
            lambda: (_ for _ in ()).throw(TimeoutError()),
        ):
            result = feed.advance(d, loader, force=True)
            self.assertEqual(result["outcome"], "REFRESH_FAILED")
            self.assertEqual(result["rows"], d["rows"])

    def test_bad_schema(self):
        for k, v in (
            ("checked", "bad"),
            ("source", "https://example.org"),
            ("end", "2030-01-01"),
            ("rows", []),
            ("schema", 4),
        ):
            with self.assertRaises(ValueError):
                feed.check(dict(seed(), **{k: v}))
        for v in [None, False, -1, 1.5, 2**53]:
            d = seed()
            d["rows"][-1][0] = v
            with self.assertRaises(ValueError):
                feed.check(d)

    def test_cursor(self):
        def page(i):
            return json.dumps(
                {
                    "data": [
                        {
                            "asset": "btc",
                            "time": (
                                datetime.now(UTC).date() - timedelta(days=i)
                            ).isoformat()
                            + "T00:00:00Z",
                            "TxCnt": "0",
                            "AdrActCnt": "1",
                        }
                    ],
                    "next_page_token": "same",
                }
            ).encode()

        with patch("feed.time.sleep"):
            for n in (1, 2):
                pages = iter([page(1), page(n)])
                with self.assertRaises(ValueError):
                    feed.collect(lambda *args, pages=pages: next(pages))
        with self.assertRaises(ValueError):
            feed.get("http://example.org", 1)

    def test_retries(self):
        from urllib.error import HTTPError

        for exc in (
            TimeoutError(),
            HTTPError(feed.API, 429, "retry", {"Retry-After": "8"}, None),
        ):
            with (
                patch("feed.urllib.request.build_opener") as opener,
                patch("feed.time.sleep") as delay,
            ):
                opener.return_value.open.side_effect = exc
                with self.assertRaises(OSError):
                    feed.get(feed.API, 10)
                self.assertEqual(opener.return_value.open.call_count, 3)
                self.assertEqual(delay.call_count, 2)
                if isinstance(exc, HTTPError):
                    delay.assert_called_with(8)

    def test_older_or_incomplete(self):
        d = seed()
        yesterday = seed()
        yesterday["rows"].pop()
        yesterday["end"] = (
            (datetime.fromisoformat(d["end"]) - timedelta(days=1)).date().isoformat()
        )
        feed.check(yesterday)
        self.assertEqual(
            feed.advance(d, lambda: yesterday, force=True)["outcome"], "REFRESH_FAILED"
        )
        self.assertEqual(
            feed.advance(yesterday, seed, force=True)["outcome"], "UPDATED"
        )
        gap = seed()
        gap["rows"][42] = [None, None, None, None]
        feed.check(gap)
        self.assertEqual(
            feed.advance(d, lambda: gap, force=True)["outcome"], "REFRESH_FAILED"
        )

    def test_release_recovery_guards(self):
        for forged in (
            {"commit": "a" * 40, "files": {"../escape": "a" * 64}},
            {"commit": "not-a-hash", "files": {}},
        ):
            with self.assertRaises(ValueError):
                feed.recover(lambda *args, forged=forged: json.dumps(forged).encode())
        self.assertRaises(ValueError, feed.incumbent, b"x" * (feed.MAX_BYTES + 1))

    def test_response_order(self):
        def mock(offset):
            return {
                "asset": "btc",
                "time": (datetime.now(UTC).date() - timedelta(days=offset)).isoformat()
                + "T00:00:00Z",
                "TxCnt": "0",
                "AdrActCnt": "2",
            }

        def fetch(*args):
            return json.dumps({"data": [mock(1), mock(3), mock(1)]}).encode()

        with self.assertRaisesRegex(ValueError, "duplicate"):
            feed.collect(fetch)

    def test_idempotent_zero_calls(self):
        from datetime import date

        d = seed()
        calls = 0

        def loader():
            nonlocal calls
            calls += 1
            return d

        with patch("feed.yesterday_utc", return_value=date.fromisoformat(d["end"])):
            res = feed.advance(d, loader)
            self.assertEqual(res["outcome"], "SAME_SOURCE_NO_NEW_DATA")
            self.assertEqual(calls, 0)
            forced = feed.advance(d, loader, force=True)
            self.assertEqual(forced["outcome"], "SAME_SOURCE_NO_NEW_DATA")
            self.assertEqual(calls, 1)

    def test_cold_start_only_on_404(self):
        from urllib.error import HTTPError

        def fail(code):
            def fetch(url, limit):
                raise HTTPError(url, code, "err", {}, None)

            return fetch

        with self.assertRaises(feed.ColdStart):
            feed.recover(fail(404))
        with self.assertRaises(HTTPError):
            feed.recover(fail(500))
        with self.assertRaises(TimeoutError):
            feed.recover(lambda *args: (_ for _ in ()).throw(TimeoutError()))
