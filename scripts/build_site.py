"""Build a dependency-free, private-data-checked GitHub Pages learning site."""

import argparse
from datetime import datetime, timezone
import hashlib
from html import escape
from html.parser import HTMLParser
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
from urllib.parse import parse_qsl, unquote, urlencode, urlsplit, urlunsplit
from xml.etree import ElementTree


ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
REPO = "https://github.com/bfamili/Azure-Enclave-Jumpstart"
PUBLIC_SITE = "https://bfamili.github.io/Azure-Enclave-Jumpstart/"
TOPIC_GROUPS = (
    ("start", "Start & decide", ("index", "overview", "qualification")),
    ("design", "Design & connect", ("architecture", "object-model", "network-design",
                                   "connectivity", "hybrid-integration", "hybrid-dns")),
    ("operate", "Secure & operate", ("identity-access", "governance", "service-catalog",
                                    "operations", "migration-recovery", "production-readiness")),
    ("practise", "Build & practise", ("lifecycle-cost", "build-lab", "learning-lab",
                                     "remove-lab", "rebuild-lab", "field-notes")),
    ("sources", "Sources & coverage", ("references", "content-map")),
)
TOPIC_LABELS = {
    "index": "Start here", "overview": "What is Azure Enclave?", "qualification": "Enclave vs landing zones",
    "architecture": "Architecture", "object-model": "Objects & ownership",
    "lifecycle-cost": "Costs & lifecycle", "network-design": "Network design",
    "connectivity": "Endpoints & connections", "hybrid-integration": "Hybrid integration",
    "hybrid-dns": "DNS", "service-catalog": "Service catalog", "identity-access": "Identity & access",
    "governance": "Governance", "build-lab": "Build a lab", "operations": "Day-2 operations",
    "migration-recovery": "Migration & recovery", "production-readiness": "Production readiness",
    "remove-lab": "Remove a lab", "rebuild-lab": "Rebuild a lab",
    "field-notes": "Field notes & statistics", "learning-lab": "Hands-on exercises",
    "references": "Sources & limits", "content-map": "Topic coverage",
}
THEME_SCRIPT = """<script>
  (() => {
    const param = new URLSearchParams(window.location.search).get("scoutTheme");
    const theme =
      param || (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
    document.documentElement.setAttribute("data-theme", theme);
  })();
  try {
    const requested = new URLSearchParams(window.location.search).get("scoutTheme");
    const saved = localStorage.getItem("enclave-theme");
    if (!requested && ["light", "dark"].includes(saved)) document.documentElement.setAttribute("data-theme", saved);
  } catch {}
  if (!["light", "dark"].includes(document.documentElement.getAttribute("data-theme"))) {
    document.documentElement.setAttribute("data-theme", window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  }
</script>"""


def build_version(built_at):
    return hashlib.sha256(built_at.encode("utf-8")).hexdigest()[:12]


def chapter_url(url, version):
    parts = urlsplit(url)
    public = urlsplit(PUBLIC_SITE)
    if (parts.scheme in ("", "http", "https")
            and (not parts.netloc or parts.netloc.lower() == public.netloc)
            and (parts.path == public.path.rstrip("/") or parts.path.startswith(public.path))):
        relative = parts.path.removeprefix(public.path).lstrip("/")
        if parts.path == public.path.rstrip("/"):
            relative = ""
        parts = parts._replace(scheme="", netloc="", path=relative or "index.html")
    if parts.scheme or parts.netloc or not parts.path.endswith(".html"):
        return url
    query = [(key, value) for key, value in parse_qsl(parts.query, keep_blank_values=True) if key != "v"]
    return urlunsplit(parts._replace(query=urlencode(query + [("v", version)])))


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
    grouped = [slug for _, _, slugs in TOPIC_GROUPS for slug in slugs]
    if len(grouped) != len(set(grouped)) or set(grouped) != {chapter["slug"] for chapter in chapters}:
        raise ValueError("Every chapter must belong to exactly one topic group")
    return sorted(chapters, key=lambda chapter: grouped.index(chapter["slug"]))


def topic_group(slug):
    return next(group for group in TOPIC_GROUPS if slug in group[2])


