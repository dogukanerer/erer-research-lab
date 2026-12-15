import base64
import csv
import json
import os
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from time import perf_counter
from urllib.parse import unquote, urlparse

from playwright.sync_api import sync_playwright

import verify_desk
from lab import LICENSE, SITE


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def translate_path(self, path):
        return str(
            Path("_site")
            / Path(
                os.path.normpath(
                    "/"
                    + unquote(urlparse(path).path).removeprefix("/erer-research-lab/")
                ).lstrip("/")
            )
        )


live = "live" in sys.argv
if live:
    base = SITE
else:
    # Chrome opens more simultaneous connections than the default backlog of five.
    ThreadingHTTPServer.request_queue_size = 64
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}/erer-research-lab/"


errors = []
links = set()


def bind(t):
    t.on("pageerror", lambda e: errors.append(str(e)))
    t.on(
        "console", lambda m: errors.append(m.text[:200]) if m.type == "error" else None
    )
    t.on(
        "response",
        lambda r: errors.append((r.status, r.url)) if r.status >= 400 else None,
    )
    t.on("requestfailed", lambda r: errors.append((r.url, r.failure, t.url)))
    t.on(
        "request",
        lambda r: (
            errors.append(("external", r.url))
            if r.url.startswith("http") and not r.url.startswith(base)
            else None
        ),
    )
    t.set_default_timeout(6000)


def audit(t, name, theme, width):
    favicon = t.locator('link[rel="icon"]').get_attribute("href")
    assert favicon.startswith("data:image/svg+xml;base64,")
    assert (
        base64.b64decode(favicon.split(",", 1)[1], validate=True)
        == Path("mark.svg").read_bytes()
    )
    if name == "index":
        assert t.evaluate(
            """async()=>{const image=new Image();image.src=document.querySelector('link[rel=icon]').href;await image.decode();return image.naturalWidth>0}"""
        )
    if not t.evaluate("document.documentElement.scrollWidth<=innerWidth"):
        errors.append(("overflow", name, width, theme))
    if not t.locator(".nav-link.active").count():
        errors.append(("no nav", name))
    if width in (375, 1440) and os.getenv("SHOTS"):
        t.evaluate("window.scrollTo({top:0,behavior:'instant'})")
        t.wait_for_timeout(180)
        t.screenshot(
            path=f"{os.environ['SHOTS']}/{name}-{theme}-{width}.png", full_page=True
        )
    if width == 1440:
        links.update(
            t.eval_on_selector_all(
                "a[href],link[href],script[src],img[src]",
                "ns=>ns.map(n=>n.href||n.src)",
            )
        )
    if width in (375, 1440) and os.getenv("AXE"):
        if not t.evaluate("typeof window.axe !== 'undefined'"):
            t.add_script_tag(path=os.environ["AXE"])
        assert t.evaluate("axe.version") == "4.11.1"
        issues = t.evaluate(
            "async()=> (await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21aa']}})).violations.map(v=>[v.id,v.nodes.map(n=>n.target).slice(0,3)])"
        )
        print("axe", name, theme, width, len(issues), flush=True)
        if issues:
            errors.append((theme, name, width, issues))


def download_supply(t):
    if not t.evaluate("document.querySelector('#download').open"):
        t.click("#exportOpen")
    with t.expect_download() as dl:
        t.locator("#sdownloads button", has_text="JSON").click()
    return dl.value.path().read_bytes()


def download(t, kind):
    if not t.evaluate("document.querySelector('#download').open"):
        t.click("#exportOpen")
    with t.expect_download() as dl:
        t.click("#" + kind)
    return dl.value.path().read_bytes()


