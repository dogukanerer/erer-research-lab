"""Package only rendered pages and the audited NextMove archive."""

import base64
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import supply
from feed import check, encode, production
from lab import ROOT, atomic, study

OUT = Path("_site")
ARCHIVE = Path("archive/nextmove")
FORBIDDEN = (b"defillama", b"api.llama.fi", b"llama.fi", b"coingecko", b"glassnode")


def git(*args):
    return subprocess.check_output(["git", *args])


def package(refresh=False, force=False):
    study()
    latest = check(json.loads((ROOT / "latest.json").read_bytes()))
    subprocess.run(["quarto", "render"], check=True)
    commit = git("rev-parse", "HEAD").decode().strip()
    (OUT / "data/latest.json").write_bytes(encode(dict(latest, release=commit)))
    # Chrome can cancel a separate icon request when a document is replaced.
    icon = base64.b64encode((OUT / "mark.svg").read_bytes()).decode("ascii")
    for page in OUT.glob("*.html"):
        html = page.read_text()

        def link(label, path, page=page):
            active = " active" if page.name == path else ""
            return f'<a class="nav-link{active}" href="{path}">{label}</a>'

        nav = "".join(
            link(*a)
            for a in [
                ("Overview", "index.html"),
                ("Explore", "index.html#explorer"),
                ("Research", "research.html"),
                ("Projects", "projects.html"),
            ]
        )
        foot = link("Notes & methods", "notes.html") + link("About", "about.html")
        top = f"""<header class="imprint"><div class="navbar-container"><a class="wordmark" href="index.html">Erer Research Lab</a><span>Independent research publication</span><div id="tools"><button id="find" aria-label="Search commands">Search</button><button id="theme">Dark</button></div></div><nav aria-label="Publication">{nav}</nav></header>"""
        html = re.sub(
            r'<header id="quarto-header".*?</header>',
            lambda _, top=top: top,
            html,
            count=1,
            flags=re.DOTALL,
        )
        html = html.replace(
            "</main>",
            f'<footer>{foot}<a href="notes.html#dictionary">Metric dictionary</a></footer></main>',
        )
        html = re.sub(
            r'<script src="site_libs/quarto-nav/[^"]+"[^>]*></script>', "", html
        )
        if page.name == "index.html":
            # Native explorer controls need no Quarto widgets.
            html = re.sub(r'<script src="site_libs/[^"]+"[^>]*></script>', "", html)
            html = re.sub(
                r'<script (?:id="quarto-html-after-body" )?type="application/javascript">.*?</script>',
                "",
                html,
                flags=re.DOTALL,
            )

        if html.count('href="./mark.svg" rel="icon"') != 1:
            raise ValueError("Favicon missing")
        page.write_text(
            html.replace(
                'href="./mark.svg" rel="icon"',
                f'href="data:image/svg+xml;base64,{icon}" rel="icon"',
            )
        )
    home = OUT / "index.html"
    home.write_text(
        home.read_text().replace(
            "</head>", f'<meta name="lab-release" content="{commit}"></head>'
        )
    )
    home.write_text(
        home.read_text().replace(
            '<link href="site_libs/bootstrap/bootstrap-icons.css" rel="stylesheet">', ""
        )
    )
    (OUT / "reproduce.py").write_text(
        Path("reference.py").read_text()
        + "\n"
        + Path("offline.py").read_text().replace("from reference import derive", "")
    )
    fingerprint = hashlib.sha256((OUT / "reproduce.py").read_bytes()).hexdigest()
    home.write_text(
        home.read_text().replace(
            "</head>", f'<meta name="reference" content="{fingerprint}"></head>'
        )
    )
    extra = supply.snapshot(refresh, force=force)
    if extra is not None:
        print("Ethereum supply", extra["outcome"], extra["end"])
        (OUT / "data/supply.json").write_bytes(encode(dict(extra, release=commit)))
    else:
        home.write_text(
            home.read_text().replace('id="supplyTab"', 'id="supplyTab" hidden')
        )
    baseline = json.loads(Path("nextmove-hashes.json").read_bytes())
    if len(baseline) != 29:
        raise ValueError("NextMove baseline size")
    legacy = set()
    for name, expected in sorted(baseline.items()):
        if not name.startswith("nextmove/") or ".." in name.split("/"):
            raise ValueError(name)
        src = ARCHIVE / name.removeprefix("nextmove/")
        if src.is_symlink() or not src.is_file():
            raise ValueError(name)
        body = src.read_bytes()
        if hashlib.sha256(body).hexdigest() != expected:
            raise ValueError("NextMove changed")
        dest = OUT / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(body)
        legacy.add(name)
    manifest = {}
    allowed = {
        "index.html",
        "projects.html",
        "research.html",
        "about.html",
        "notes.html",
        "styles.css",
        "explorer.js",
        "registry.mjs",
        "state.mjs",
        "desk.mjs",
        "period.mjs",
        "pack.mjs",
        "reproduce.py",
        "stats.mjs",
        "plot.mjs",
        "events.mjs",
        "supply.mjs",
        "site.js",
        "mark.svg",
        "search.json",
        "data/latest.json",
        "data/study.json",
    }
    if extra is not None:
        allowed.add("data/supply.json")
    for p in sorted(OUT.rglob("*")):
        if p.is_symlink():
            raise ValueError("Symlink")
        if not p.is_file():
            continue
        name = p.relative_to(OUT).as_posix()
        if name not in allowed | legacy and not re.fullmatch(
            r"site_libs/(?:bootstrap/(?:bootstrap-[a-f0-9]{32}\.min\.css|bootstrap-icons\.(?:woff|css)|bootstrap\.min\.js)|"
            r"clipboard/clipboard\.min\.js|quarto-nav/(?:headroom\.min|quarto-nav)\.js|"
            r"quarto-html/(?:popper\.min\.js|quarto-syntax-highlighting-[a-f0-9]{32}\.css|quarto\.js|"
            r"scrollable-regions/scrollable-regions\.js|tabsets/tabsets\.js|tippy\.css|tippy\.umd\.min\.js))",
            name,
        ):
            raise ValueError(name)
        body = p.read_bytes()
        if p.suffix == ".css" and b"fonts.googleapis.com" in body:
            body = body.replace(
                b'@import"https://fonts.googleapis.com/css2?family=Source+Sans+Pro:wght@300;400;700&display=swap";',
                b"",
            )
            if b"fonts.googleapis.com" in body:
                raise ValueError("External font import")
            p.write_bytes(body)
        low = body.lower()
        if any(term in low for term in FORBIDDEN):
            raise ValueError(name)
        manifest[name] = hashlib.sha256(body).hexdigest()
    if not allowed | legacy <= manifest.keys():
        raise ValueError("Incomplete site")
    if {name: manifest[name] for name in legacy} != baseline:
        raise ValueError("NextMove changed")
    if (
        manifest["data/study.json"]
        != hashlib.sha256((ROOT / "study.json").read_bytes()).hexdigest()
    ):
        raise ValueError("Study changed")
    atomic(
        OUT / "release.json",
        {"commit": git("rev-parse", "HEAD").decode().strip(), "files": manifest},
    )
    for name, digest in json.loads((OUT / "release.json").read_bytes())[
        "files"
    ].items():
        if hashlib.sha256((OUT / name).read_bytes()).hexdigest() != digest:
            raise ValueError("Manifest mismatch")
    print(
        "Manifest",
        hashlib.sha256((OUT / "release.json").read_bytes()).hexdigest(),
        len(manifest),
        "files",
    )


if __name__ == "__main__":
    refresh = "refresh" in sys.argv
    force = "--force" in sys.argv
    if refresh:
        production(force=force)
    package(refresh=refresh, force=force)