def topic_catalog(chapters):
    group_slugs = {key: slugs for key, _, slugs in TOPIC_GROUPS}
    paths = (
        ("Understand the essentials", "Learn what Enclave owns, when it fits and how its objects relate.",
         ("overview", "qualification", "architecture", "object-model")),
        ("Design a connected boundary", "Work through ownership, architecture, networking and hybrid DNS.",
         group_slugs["design"]),
        ("Practise without surprises", "Start offline; understand cost, run exercises and plan supported cleanup.",
         group_slugs["practise"]),
    )
    path_cards = "".join(
        f'<a class="path-card" href="{slugs[0]}.html"><span class="eyebrow">{len(slugs)} topics / suggested path</span>'
        f'<h3>{escape(title)}</h3><p>{escape(description)}</p><span class="card-action">Start learning &rarr;</span></a>'
        for title, description, slugs in paths
    )
    filters = '<button type="button" data-topic-filter="all" aria-pressed="true">All topics</button>' + "".join(
        f'<button type="button" data-topic-filter="{key}" aria-pressed="false">{escape(label)}</button>'
        for key, label, _ in TOPIC_GROUPS
    )
    cards = []
    for chapter in chapters:
        slug = chapter["slug"]
        key, label, _ = topic_group(slug)
        searchable = escape(f'{TOPIC_LABELS[slug]} {chapter["title"]} {chapter["description"]} {label}'.lower(), quote=True)
        cards.append(f'<a class="topic-card" href="{slug}.html" data-topic-group="{key}" data-topic-search="{searchable}">'
                     f'<span class="card-group">{escape(label)}</span><h3>{escape(TOPIC_LABELS[slug])}</h3>'
                     f'<p>{escape(chapter["description"])}</p><span class="card-action">{len(chapter["sections"])} sections &rarr;</span></a>')
    return (
        '<section class="learning-paths" aria-labelledby="paths-title"><div class="section-heading">'
        '<div><span class="eyebrow">Choose a direction</span><h2 id="paths-title">A useful place to begin</h2></div>'
        '<p>Follow a suggested path or jump straight to a topic below.</p></div>'
        f'<div class="path-grid">{path_cards}</div></section>'
        '<section id="browse-topics" aria-labelledby="browse-title"><div class="section-heading">'
        '<div><span class="eyebrow">Your topic library</span><h2 id="browse-title">Find your next topic</h2></div>'
        '<p>Concepts, design decisions, hands-on guidance and real lessons in one place.</p></div>'
        '<div class="catalog-controls"><label for="topic-filter">Filter topics by title or description</label>'
        '<input id="topic-filter" type="search" placeholder="Try DNS, costs or recovery..." autocomplete="off">'
        f'<div class="topic-filters" aria-label="Topic groups">{filters}</div></div>'
        f'<p id="topic-count" class="result-count" aria-live="polite">{len(chapters)} topics</p>'
        f'<div class="topic-grid">{"".join(cards)}</div><div id="topic-empty" class="empty-state" hidden>'
        '<h3>No topics match those filters</h3><p>Try a broader term or search all lesson text above.</p>'
        '<button type="button" id="clear-topics">Clear filters</button></div></section>'
    )