def explore(t, width):
    menu = t.locator(".navbar-toggler")
    if menu.is_visible():
        menu.focus()
        t.keyboard.press("Enter")
        t.wait_for_selector("#navbarCollapse.show .nav-link.active")
        t.keyboard.press("Enter")
        t.wait_for_selector(".nav-link.active", state="hidden")
    t.focus("#asset")
    t.keyboard.press("Tab")
    assert t.evaluate("document.activeElement.id") == "metric"
    t.keyboard.press("/")
    assert not t.locator("dialog").is_visible()
    t.focus("#chart")
    t.keyboard.press("Home")
    assert t.get_attribute("#chart", "aria-valuenow") == "0"
    t.keyboard.press("ArrowRight")
    assert t.get_attribute("#chart", "aria-valuenow") == "1"
    t.keyboard.press("Escape")
    assert not t.get_attribute("#cursor", "d")
    t.keyboard.press("Control+k")
    t.fill("#query", "theme")
    assert t.locator("#results button").count() == 1
    t.keyboard.press("Escape")
    t.wait_for_function("document.activeElement.id==='chart'")
    t.keyboard.press("/")
    t.keyboard.press("Shift+Tab")
    assert t.evaluate("document.activeElement.id") == "close"
    t.keyboard.press("Escape")
    t.select_option("#asset", "eth")
    t.select_option("#metric", "AdrActCnt")
    t.click("#next")
    assert t.inner_text("#page").startswith("2 /")
    t.click("#prev")
    t.click("[data-sort=raw]")
    d = json.loads(download(t, "json"))
    rows = d["rows"]
    assert (
        len(rows) == 90
        and d["license"] == LICENSE
        and rows
        == sorted(
            rows, key=lambda r: r["raw"] if r["raw"] is not None else float("inf")
        )
    )
    assert t.locator("#values tbody tr").all_inner_texts() == [
        f"{r['date']}\tETH\t{r['AdrActCnt']:,}\t{r['display']:,}\t—\t—"
        if r["raw"] is not None
        else f"{r['date']}\tETH\t—\t—\t—\t—"
        for r in rows[:12]
    ]
    t.focus("#chart")
    t.keyboard.press("Home")
    assert min(r["date"] for r in rows) in t.inner_text("#readout")
    t.click("#reset")
    t.click("#ranges button:last-child")
    t.fill("#from", "2010-01-01")
    t.fill("#to", "2010-01-02")
    t.click("#custom button")
    assert t.is_disabled("#json") and "No observations" in t.inner_text("#count")
    t.click("#reset")
    assert t.locator("#values tbody tr").count() == 12 and "180 daily" in t.inner_text(
        "#count"
    )
    print(width, "interactions passed", flush=True)


def advanced(t):
    t.click("#advanced summary")
    t.select_option("#ma", "90")
    t.select_option("#corr", "30")
    for key in ("base", "z", "log"):
        t.check("#" + key)
    t.select_option("#metric", "ratio")
    t.click("#ranges button:nth-child(4)")
    t.wait_for_function("document.querySelector('#count').innerText.includes('daily')")
    start = perf_counter()
    t.click("[data-sort=display]")
    t.evaluate(
        "()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))"
    )
    print("ALL sort ms", round((perf_counter() - start) * 1000))
    assert not t.locator("#chart svg path[d*=NaN]").count()
    doc = json.loads(download(t, "json"))
    assert (
        doc["ma"] == 90
        and doc["corr"] == 30
        and doc["anchor"]
        and doc["base"]
        and doc["z"]
        and doc["log"]
    )
    rows = list(csv.DictReader(download(t, "csv").decode().splitlines()))
    assert len(rows) == len(doc["rows"]) >= 910
    assert all(
        r["license"] == LICENSE
        and r["date"] == a["date"]
        and r["asset"] == a["asset"]
        and (float(r["display"]) if r["display"] else None) == a["display"]
        for r, a in zip(rows, doc["rows"])
    )
    assert download(t, "png").startswith(b"\x89PNG")
    url = t.url
    t.reload(wait_until="networkidle")
    assert t.is_checked("#base") and t.input_value("#ma") == "90"
    t.click("#reset")
    t.go_back()
    assert t.url == url and t.is_checked("#base")
    t.go_forward()
    assert not t.is_checked("#base")
    t.goto(
        base
        + "?unknown=1&ma=999&asset=%3Cbad%3E&range=Custom&from=2024-02-30&to=2024-03-12",
        wait_until="networkidle",
    )
    assert "?" not in t.url and t.input_value("#asset") == "both"
    t.click("#share")
    t.wait_for_function("document.getElementById('share').innerText==='Copied'")


