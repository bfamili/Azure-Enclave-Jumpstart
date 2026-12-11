"""Build a dependency-free, private-data-checked GitHub Pages learning site."""

import argparse
from datetime import datetime, timezone
import hashlib
from html import escape
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree


ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
REPO = "https://github.com/bfamili/Azure-Enclave-Jumpstart"


def load_chapters(root=ROOT):
    chapters = []
    for name in ("lab-guide.json", "chapters.json"):
        chapters.extend(json.loads((root / "content" / name).read_text(encoding="utf-8"))["chapters"])
    coverage = json.loads((root / "content" / "deck-coverage.json").read_text(encoding="utf-8"))
    slugs = [chapter["slug"] for chapter in chapters]
    if len(slugs) != len(set(slugs)) or "index" not in slugs:
        raise ValueError("Duplicate chapter or missing index")
    for chapter in chapters:
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", chapter["slug"]):
            raise ValueError("Invalid chapter slug")
        identifiers = [section["id"] for section in chapter["sections"]]
        if len(identifiers) != len(set(identifiers)) or any(not re.fullmatch(r"[a-z0-9-]+", key) for key in identifiers):
            raise ValueError(f"Invalid/duplicate section anchor in {chapter['slug']}")
    entries = coverage["entries"]
    if coverage["slideCount"] != 94 or sorted(entry["slide"] for entry in entries) != list(range(1, 95)):
        raise ValueError("Coverage must contain every supplied slide exactly once")
    rows = []
    for entry in entries:
        if not entry["chapters"] or any(slug not in slugs for slug in entry["chapters"]):
            raise ValueError(f"Unmapped slide: {entry['slide']}")
        links = ", ".join(f'<a href="{escape(slug)}.html">{escape(slug.replace("-", " "))}</a>' for slug in entry["chapters"])
        rows.append(f'<tr><td>{int(entry["slide"])}</td><td>{escape(entry["topic"])}</td>'
                    f'<td>{escape(entry["disposition"])}</td><td>{links}<p>{escape(entry["note"])}</p></td></tr>')
    chapters.append({
        "slug": "content-map", "title": "Where every presentation topic went",
        "description": "Coverage of all 94 supplied slides without publishing the presentation, identifying context or speaker notes.",
        "sections": [{"id": "coverage", "title": "A transparent content map",
                      "html": '<p>Repeated ideas were merged into substantial chapters. Customer-specific context was removed while reusable technical reasoning was retained. '
                      'The original presentation, its images, contact details and private notes are not distributed.</p>'
                      '<div class="table-wrap"><table><thead><tr><th>Slide</th><th>Sanitized topic</th><th>Treatment</th><th>Learning destination</th></tr></thead><tbody>'
                      + "".join(rows) + "</tbody></table></div>"}],
    })
    order = [
        "index", "overview", "qualification", "architecture", "object-model", "lifecycle-cost",
        "network-design", "connectivity", "hybrid-integration", "hybrid-dns", "service-catalog",
        "identity-access", "governance", "build-lab", "operations", "migration-recovery",
        "production-readiness", "remove-lab", "rebuild-lab", "field-notes", "learning-lab", "references", "content-map",
    ]
    return sorted(chapters, key=lambda chapter: order.index(chapter["slug"]) if chapter["slug"] in order else len(order))