def page(chapter, chapters, built_at):
    slug = chapter["slug"]
    key, group_label, _ = topic_group(slug)
    menu = ""
    for group_key, label, slugs in TOPIC_GROUPS:
        links = "".join(f'<a href="{item}.html"' + (' aria-current="page"' if item == slug else "")
                        + f'>{escape(TOPIC_LABELS[item])}</a>' for item in slugs)
        menu += (f'<details class="nav-group"{" open" if group_key == key else ""}>'
                 f'<summary>{escape(label)} <span>{len(slugs)}</span></summary>{links}</details>')
    toc = "".join(f'<a href="#{escape(item["id"])}">{escape(item["title"])}</a>' for item in chapter["sections"])
    body = "".join(f'<section id="{escape(item["id"])}"><h2>{escape(item["title"])}</h2>{item["html"]}</section>'
                   for item in chapter["sections"])
    text = Inspector()
    text.feed(body)
    reading_minutes = max(1, math.ceil(len(" ".join(text.text).split()) / 200))
    position = next(i for i, item in enumerate(chapters) if item["slug"] == slug)
    neighbors = []
    for index, label in ((position - 1, "Previous"), (position + 1, "Next")):
        if 0 <= index < len(chapters):
            item = chapters[index]
            neighbors.append(f'<a class="{label.lower()}" href="{item["slug"]}.html"><span>{label} topic</span>'
                             f'<strong>{escape(TOPIC_LABELS[item["slug"]])}</strong></a>')
    catalog = topic_catalog(chapters) if slug == "index" else ""
    hero_actions = ('<div class="hero-actions"><a href="overview.html">Start with the essentials &rarr;</a>'
                    '<a href="qualification.html#alz-comparison">Enclave vs landing zones</a>'
                    '<a href="#browse-topics">Explore all topics</a></div>') if catalog else ""
    outline = (f'<aside class="outline"><div class="outline-inner"><p class="eyebrow">On this page</p>'
               f'<nav class="toc" aria-label="On this page">{toc}</nav>'
               '<label class="progress-label" for="reading-progress">Reading progress</label>'
               '<progress id="reading-progress" max="100" value="0">0%</progress>'
               '<a class="outline-back" href="#main">Back to top &uarr;</a></div></aside>') if slug != "index" else ""
    theme_css = (ROOT / "web" / "theme.css").read_text(encoding="utf-8")
    asset_version = build_version(built_at)
    html = f"""<!doctype html>
<html lang="en" data-site-version="{asset_version}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="{escape(chapter['description'], quote=True)}">
<title>{escape(chapter['title'])} | Azure Enclave Jumpstart</title>
<link rel="canonical" href="{PUBLIC_SITE}{slug}.html">
{THEME_SCRIPT}<style>{theme_css}</style>
<link rel="stylesheet" href="styles.css?v={asset_version}"><script defer src="search-index.js?v={asset_version}"></script><script defer src="site.js?v={asset_version}"></script></head>
<body><a class="skip" href="#main">Skip to content</a>
<header class="topbar"><a class="brand" href="index.html"><span class="brand-mark" aria-hidden="true">AE</span><span>Azure Enclave<strong>Jumpstart</strong></span></a>
<div class="search" role="search" aria-label="Course search"><label class="sr-only" for="site-search">Search all topics and lesson text</label>
<div class="search-field"><input id="site-search" type="search" placeholder="Search topics and lesson text..." autocomplete="off" aria-controls="search-results" aria-expanded="false"><kbd aria-hidden="true">Ctrl K</kbd></div>
<p id="search-status" class="sr-only" aria-live="polite"></p><div id="search-panel" hidden><p id="search-summary"></p><ul id="search-results"></ul><p class="search-hint">Local search only. Arrow keys to browse; Escape to close.</p></div></div>
<nav aria-label="Primary navigation"><a href="index.html#browse-topics">Explore</a><a href="learning-lab.html">Exercises</a><a href="{REPO}">GitHub</a></nav>
<button id="theme-toggle" type="button" aria-label="Switch color theme" hidden>Theme</button></header>
<div class="shell"><aside class="sidebar"><details class="chapter-menu" open><summary>Browse {len(chapters)} topics</summary><nav aria-label="All chapters">{menu}</nav></details>
<p class="sidebar-note">An independent, offline-first learning guide. No sign-in or Azure resources needed to read.</p></aside>
<main id="main" class="{"home" if slug == "index" else "lesson"}"><nav class="breadcrumbs" aria-label="Breadcrumb"><a href="index.html">Learning</a><span aria-hidden="true">/</span><a href="index.html?group={key}#browse-topics">{escape(group_label)}</a></nav>
<header class="chapter-header"><div class="eyebrow">{"Your learning workspace" if slug == "index" else f"Topic {position + 1:02d} / {len(chapters)}"} <span class="read-time">&middot; {reading_minutes} min read{" below" if catalog else ""}</span></div>
<h1>{escape(chapter['title'])}</h1><p class="lead">{escape(chapter['description'])}</p>{hero_actions}</header>
{catalog}<details class="mobile-toc"><summary>In this topic &middot; {len(chapter["sections"])} sections</summary><nav class="toc" aria-label="Topic sections">{toc}</nav></details>
<article class="lesson-content" aria-label="Lesson content">{body}</article>
<nav class="chapter-nav" aria-label="Chapter navigation">{''.join(neighbors)}</nav></main>{outline}</div>
<footer><p>Created by Benyamin. An independent community learning project; not an official Microsoft product website.</p>
<p>Site built <time>{built_at}</time>. Case-study observations have their own dated cutoffs; this is not live Azure monitoring.</p>
<p>No original presentation, customer details, private Azure identifiers, billing records or recovery captures are published.
<a href="references.html">Sources, attribution and limitations</a> &middot; <a href="content-map.html">94-slide topic coverage</a> &middot; <a href="{REPO}">Source on GitHub</a> &middot; <a href="{REPO}/blob/main/LICENSE">MIT license for original material</a>.</p></footer></body></html>"""
    return version_page_links(html, asset_version)


class Inspector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids, self.links, self.anchors, self.errors, self.text = set(), [], [], [], []
        self.h1 = 0
        self.lang = self.viewport = False
        self.site_version = None

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == "h1":
            self.h1 += 1
        if tag == "html":
            self.lang = attrs.get("lang") == "en"
            self.site_version = attrs.get("data-site-version")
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
        if tag == "a" and attrs.get("href"):
            self.anchors.append(attrs["href"])
        for key in ("href", "src"):
            if attrs.get(key):
                self.links.append(attrs[key])

    def handle_data(self, data):
        self.text.append(data)