def edition(t, theme, width):
    t.set_viewport_size({"width": width, "height": 950})
    t.goto(base, wait_until="networkidle")
    assert t.evaluate(
        "performance.getEntriesByType('resource').every(e=>!e.name.endsWith('/supply.json'))"
    )
    t.check("#events")
    assert "events=1" in t.url
    if t.is_visible("#eventnote button"):
        t.click("#eventnote button")
    if not t.locator("#markers button").count():
        assert t.is_visible("#eventnote button")
    else:
        t.focus("#markers button:last-child")
        t.keyboard.press("Enter")
        assert t.locator("#eventnote a").count() >= 1
        audit(t, "events", theme, width)
        if "range=ALL" in t.url:
            t.go_back()
            assert t.is_checked("#events") and t.locator("#markers button").count() == 0
            t.go_forward()
        t.tap("#markers button")
        assert t.locator("#eventnote a").count()
    t.click("#reset")
    t.goto(base + "research.html", wait_until="networkidle")
    t.click(".paper-link")
    t.wait_for_selector("#paper")
    t.wait_for_load_state("networkidle")
    if not live:
        coverage = json.loads(Path("_site/data/latest.json").read_bytes())
        if coverage["start"] <= "2026-05-17" and coverage["end"] >= "2026-05-23":
            assert "14 daily" in t.inner_text("#count")
        elif coverage["start"] > "2026-05-23":
            assert "No observations" in t.inner_text("#count")
    related = t.url.split("#")[0]
    audit(t, "context", theme, width)
    t.click("#clearPaper")
    assert not t.is_visible("#paper")
    t.go_back()
    t.wait_for_selector("#paper")
    t.go_forward()
    assert not t.is_visible("#paper")
    for bad in [
        related + "&ma=7",
        related + "&context=bad",
        base + "?context=bad&range=Custom&from=2010-01-01&to=2010-01-03",
    ]:
        t.goto(bad, wait_until="networkidle")
        assert not t.is_visible("#paper") and "context" not in t.url
    assert "No observations" in t.inner_text("#count")
    t.click("#reset")
    if not t.is_visible("#supplyTab"):
        return
    t.click("#supplyTab")
    t.wait_for_selector("#srows td")
    t.focus("#splot")
    t.keyboard.press("Home")
    assert "100" in t.inner_text("#sread")
    audit(t, "supply", theme, width)
    for mode in ["usdc", "usdt", "cross"]:
        t.select_option("#pair", mode)
        audit(t, "supply-" + mode, theme, width)
    t.select_option("#srange", "all")
    t.click("#snext")
    assert t.inner_text("#spage").startswith("2 /")
    if width == 1440:

        def get(kind):
            if not t.evaluate("document.querySelector('#download').open"):
                t.click("#exportOpen")
            with t.expect_download() as dl:
                t.locator("#sdownloads button", has_text=kind).click()
            return dl.value.path().read_bytes()

        d = json.loads(get("JSON"))
        parsed = list(csv.DictReader(get("CSV").decode().splitlines()))
        assert d["license"] == d["activityLicense"] == LICENSE and d["anchor"]
        assert len(parsed) == len(d["rows"]) >= 910
        assert all(
            r["date"] == x["date"]
            and r["asset"] == x["asset"]
            and r["raw"] == ("" if x["raw"] is None else str(x["raw"]))
            and r["license"] == LICENSE
            for r, x in zip(parsed, d["rows"])
        )
        assert get("PNG").startswith(b"\x89PNG")
    t.click("#networkTab")
    t.click("#supplyTab")
    assert (
        t.evaluate(
            "performance.getEntriesByType('resource').filter(e=>e.name.endsWith('/supply.json')).length"
        )
        == 1
    )
    print("New flows", theme, width, "issues", errors[-3:], flush=True)


