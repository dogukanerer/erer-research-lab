import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import supply


def seed():
    return json.loads(supply.FILE.read_bytes())


class Supply(unittest.TestCase):
    def test_scope(self):
        d = seed()
        supply.validate(d)
        for k, v in (
            ("metric", "PriceUSD"),
            ("network", "Global"),
            ("columns", ["usdc", "usdt"]),
            ("license", "unknown"),
            ("end", "2099-01-01"),
        ):
            with self.assertRaises(ValueError):
                supply.validate(dict(d, **{k: v}))

    def test_missing_zero(self):
        d = seed()
        d["rows"][0] = ["0", None]
        supply.validate(d)
        for bad in ["-1", "NaN", "1e2", 3, False, "=formula"]:
            d["rows"][0][0] = bad
            with self.assertRaises(ValueError):
                supply.validate(d)

    def test_failure(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "s.json"

            def timeout():
                raise TimeoutError()

            def cold_start():
                raise supply.ColdStart("Initial deployment")

            # Fail closed on missing incumbent or non-404 recovery failures.
            with self.assertRaises(TimeoutError):
                supply.snapshot(True, p, timeout, timeout)
            with self.assertRaises(ValueError):
                supply.snapshot(True, p, timeout, lambda: None)
            with self.assertRaises(supply.ColdStart):
                supply.snapshot(True, p, seed, cold_start)

            # Controlled cold-start bootstrap from validated local seed.
            supply.save(seed(), p)
            d = supply.snapshot(True, p, seed, cold_start, force=True)
            before = p.read_bytes()
            fallback = supply.snapshot(True, p, timeout, seed, force=True)
            self.assertEqual(fallback["outcome"], "REFRESH_FAILED")
            self.assertEqual(fallback["rows"], d["rows"])
            self.assertEqual(fallback["collected"], d["collected"])
            self.assertEqual(before, p.read_bytes())
            self.assertEqual(
                supply.snapshot(True, p, seed, seed, force=True)["outcome"],
                "SAME_SOURCE_NO_NEW_DATA",
            )
            with patch("supply.ENABLED", False):
                self.assertIsNone(supply.snapshot(True, p, seed, seed))

    def test_idempotent_zero_calls_and_fail_closed_recovery(self):
        from datetime import date
        from urllib.error import HTTPError

        d = seed()
        calls = 0

        def loader():
            nonlocal calls
            calls += 1
            return d

        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "s.json"
            with patch(
                "supply.yesterday_utc",
                return_value=date.fromisoformat(d["end"]),
            ):
                res = supply.snapshot(True, p, loader, lambda: d)
                self.assertEqual(res["outcome"], "SAME_SOURCE_NO_NEW_DATA")
                self.assertEqual(calls, 0)
                forced = supply.snapshot(True, p, loader, lambda: d, force=True)
                self.assertEqual(forced["outcome"], "SAME_SOURCE_NO_NEW_DATA")
                self.assertEqual(calls, 1)

        def fail(code):
            def fetch(url, limit):
                raise HTTPError(url, code, "err", {}, None)

            return fetch

        with self.assertRaises(supply.ColdStart):
            supply.recover(fail(404))
        with self.assertRaises(HTTPError):
            supply.recover(fail(500))
        missing = json.dumps({"commit": "b" * 40, "files": {}}).encode()
        with self.assertRaises(ValueError):
            supply.recover(lambda url, n: missing)

    def test_integrity(self):
        body = json.dumps(dict(seed(), release="b" * 40)).encode()
        m = json.dumps(
            {
                "commit": "b" * 40,
                "files": {"data/supply.json": hashlib.sha256(body).hexdigest()},
            }
        ).encode()
        with patch("supply.time.sleep"):
            self.assertEqual(
                supply.recover(
                    lambda url, n: body if url.endswith("supply.json") else m,
                ),
                seed(),
            )
            with self.assertRaises(ValueError):
                supply.recover(
                    lambda url, n: b"{}" if url.endswith("supply.json") else m,
                )

    def test_budget(self):
        with self.assertRaises(ValueError):
            supply.collect(lambda url, n: b'{"data":[]}')
        with self.assertRaises(ValueError):
            supply.collect(
                lambda url, n: (
                    b'{"data":[{"asset":"usdc","time":"2026-12-10T00:00:00Z","SplyCur":"1"}]}'
                )
            )

    def test_independent_refresh_failures(self):
        from datetime import date, timedelta

        import feed

        network = json.loads(feed.FILE.read_bytes())
        for doc, validate in ((network, feed.check), (seed(), supply.validate)):
            stale = dict(
                doc,
                end=(date.fromisoformat(doc["end"]) - timedelta(days=1)).isoformat(),
                rows=doc["rows"][:-1],
            )
            validate(stale)
            for error in (
                TimeoutError(),
                json.JSONDecodeError("invalid", "{", 0),
                {},
                stale,
            ):

                def broken(error=error):
                    if isinstance(error, Exception):
                        raise error
                    return error

                with tempfile.TemporaryDirectory() as td:
                    is_network = doc is network
                    a = feed.advance(
                        network,
                        broken if is_network else lambda: network,
                        force=True,
                    )
                    b = supply.snapshot(
                        True,
                        Path(td) / "s.json",
                        seed if is_network else broken,
                        seed,
                        force=True,
                    )
                    failed, good = (a, b) if is_network else (b, a)
                    self.assertEqual(good["outcome"], "SAME_SOURCE_NO_NEW_DATA")
                    self.assertEqual(failed["outcome"], "REFRESH_FAILED")
                    for key in ("collected", "rows", "end", "digest"):
                        self.assertEqual(failed[key], doc[key])