class DocumentLinks(HTMLParser):
    def __init__(self, html, version):
        super().__init__()
        self.version, self.edits = version, []
        self.offsets = [0]
        for line in html.split("\n"):
            self.offsets.append(self.offsets[-1] + len(line) + 1)

    def handle_starttag(self, tag, attributes):
        if tag != "a":
            return
        href = dict(attributes).get("href")
        if not href or chapter_url(href, self.version) == href:
            return
        rendered = []
        for key, value in attributes:
            if key == "href":
                value = chapter_url(value, self.version)
            rendered.append(key if value is None else f'{key}="{escape(value, quote=True)}"')
        line, column = self.getpos()
        start = self.offsets[line - 1] + column
        self.edits.append((start, start + len(self.get_starttag_text()), "<a " + " ".join(rendered) + ">"))


def version_page_links(html, version):
    parser = DocumentLinks(html, version)
    parser.feed(html)
    for start, end, replacement in reversed(parser.edits):
        html = html[:start] + replacement + html[end:]
    return html


def build_search_index(chapters, version):
    entries = []
    for chapter in chapters:
        for section in chapter["sections"]:
            inspector = Inspector()
            inspector.feed(section["html"])
            entries.append({
                "title": section["title"], "chapter": chapter["title"],
                "group": topic_group(chapter["slug"])[1],
                "url": chapter_url(f'{chapter["slug"]}.html#{section["id"]}', version),
                "text": re.sub(r"\s+", " ", " ".join(inspector.text)).strip(),
            })
    return entries


def validate_site(site=SITE, version=None):
    parsed = {}
    for path in site.glob("*.html"):
        inspector = Inspector()
        inspector.feed(path.read_text(encoding="utf-8"))
        if inspector.errors or inspector.h1 != 1 or not inspector.lang or not inspector.viewport:
            raise ValueError(f"Invalid page: {path.name}: {inspector.errors}")
        if version:
            if inspector.site_version != version or "theme-toggle" not in inspector.ids:
                raise ValueError(f"Legacy/mixed page shell: {path.name}")
            if any(chapter_url(link, version) != link for link in inspector.anchors):
                raise ValueError(f"Unversioned chapter link: {path.name}")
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
    version = build_version(built_at)
    for name in ("styles.css", "site.js", "learning-map.svg",
                 "community-enclave-walkthrough.svg", "community-enclave-walkthrough.excalidraw"):
        shutil.copyfile(ROOT / "web" / name, SITE / name)
    for chapter in chapters:
        html = page(chapter, chapters, built_at)
        (SITE / f"{chapter['slug']}.html").write_text(html, encoding="utf-8")
    search = build_search_index(chapters, version)
    (SITE / "search-index.js").write_text("window.SEARCH_INDEX = " + json.dumps(search) + ";\n", encoding="utf-8")
    (SITE / ".nojekyll").write_text("", encoding="utf-8")
    report = {"builtAtUtc": built_at, "azureResourcesCreated": False, "originalPresentationPublished": False,
              "siteVersion": version, "topicGroups": len(TOPIC_GROUPS), "searchSections": len(search)}
    if args.check:
        report["links"] = validate_site(version=version)
        report["publicFilesChecked"] = check_public_data()
    if args.render:
        browser = find_browser()
        layouts = {}
        cases = [(chapter["slug"], width, False) for chapter in chapters for width in (1680, 390)]
        cases.append(("network-design", 390, True))
        for slug, width, cached in cases:
            result = subprocess.run(
                ["node", str(ROOT / "scripts" / "render_site.cjs"), "--browser", browser,
                 "--url", (SITE / f"{slug}.html").as_uri() + "?validate=1",
                 "--width", str(width)] + (["--stale-page", "architecture.html"] if cached else []),
                capture_output=True, timeout=90, check=True,
            )
            layout = json.loads(result.stdout)
            if (layout["viewportWidth"] != width or layout["documentWidth"] > width
                    or layout["headingCount"] != 1
                    or not all(layout[key] for key in ("searchWorks", "keyboardWorks", "themeWorks",
                                                       "navigationWorks", "documentLinksCurrent", "crossPageWorks",
                                                       "topicFilterWorks", "outlineWorks", "printWorks"))
                    or (cached and not layout.get("cachedLegacyPrimed"))):
                raise ValueError(f"Learning UX failure: {slug} at {width}: {layout}")
            layouts[f"{slug}:{width}{':cached-legacy' if cached else ''}"] = layout
        report["layouts"] = layouts
    report["pageHashes"] = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in SITE.glob("*.html")}
    (SITE / "build-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key not in ("layouts", "pageHashes")}, indent=2))
    if args.render:
        print(f"PASS: {len(layouts)} desktop/mobile learning UX checks, including both themes and keyboard search")


if __name__ == "__main__":
    main()
