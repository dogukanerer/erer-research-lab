"""Browser acceptance for Evidence Desk. Reuse the running Chrome session."""

import csv
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree


def verify_pack(raw, script, tamper=False, expected_script=None):
    with tempfile.TemporaryDirectory() as td, zipfile.ZipFile(io.BytesIO(raw)) as z:
        assert z.testzip() is None and len(z.namelist()) == 8
        assert set(z.namelist()) == {
            "observations.csv",
            "inputs.json",
            "analysis.json",
            "figure.svg",
            "README.md",
            "methodology.md",
            "reproduce.py",
            "manifest.json",
        }
        assert z.read("reproduce.py") == script
        if expected_script is not None:
            assert script == expected_script
        spec = json.loads(z.read("analysis.json"))
        assert spec["sources"][0]["license"].endswith("by-nc/4.0/")
        rows = list(csv.reader(io.StringIO(z.read("observations.csv").decode())))
        assert all(len(r) == len(rows[0]) for r in rows)
        expected = spec["expected"]
        assert len(rows) == 1 + sum(
            len(line)
            for w in expected.get("windows", [{"selected": expected.get("lines")}])
            for line in w["selected"]
        )
        root = ElementTree.fromstring(z.read("figure.svg"))
        assert root[0].tag.endswith("title") and all(
            "href" not in k for node in root.iter() for k in node.attrib
        )
        z.extractall(td)
        cmd = [sys.executable, "-I", "reproduce.py"]
        subprocess.run(cmd, cwd=td, check=True, timeout=20)
        assert Path(td, "results.json").exists()
        if tamper:
            Path(td, "inputs.json").write_bytes(b"{}")
            r = subprocess.run(
                cmd, cwd=td, check=False, capture_output=True, timeout=20
            )
            assert r.returncode and b"Integrity failure" in r.stderr
        return spec


def run(b, base, bind, audit, download, live):
    t = b.new_page(viewport={"width": 1024, "height": 900})
    bind(t)
    t.goto(base, wait_until="networkidle")
    assert not t.evaluate(
        "performance.getEntriesByType('resource').some(e=>/pack.mjs|supply.json|reproduce.py/.test(e.name))"
    )
    assert (
        t.locator("#questions a").count() == 6 and t.locator("#library a").count() == 8
    )
    t.click("#figures summary")
    links = t.locator("#library a").evaluate_all("a=>a.map(x=>x.href)")
    assert set(t.locator("#questions a").evaluate_all("a=>a.map(x=>x.href)")) <= set(
        links
    )
    script = download(t, "python")
    if live:
        live_script = t.request.get(base + "reproduce.py")
        assert live_script.ok
        expected_script = live_script.body()
        assert (
            hashlib.sha256(expected_script).hexdigest()
            == t.locator('meta[name="reference"]').get_attribute("content")
        )
    else:
        expected_script = Path("_site/reproduce.py").read_bytes()
    for i, url in enumerate(
        [
            *links,
            base + "?dataset=supply&pair=cross",
            base + "?compare=7&dataset=supply&pair=pair",
            base + "?compare=365&dataset=supply&pair=cross",
            base + "?ma=7&base=1&corr=30&z=1&metric=ratio",
        ]
    ):
        t.goto(url, wait_until="networkidle")
        assert abs(t.locator("#explorer").bounding_box()["y"]) < 50, (
            url,
            t.locator("#explorer").bounding_box(),
        )
        raw = download(t, "pack")
        spec = verify_pack(raw, script, i == 0, expected_script=expected_script)
        if i == 0:
            assert spec["settings"]["base"]
            assert download(t, "pack") == raw
        if i == 2:
            t.select_option("#duration", "custom")
            t.fill("#b0", t.input_value("#a1"))
            t.click("#periodDesk form button")
            assert "before" in t.inner_text("#periodError")
        print("Pack", i, spec["query"], flush=True)
    if not live:
        t.goto(base, wait_until="networkidle")
        t.click("#exportOpen")
        with t.expect_download() as dl:
            t.evaluate(
                """()=>{const p=document.querySelector('#pack');p.click();p.click();document.querySelector('#ranges button').click()}"""
            )
        assert (
            verify_pack(
                dl.value.path().read_bytes(),
                script,
                expected_script=expected_script,
            )["settings"]["range"]
            == "90D"
        )
        assert "30D" in t.url
        t.click("#saveForm #fixed")
        t.fill("#viewName", "<b>" + ("x" * 57))
        t.click("#saveForm button")
        assert not t.locator("#savedList b").count() and "Fixed dates" in t.inner_text(
            "#savedList"
        )
        t.click("#saveForm button")
        assert "in use" in t.inner_text("#saveStatus")
        t.once("dialog", lambda d: d.accept("Changed"))
        t.click("#savedList button:text('Rename')")
        t.click("#savedList button:text('Update')")
        t.click("#savedList a")
        t.wait_for_selector("#values td")
        assert "range=Custom" in t.url
        t.click("#savedList button:text('Delete')")
        assert "No saved" in t.inner_text("#savedList")
        t.evaluate("localStorage.setItem('erer.evidence.views.v1','oops')")
        t.reload(wait_until="networkidle")
        assert "damaged" in t.inner_text("#saveStatus")
        t.evaluate("()=>{Storage.prototype.setItem=()=>{throw new Error()}}")
        t.fill("#viewName", "Denied")
        t.click("#saveForm button")
        assert "unavailable" in t.inner_text("#saveStatus")
        damaged = json.loads(Path("_site/data/latest.json").read_bytes())
        damaged["rows"][-4][1] = 0
        damaged["rows"][-5][2] = None
        t.route("**/data/latest.json", lambda r: r.fulfill(json=damaged), times=1)
        t.goto(base + "?metric=ratio&compare=7", wait_until="networkidle")
        spec = verify_pack(
            download(t, "pack"),
            script,
            expected_script=expected_script,
        )
        assert spec["expected"]["windows"][1]["count"] == 5
        assert spec["expected"]["changes"][0]["delta"] is None
        t.goto(base, wait_until="networkidle")
        t.route("**/data/supply.json", lambda r: r.fulfill(json={}), times=1)
        t.click("#supplyTab")
        t.wait_for_selector("#retry")
        t.click("#retry")
        t.click("#networkTab")
        t.wait_for_selector("#values td")
        assert not t.is_visible("#supply")
        t.click("#supplyTab")
        t.wait_for_selector("#srows td")
        t.select_option("#pair", "usdt")
        t.go_back()
        t.wait_for_function("document.querySelector('#pair').value==='pair'")
        t.go_forward()
        t.wait_for_function("document.querySelector('#pair').value==='usdt'")
        for theme in ("light", "dark"):
            t.emulate_media(color_scheme=theme)
            for w in (320, 375, 768, 1024, 1440):
                t.set_viewport_size({"width": w, "height": 812})
                t.goto(base + "?compare=30", wait_until="networkidle")
                audit(t, "comparison", theme, w)
                t.click("#exportOpen")
                audit(t, "pack", theme, w)
                t.click("#download summary")
                t.click("#saveForm #fixed")
                audit(t, "saved", theme, w)
                if w == 768:
                    t.evaluate("document.documentElement.style.fontSize='200%'")
                    assert t.evaluate(
                        "document.documentElement.scrollWidth<=innerWidth"
                    )
        n = b.new_page(java_script_enabled=False)
        n.goto(base)
        assert (
            n.locator(".feature a").is_visible()
            and n.locator("a[href='#explorer']").first.is_visible()
        )
        n.close()
    t.close()
    print("Evidence Desk verified", flush=True)
