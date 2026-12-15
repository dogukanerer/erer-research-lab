import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import lab


def sample():
    return json.loads(Path("data/study.json").read_bytes())


class Tests(unittest.TestCase):
    def test_zero(self):
        d = sample()
        d["rows"][0]["TxCnt"] = 0
        lab.validate(d)

    def test_bad_counts(self):
        for value in (None, True, -1, 1.3, float("nan"), float("inf"), "1"):
            d = sample()
            d["rows"][0]["TxCnt"] = value
            with self.assertRaises(ValueError):
                lab.validate(d)

    def test_missing(self):
        d = sample()
        del d["rows"][0]["TxCnt"]
        with self.assertRaises(ValueError):
            lab.validate(d)

    def test_identity(self):
        for bad in ("duplicate", "missing", "clock"):
            d = sample()
            if bad == "duplicate":
                d["rows"][1] = d["rows"][0]
            elif bad == "missing":
                d["rows"].pop()
            else:
                d["collected"] = "bad"
            with self.assertRaises(ValueError):
                lab.validate(d)

    def test_csv(self):
        for raw in (
            b"",
            b"time,TxCnt,AdrActCnt\n2026-01-01,2,3\n2026-01-01,3,4",
            b"bad",
            b"time,TxCnt,AdrActCnt\n2026-01-01,2",
        ):
            with self.assertRaises(ValueError):
                lab.series(raw)

    def test_round_trip(self):
        d = sample()
        files = {
            a: (
                "time,TxCnt,AdrActCnt\n"
                + "".join(
                    f"{r['day']},{r['TxCnt']},{r['AdrActCnt']}\n"
                    for r in d["rows"]
                    if r["asset"] == a
                )
            ).encode()
            for a in lab.ASSETS
        }
        self.assertEqual(lab.build(d["revision"], files, d["collected"]), d)
        files["btc"] = files["btc"].replace(b"729353", b"")
        with self.assertRaises(ValueError):
            lab.build(d["revision"], files, d["collected"])

    def test_timeout(self):
        with (
            patch("lab.urllib.request.urlopen", side_effect=TimeoutError) as req,
            patch("lab.time.sleep"),
        ):
            with self.assertRaises(TimeoutError):
                lab.read("https://example.org")
            self.assertEqual(req.call_count, 3)

    def test_preserve(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            lab.update(root, sample)
            path = root / "latest.json"
            before = path.read_bytes()
            for loader in (lambda: json.loads("{"), dict, lambda: lab.read("bad-url")):
                with self.assertRaises(ValueError):
                    lab.update(root, loader)
                self.assertEqual(before, path.read_bytes())
                self.assertTrue((root / "failed.json").exists())
            changed = sample()
            changed["revision"] = "a" * 40
            changed["rows"][0]["TxCnt"] = 0
            lab.update(root, lambda: changed)
            self.assertFalse((root / "failed.json").exists())
            self.assertNotEqual(before, path.read_bytes())
            self.assertEqual(
                lab.study(), {"btc": [4481770, 4359447], "eth": [15109848, 5985237]}
            )
            with self.assertRaises(ValueError):
                lab.study(path)
