import hashlib
import json
import subprocess
import unittest
from pathlib import Path

import lab
from offline import calculate, equal, subtract


class Desk(unittest.TestCase):
    def test_period_reference(self):
        a = {
            "start": "2026-01-01",
            "end": "2026-01-04",
            "rows": [[0, 2, 5, 1], [3, 3, 7, 1], [5, 2, 3, 1], [8, 4, 0, 2]],
        }
        b = dict(
            a,
            rows=[
                ["100000000000000.000000000000000000000001", "0"],
                ["100000000000000.000000000000000000000002", "1"],
                ["4", "2"],
                ["1", "3"],
            ],
        )
        cases = []

        def case(opts, act=a):
            s = {
                "asset": "both",
                "metric": "TxCnt",
                "compare": "custom",
                "a0": a["start"],
                "a1": "2026-01-02",
                "b0": "2026-01-03",
                "b1": a["end"],
            } | opts
            d = (
                {"activity": act}
                if "pair" not in s
                else {"supply": b, "activity": act}
                if s["pair"] == "cross"
                else {"supply": b}
            )
            if "pair" in s:
                s["dataset"] = "supply"
            cases.append([d, s])
            return calculate(d, s)

        x = case({})
        self.assertEqual(x["windows"][1]["stats"][0]["total"], 13)
        self.assertEqual(
            case({"metric": "ratio"})["windows"][0]["stats"][0]["value"], 0.5
        )
        self.assertEqual(
            case({"metric": "AdrActCnt", "a1": a["start"]})["changes"][0]["delta"], 1
        )
        self.assertIsNone(case({"a1": a["start"]})["changes"][0]["percent"])
        self.assertIsNone(case({"a0": "2025-12-31"})["changes"][0]["delta"])
        for metric, value in [("ratio", 0), ("AdrActCnt", None)]:
            y = case(
                {"metric": metric}, dict(a, rows=[[1, value, 2, 2], *a["rows"][1:]])
            )
            self.assertEqual(y["windows"][0]["count"], 1)
            self.assertIsNone(y["changes"][1]["delta"])
        self.assertEqual(
            case({"pair": "pair"})["windows"][0]["stats"][0]["net"],
            "0.000000000000000000000001",
        )
        self.assertEqual(subtract("1", "1.01"), "-0.01")
        case({"pair": "cross"})
        case({"pair": "usdt"})
        case({"compare": "365"})
        case({}, dict(a, rows=[[11, 2, 5, 1], *a["rows"][1:]]))
        script = """
import {compare} from './period.mjs';
import {read,query} from './state.mjs';
import {presets} from './registry.mjs';
import assert from 'node:assert/strict';
import fs from 'node:fs';
for(const p of presets){const s=read(new URL(p.href,'https://example.org/').search);assert.deepEqual(read(query(s)),s)}
assert(!read('compare=custom&a0=2026-01-02&a1=2026-01-03&b0=2026-01-03&b1=2026-01-04').compare);
assert(!read('compare=42').compare);
assert.equal(read('dataset=supply&pair=bad').pair,'pair');
assert.equal(read('ma=7&'+'a'.repeat(512)).ma,0);
console.log(JSON.stringify(JSON.parse(fs.readFileSync(0,'utf8')).map(([d,s])=>compare(d,s))));
"""
        actual = json.loads(
            subprocess.check_output(
                ["node", "--input-type=module", "-e", script],
                input=json.dumps(cases).encode(),
            )
        )
        for (d, s), got in zip(cases, actual, strict=True):
            self.assertTrue(equal(calculate(d, s), got), s)

    def test_archive_integrity_licenses_and_isolation(self):
        baseline = json.loads(Path("nextmove-hashes.json").read_bytes())
        self.assertEqual(len(baseline), 29)
        archive = Path("archive/nextmove")
        for name, expected in baseline.items():
            target = archive / name.removeprefix("nextmove/")
            self.assertTrue(target.is_file(), name)
            self.assertEqual(hashlib.sha256(target.read_bytes()).hexdigest(), expected)
        self.assertEqual(
            hashlib.sha256(Path("data/study.json").read_bytes()).hexdigest(),
            lab.DIGEST,
        )
        self.assertIn("MIT License", Path("LICENSE").read_text())
        data_lic = Path("DATA_LICENSE.md").read_text()
        self.assertIn("CC BY-NC 4.0", data_lic)
        self.assertIn("Non-Commercial", data_lic)
        header = Path("header.html").read_text()
        self.assertIn("Content-Security-Policy", header)
        self.assertIn('name="referrer" content="no-referrer"', header)
        site_js = Path("site.js").read_text()
        self.assertIn("erer.research-lab.appearance.v1", site_js)
        self.assertNotIn('localStorage.setItem("appearance"', site_js)
        self.assertNotIn("localStorage.clear", site_js)
        self.assertNotIn("localStorage.clear", Path("desk.mjs").read_text())
        self.assertIn("erer.evidence.views.v", Path("desk.mjs").read_text())
        self.assertIn("42 * 3600000", Path("explorer.js").read_text())
        self.assertIn("42 * 3600000", Path("supply.mjs").read_text())
        self.assertIn("Clock mismatch", Path("supply.mjs").read_text())
        for path in sorted(Path("data").glob("*.json")):
            body = path.read_bytes().lower()
            for term in (b"defillama", b"llama.fi", b"coingecko", b"glassnode"):
                self.assertNotIn(term, body, (path, term))