def page(chapter, chapters, built_at):
    slug = chapter["slug"]
    menu = "".join(
        f'<a href="{escape(item["slug"])}.html"' + (' aria-current="page"' if item["slug"] == slug else "")
        + f'>{escape(item["title"])}</a>' for item in chapters
    )
    toc = "".join(f'<a href="#{escape(item["id"])}">{escape(item["title"])}</a>' for item in chapter["sections"])
    body = "".join(f'<section id="{escape(item["id"])}"><h2>{escape(item["title"])}</h2>{item["html"]}</section>'
                   for item in chapter["sections"])
    position = next(i for i, item in enumerate(chapters) if item["slug"] == slug)
    neighbors = []
    for index, label in ((position - 1, "Previous"), (position + 1, "Next")):
        if 0 <= index < len(chapters):
            item = chapters[index]
            neighbors.append(f'<a href="{item["slug"]}.html"><span>{label}</span>{escape(item["title"])}</a>')
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="{escape(chapter['description'], quote=True)}">
<title>{escape(chapter['title'])} | Azure Enclave Jumpstart</title>
<link rel="stylesheet" href="styles.css"><script defer src="search-index.js"></script><script defer src="site.js"></script></head>
<body><a class="skip" href="#main">Skip to content</a>
<header class="topbar"><a class="brand" href="index.html"><span class="brand-mark" aria-hidden="true">AE</span><span>Azure Enclave<strong>Jumpstart</strong></span></a>
<nav aria-label="Primary navigation"><a href="index.html">Start</a><a href="build-lab.html">Build a lab</a><a href="remove-lab.html">Tear down</a><a href="field-notes.html">Real lessons</a><a href="{REPO}">GitHub</a></nav></header>
<div class="shell"><aside class="sidebar"><details class="chapter-menu"><summary>Learning chapters</summary><nav aria-label="All chapters">{menu}</nav></details></aside>
<main id="main"><div class="eyebrow">Practical learning / independently maintained</div><h1>{escape(chapter['title'])}</h1>
<p class="lead">{escape(chapter['description'])}</p>
<div class="search"><label for="site-search">Search all chapters</label><input id="site-search" type="search" placeholder="Try DNS, teardown, approvals..." autocomplete="off">
<p id="search-status" aria-live="polite"></p><ul id="search-results" hidden></ul></div>
<div class="notice"><strong>Offline first.</strong> Reading this site creates no Azure resources. Live profiles incur ongoing charges.
Examples are learning/reference code, not production certification. <a href="build-lab.html#tracks">Choose the right learning track</a>.</div>
<nav class="toc" aria-label="On this page">{toc}</nav>{body}
<nav class="chapter-nav" aria-label="Chapter navigation">{''.join(neighbors)}</nav></main></div>
<footer><p>Created by Benyamin. An independent community learning project; not an official Microsoft product website.</p>
<p>Site built <time>{built_at}</time>. Case-study observations have their own dated cutoffs; this is not live Azure monitoring.</p>
<p>No original presentation, customer details, private Azure identifiers, billing records or recovery captures are published.
<a href="references.html">Sources, attribution and limitations</a> &middot; <a href="content-map.html">94-slide topic coverage</a> &middot; <a href="{REPO}/blob/main/LICENSE">MIT license for original material</a>.</p></footer></body></html>"""


class Inspector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids, self.links, self.errors, self.text = set(), [], [], []
        self.h1 = 0
        self.lang = self.viewport = False

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == "h1":
            self.h1 += 1
        if tag == "html":
            self.lang = attrs.get("lang") == "en"
        if tag == "meta" and attrs.get("name") == "viewport":
            self.viewport = True
        if attrs.get("id"):
            if attrs["id"] in self.ids:
                self.errors.append("Duplicate anchor")
            self.ids.add(attrs["id"])
        if tag in ("iframe", "object", "embed") or any(key.startswith("on") for key in attrs):
            self.errors.append("Embedded or executable content is not allowed")
        if tag == "img" and ("alt" not in attrs or urlsplit(attrs.get("src", "")).scheme):
            self.errors.append("Unattributed or remote image")
        for key in ("href", "src"):
            if attrs.get(key):
                self.links.append(attrs[key])

    def handle_data(self, data):
        self.text.append(data)


def validate_site(site=SITE):
    parsed = {}
    for path in site.glob("*.html"):
        inspector = Inspector()
        inspector.feed(path.read_text(encoding="utf-8"))
        if inspector.errors or inspector.h1 != 1 or not inspector.lang or not inspector.viewport:
            raise ValueError(f"Invalid page: {path.name}: {inspector.errors}")
        parsed[path.resolve()] = inspector
    references = 0
    for path, inspector in parsed.items():
        for link in inspector.links:
            uri = urlsplit(link)
            if uri.scheme or uri.netloc:
                if uri.scheme != "https":
                    raise ValueError(f"Unsafe/external URL: {link}")
                continue
            target = (path.parent / unquote(uri.path)).resolve() if uri.path else path
            if not target.is_relative_to(site.resolve()) or not target.exists():
                raise ValueError(f"Broken/escaping local link: {path.name}: {link}")
            if target.suffix == ".svg":
                ElementTree.parse(target)
            if uri.fragment and target in parsed and unquote(uri.fragment) not in parsed[target].ids:
                raise ValueError(f"Broken anchor: {path.name}: {link}")
            references += 1
    return {"pages": len(parsed), "localReferences": references}


def check_public_data(root=ROOT):
    forbidden = re.compile(
        r"\b[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b|"
        r"\bEY\b|\bFSO\b|C:\\Users\\|OneDrive\s*-\s*Microsoft|"
        r"https?://[^/\s\"<>]*(?:sharepoint\.com|visualstudio\.com)|"
        r"-----BEGIN [A-Z ]*PRIVATE KEY-----|"
        r"\b(?:AccountKey|SharedAccessSignature|client_secret)\s*[=:]\s*['\"]?[A-Za-z0-9+/]{12,}",
        re.IGNORECASE,
    )
    checked = 0
    for path in root.rglob("*"):
        relative = path.relative_to(root)
        if any(part in (".git", ".lab", ".cache", ".azure", "__pycache__") for part in relative.parts):
            continue
        if path.is_file():
            if path.suffix.lower() in (".pptx", ".ppt", ".zip", ".pfx", ".pem", ".key"):
                raise ValueError(f"Private/binary source material must not be published: {relative}")
            if path.suffix.lower() not in (".png", ".jpg", ".jpeg", ".gif", ".ico"):
                text = path.read_text(encoding="utf-8")
                if forbidden.search(text):
                    raise ValueError(f"Identifying/private-data pattern in {relative}; inspect locally")
                checked += 1
    return checked


def find_browser():
    for candidate in ("google-chrome", "google-chrome-stable", "chromium", "msedge", "chrome"):
        if path := shutil.which(candidate):
            return path
    for variable in ("PROGRAMFILES(X86)", "PROGRAMFILES"):
        for relative in (Path("Microsoft") / "Edge" / "Application" / "msedge.exe",
                         Path("Google") / "Chrome" / "Application" / "chrome.exe"):
            candidate = Path(os.environ.get(variable, "")) / relative
            if candidate.is_file():
                return str(candidate)
    raise RuntimeError("Browser validation requires installed Edge, Chrome or Chromium")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--render", action="store_true")
    args = parser.parse_args()
    chapters = load_chapters()
    SITE.mkdir(exist_ok=True)
    built_at = datetime.now(timezone.utc).isoformat()
    for name in ("styles.css", "site.js", "learning-map.svg"):
        shutil.copyfile(ROOT / "web" / name, SITE / name)
    search = []
    for chapter in chapters:
        html = page(chapter, chapters, built_at)
        (SITE / f"{chapter['slug']}.html").write_text(html, encoding="utf-8")
        inspector = Inspector()
        inspector.feed(" ".join(section["html"] for section in chapter["sections"]))
        search.append({"title": chapter["title"], "url": chapter["slug"] + ".html",
                       "text": " ".join(inspector.text)})
    (SITE / "search-index.js").write_text("window.SEARCH_INDEX = " + json.dumps(search) + ";\n", encoding="utf-8")
    (SITE / ".nojekyll").write_text("", encoding="utf-8")
    report = {"builtAtUtc": built_at, "azureResourcesCreated": False, "originalPresentationPublished": False}
    if args.check:
        report["links"] = validate_site()
        report["publicFilesChecked"] = check_public_data()
    if args.render:
        browser = find_browser()
        layouts = {}
        for chapter in chapters:
            for width in (1680, 390):
                result = subprocess.run(
                    ["node", str(ROOT / "scripts" / "render_site.cjs"), "--browser", browser,
                     "--url", (SITE / f"{chapter['slug']}.html").as_uri() + "?validate=1",
                     "--width", str(width)], capture_output=True, timeout=90, check=True,
                )
                layout = json.loads(result.stdout)
                if (layout["viewportWidth"] != width or layout["documentWidth"] > width
                        or layout["headingCount"] != 1 or not layout["searchWorks"]):
                    raise ValueError(f"Layout/search failure: {chapter['slug']} at {width}: {layout}")
                layouts[f"{chapter['slug']}:{width}"] = layout
        report["layouts"] = layouts
    report["pageHashes"] = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in SITE.glob("*.html")}
    (SITE / "build-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key not in ("layouts", "pageHashes")}, indent=2))
    if args.render:
        print(f"PASS: {len(layouts)} exact desktop/mobile layout and search checks")


if __name__ == "__main__":
    main()
