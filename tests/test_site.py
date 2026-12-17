import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from urllib.parse import parse_qs, urlsplit


spec = importlib.util.spec_from_file_location("site_builder", Path(__file__).resolve().parents[1] / "scripts" / "build_site.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class SiteTests(unittest.TestCase):
    def test_topic_groups_cover_every_chapter_once_and_preserve_destinations(self):
        chapters = module.load_chapters()
        grouped = [slug for _, _, slugs in module.TOPIC_GROUPS for slug in slugs]
        self.assertCountEqual(grouped, [chapter["slug"] for chapter in chapters])
        self.assertEqual(len(grouped), len(set(grouped)))
        self.assertEqual([chapter["slug"] for chapter in chapters], grouped)
        home = module.page(chapters[0], chapters, "test")
        self.assertEqual(home.count('class="topic-card"'), len(chapters))
        for chapter in chapters:
            html = module.page(chapter, chapters, "test")
            self.assertIn(f'href="{chapter["slug"]}.html?v={module.build_version("test")}" aria-current="page"', html)
            inspector = module.Inspector()
            inspector.feed(html)
            self.assertEqual(inspector.site_version, module.build_version("test"))
            for link in inspector.anchors:
                uri = urlsplit(link)
                if not uri.scheme and uri.path.endswith(".html"):
                    self.assertEqual(parse_qs(uri.query)["v"], [inspector.site_version])
            for section in chapter["sections"]:
                self.assertIn(f'id="{section["id"]}"', html)
        self.assertLess(home.index('get("scoutTheme")'), home.index('src="site.js?'))
        self.assertIn('html[data-theme="dark"]', home)

    def test_search_indexes_section_headings_and_text_with_existing_deep_links(self):
        chapters = module.load_chapters()
        entries = module.build_search_index(chapters, "current")
        expected = [(chapter, section) for chapter in chapters for section in chapter["sections"]]
        self.assertEqual(len(entries), len(expected))
        for entry, (chapter, section) in zip(entries, expected):
            self.assertEqual(entry["url"], f'{chapter["slug"]}.html?v=current#{section["id"]}')
            self.assertEqual(entry["title"], section["title"])
            self.assertEqual(entry["chapter"], chapter["title"])
            self.assertTrue(entry["group"])
        self.assertTrue(any("TAUserDoesNotHavePermissions" in entry["text"] for entry in entries))

    def test_document_urls_preserve_filters_fragments_and_external_sources(self):
        examples = (
            ("architecture.html#design", "architecture.html?v=current#design"),
            ("index.html?group=design&v=old&scoutTheme=dark#browse-topics",
             "index.html?group=design&scoutTheme=dark&v=current#browse-topics"),
            ("index.html?tag=a&tag=b&empty=", "index.html?tag=a&tag=b&empty=&v=current"),
            (module.PUBLIC_SITE + "architecture.html#design", "architecture.html?v=current#design"),
            ("/Azure-Enclave-Jumpstart/architecture.html", "architecture.html?v=current"),
            (module.PUBLIC_SITE.rstrip("/") + "?group=design", "index.html?group=design&v=current"),
            ("#design", "#design"),
            ("learning-map.svg", "learning-map.svg"),
            ("https://learn.microsoft.com/example.html#source", "https://learn.microsoft.com/example.html#source"),
            ("https://bfamili.github.io/another-project/index.html", "https://bfamili.github.io/another-project/index.html"),
        )
        for original, expected in examples:
            with self.subTest(url=original):
                self.assertEqual(module.chapter_url(original, "current"), expected)

    def test_link_rewriting_preserves_lesson_text_code_and_attributes(self):
        source = """<!doctype html>\r
<script>const example = '<a href="architecture.html">';</script>
<!-- <a href="architecture.html">Old example</a> -->
<section id="keep"><p>Community &amp; Enclave</p>
<a title='Design > examples' href='architecture.html?group=design&amp;v=old#drawing'>Read &amp; learn</a>
<code>&lt;a href="architecture.html"&gt;</code><a href="#keep">Stay here</a></section>"""
        updated = module.version_page_links(source, "current")
        before, after = module.Inspector(), module.Inspector()
        before.feed(source)
        after.feed(updated)
        self.assertEqual(before.text, after.text)
        self.assertEqual(before.ids, after.ids)
        self.assertIn('<script>const example = \'<a href="architecture.html">\';</script>', updated)
        self.assertIn('<!-- <a href="architecture.html">Old example</a> -->', updated)
        self.assertIn('title="Design &gt; examples"', updated)
        self.assertIn("architecture.html?group=design&v=current#drawing", after.anchors)
        self.assertEqual(updated, module.version_page_links(updated, "current"))

    def test_current_build_rejects_mixed_shells_and_unversioned_links(self):
        chapters = module.load_chapters()
        html = module.page(chapters[0], chapters, "test")
        version = module.build_version("test")
        cases = (
            (html.replace(f'data-site-version="{version}"', 'data-site-version="old"'), "Legacy/mixed"),
            (html.replace(f"architecture.html?v={version}", "architecture.html", 1), "Unversioned chapter"),
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for invalid, message in cases:
                with self.subTest(message=message):
                    (root / "index.html").write_text(invalid, encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, message):
                        module.validate_site(root, version=version)

    def test_broken_anchor_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "index.html").write_text(
                '<html lang="en"><meta name="viewport"><h1>Title</h1><a href="#missing">Link</a></html>', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Broken anchor"):
                module.validate_site(root)

    def test_file_escape_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "site"
            root.mkdir()
            (root.parent / "private.txt").write_text("private", encoding="utf-8")
            (root / "index.html").write_text(
                '<html lang="en"><meta name="viewport"><h1>Title</h1><a href="../private.txt">Link</a></html>', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "escaping"):
                module.validate_site(root)

    def test_private_guid_is_rejected_but_ignored_runtime_state_is_not_published(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            sensitive = "-".join(("12345678", "1234", "1234", "1234", "123456789012"))
            (root / "content.json").write_text(json.dumps({"id": sensitive}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "private-data"):
                module.check_public_data(root)
            (root / "content.json").unlink()
            (root / ".lab").mkdir()
            (root / ".lab" / "runtime.json").write_text(json.dumps({"id": sensitive}), encoding="utf-8")
            self.assertEqual(module.check_public_data(root), 0)

    def test_presentation_is_never_an_allowed_public_artifact(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "source.pptx").write_bytes(b"not-a-real-presentation")
            with self.assertRaisesRegex(ValueError, "must not be published"):
                module.check_public_data(root)

    def test_portal_walkthrough_resolves_annotated_views_without_duplicating_search_text(self):
        chapters = module.load_chapters()
        portal = next(chapter for chapter in chapters if chapter["slug"] == "portal-tour")
        html = module.page(portal, chapters, "test")
        self.assertIn('id="members"', html)
        self.assertIn("A row answers a relationship question.", html)
        self.assertIn("Settings describe intended destinations.", html)
        inspector = module.Inspector()
        inspector.feed(html)
        shots = {link for link in inspector.links if link.startswith("portal/")}
        self.assertEqual(shots, {f"portal/{name}" for name in module.PORTAL_IMAGES})
        entries = module.build_search_index(chapters, "test")
        matches = [entry["url"] for entry in entries if "A row answers a relationship question." in entry["text"]]
        self.assertEqual(matches, ["object-model.html?v=test#portal-enclave-membership"])

    def test_workshop_agenda_follows_the_same_route_as_the_lesson_links(self):
        sections = {f'{chapter["slug"]}.html#{section["id"]}': section["html"]
                    for chapter in module.load_chapters() for section in chapter["sections"]}
        stops = {url for url, html in sections.items() if 'class="workshop-next"' in html}
        agenda = module.Inspector()
        agenda.feed(sections["learning-lab.html#workshop-plan"])
        route = [link for link in agenda.anchors if link in stops]
        self.assertTrue(route)
        self.assertCountEqual(route, stops)
        for current, destination in zip(route, route[1:] + ["learning-lab.html#capstone"]):
            with self.subTest(stop=current):
                inspector = module.Inspector()
                inspector.feed(sections[current])
                self.assertEqual(inspector.anchors[-1], destination)

    def test_portal_walkthrough_rejects_a_reference_to_a_non_illustrated_section(self):
        with tempfile.TemporaryDirectory() as directory:
            chapters = Path(directory) / "content" / "chapters"
            chapters.mkdir(parents=True)
            (chapters / "index.json").write_text(json.dumps(
                {"slug": "index", "sections": [
                    {"id": "intro", "html": "<p>Lesson without a diagram.</p>"},
                    {"id": "tour", "html": "<p>Portal tour.</p>", "visual": "index#intro"},
                ]}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Unknown Portal illustration: index#intro"):
                module.load_chapters(Path(directory))

    def test_chapter_files_must_be_named_after_their_slug(self):
        with tempfile.TemporaryDirectory() as directory:
            chapters = Path(directory) / "content" / "chapters"
            chapters.mkdir(parents=True)
            (chapters / "renamed.json").write_text(json.dumps({"slug": "index", "sections": []}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "renamed.json must be named after its slug"):
                module.load_chapters(Path(directory))

    def test_learn_references_must_be_complete_microsoft_learn_links(self):
        def attempt(reference):
            with tempfile.TemporaryDirectory() as directory:
                chapters = Path(directory) / "content" / "chapters"
                chapters.mkdir(parents=True)
                (chapters / "index.json").write_text(json.dumps(
                    {"slug": "index", "sections": [], "learn": [reference]}), encoding="utf-8")
                module.load_chapters(Path(directory))

        valid = {"title": "Overview", "url": "https://learn.microsoft.com/en-us/azure/enclave/", "note": "Start here."}
        for broken in (dict(valid, url="https://example.com/enclave"), dict(valid, url="http://learn.microsoft.com/x"),
                       dict(valid, note=""), {"title": "Overview", "url": valid["url"]}):
            with self.assertRaisesRegex(ValueError, "Invalid Microsoft Learn reference in index"):
                attempt(broken)
        with self.assertRaisesRegex(ValueError, "exactly one topic group"):
            attempt(valid)

    def test_plain_english_opener_and_learn_links_render_on_lesson_pages_but_not_search_or_home(self):
        chapters = module.load_chapters()
        extras = {"plain": "<p>Short summary for newcomers.</p>",
                  "learn": [{"title": "What is Azure Enclave?", "note": "Official overview.",
                             "url": "https://learn.microsoft.com/en-us/azure/enclave/what-azure-enclave"}]}
        lesson = dict(next(chapter for chapter in chapters if chapter["slug"] == "overview"), **extras)
        html = module.page(lesson, chapters, "test")
        self.assertIn('<div class="plain-english"><strong>In plain English</strong><p>Short summary for newcomers.</p></div>', html)
        self.assertIn('<h2>Go deeper on Microsoft Learn</h2>', html)
        self.assertIn('href="https://learn.microsoft.com/en-us/azure/enclave/what-azure-enclave">What is Azure Enclave?</a>'
                      '<span>Official overview.</span>', html)
        self.assertLess(html.index('class="plain-english"'), html.index('<article class="lesson-content"'))
        self.assertGreater(html.index('class="learn-more"'), html.index('</article>'))
        self.assertFalse(any("Short summary" in entry["text"] for entry in module.build_search_index([lesson], "test")))
        home = module.page(dict(chapters[0], **extras), chapters, "test")
        self.assertNotIn('class="plain-english"', home)
        self.assertNotIn('class="learn-more"', home)

    def test_every_lesson_has_a_plain_english_opener_and_official_references(self):
        for chapter in module.load_chapters():
            if chapter["slug"] == "index":
                continue
            with self.subTest(chapter=chapter["slug"]):
                self.assertTrue(chapter.get("plain", "").strip(), "missing plain-English opener")
                self.assertGreaterEqual(len(chapter.get("learn", [])), 2, "needs at least two Microsoft Learn references")


if __name__ == "__main__":
    unittest.main()
