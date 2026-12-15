import json
import unittest
from datetime import date
from pathlib import Path

import history


class HistoryTests(unittest.TestCase):
    def test_calendar_and_null(self):
        files = {
            "btc": (
                b"time,TxCnt,AdrActCnt\n2026-05-20,1,2\n2026-05-22,0,3\n"
                b"2026-05-23,4,5\n2026-05-24,,\n"
            ),
            "eth": (
                b"time,TxCnt,AdrActCnt\n2026-05-20,3,4\n2026-05-21,5,6\n"
                b"2026-05-22,7,8\n2026-05-23,9,10\n2026-05-24,,\n"
            ),
        }
        doc = history.build_history("a" * 40, files)
        self.assertEqual(doc["end"], "2026-05-23")
        self.assertEqual(doc["rows"][1], [None, None, 5, 6])
        self.assertEqual(doc["rows"][2], [0, 3, 7, 8])
        doc["rows"].pop()
        with self.assertRaises(ValueError):
            history.validate_history(doc)

    def test_published_snapshot(self):
        doc, digest = history.load()
        self.assertEqual(len(digest), 64)
        self.assertGreaterEqual(len(doc["rows"]), 455)
        start = date.fromisoformat(doc["start"])
        original = json.loads(Path("data/study.json").read_bytes())
        for r in original["rows"]:
            i = (date.fromisoformat(r["day"]) - start).days
            self.assertGreaterEqual(i, 0)
            offset = 0 if r["asset"] == "btc" else 2
            self.assertEqual(
                doc["rows"][i][offset : offset + 2], [r["TxCnt"], r["AdrActCnt"]]
            )