with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    print("Browser", b.version, "axe", bool(os.getenv("AXE")))
    for theme in ("light", "dark"):
        t = b.new_page(
            viewport={"width": 1440, "height": 950},
            color_scheme=theme,
            permissions=["clipboard-read", "clipboard-write"],
            has_touch=True,
        )
        bind(t)
        t.add_init_script(
            "window.cls=0;new PerformanceObserver(l=>l.getEntries().forEach(e=>{if(!e.hadRecentInput)window.cls+=e.value})).observe({type:'layout-shift',buffered:true})"
        )
        t.goto(base, wait_until="networkidle")
        t.wait_for_selector("#values td")
        t.wait_for_timeout(300)
        perf = t.evaluate(
            """()=>{const a=[...performance.getEntriesByType('navigation'),...performance.getEntriesByType('resource')];return [a.reduce((s,e)=>s+e.decodedBodySize,0),a.reduce((s,e)=>s+e.transferSize,0),cls,Math.max(...a.map(e=>e.responseEnd)),a.filter(e=>e.name.endsWith('/latest.json')).length]}"""
        )
        print(theme, "cold", perf, flush=True)
        assert perf[0] <= 950000 and perf[2] <= 0.05 and perf[4] == 1
        for width in (1440, 1024, 768, 375, 320):
            t.set_viewport_size({"width": width, "height": 950})
            for name in ("index", "research", "projects", "notes", "about"):
                t.goto(base + name + ".html", wait_until="networkidle")
                if name == "index":
                    t.wait_for_selector("#values td")
                t.wait_for_timeout(120)
                assert t.get_attribute("html", "data-theme") == theme
                audit(t, name, theme, width)
                if name == "index":
                    t.tap("#chart")
                    assert t.get_attribute("#cursor", "d")
                    explore(t, width)
                    if width == 1440:
                        advanced(t)
                if name == "research" and width == 1440:
                    for k in ("apa", "bib"):
                        t.click("#" + k)
                        t.wait_for_function(
                            "id => document.getElementById(id).innerText==='Copied'",
                            arg=k,
                        )
                        assert "One week" in t.evaluate(
                            "navigator.clipboard.readText()"
                        )
                    t.emulate_media(media="print")
                    assert not t.is_visible("#tools") and t.is_visible("main")
                    t.emulate_media(media="screen")
            print(theme, width, "issues", errors[-3:], flush=True)
        for w in (1440, 375, 320):
            edition(t, theme, w)
        t.click("#theme")
        t.reload(wait_until="networkidle")
        assert t.get_attribute("html", "data-theme") != theme
        assert t.evaluate(
            "localStorage.getItem('erer.research-lab.appearance.v1') !== null"
            " && localStorage.getItem('appearance') === null"
        )
        t.close()
    t = b.new_page()
    bind(t)
    for page in ("index", "evidence", "governance", "methodology", "replication"):
        t.goto(base + "nextmove/" + page + ".html", wait_until="networkidle")
        assert t.locator("h1").count()
        links.update(
            t.eval_on_selector_all(
                "a[href],link[href],script[src],img[src]",
                "ns=>ns.map(n=>n.href||n.src)",
            )
        )
    icon = t.request.get(base + "mark.svg")
    assert icon.ok and icon.body() == Path("mark.svg").read_bytes()
    for url in links:
        if url.startswith(base):
            assert t.request.get(url.split("#")[0]).ok, url
        elif url.startswith(base.split("/erer-research-lab/")[0] + "/"):
            assert (
                url == "https://dogukanerer.github.io/equity-evidence-lens/" and live
            ), url
    print("Links", len(links), "errors", errors[:8], flush=True)
    assert not errors
    if not live:
        t.route("**/data/latest.json", lambda r: r.fulfill(json={"rows": []}))
        t.goto(base, wait_until="networkidle")
        assert "unavailable" in t.inner_text("#status")
        if t.is_visible("#supplyTab"):
            t.click("#supplyTab")
            t.wait_for_selector("#srows td")
            assert t.locator('#pair option[value="cross"]').is_disabled()
            assert json.loads(download_supply(t))["metric"] == "SplyCur"
            print("Invalid activity snapshot: independent supply export passed")
        t.unroute("**/data/latest.json")
        assert not errors
        data = json.loads(Path("_site/data/latest.json").read_bytes())
        data["outcome"] = "REFRESH_FAILED"
        t.route("**/data/latest.json", lambda r: r.fulfill(json=data))
        t.goto(base, wait_until="networkidle")
        assert (
            "Refresh failed" in t.inner_text("#status")
            and t.locator("#values td").count() > 0
        )
        t.unroute("**/data/latest.json")
        if t.is_visible("#supplyTab"):
            t.route("**/data/supply.json", lambda r: r.fulfill(json={"rows": []}))
            t.click("#supplyTab")
            t.wait_for_function(
                "document.getElementById('supplyStatus').textContent.includes('unavailable')"
            )
            t.click("#networkTab")
            assert t.locator("#values td").count() > 0
            t.unroute("**/data/supply.json")
        t.clock.install()
        t.goto(base, wait_until="networkidle")
        t.clock.fast_forward(48 * 3600 * 1000)
        assert "Stale" in t.inner_text("#status")
        assert not errors
    verify_desk.run(b, base, bind, audit, download, live)
    print("Final browser issues", errors[:8], flush=True)
    assert not errors
    b.close()
