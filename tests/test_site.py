import importlib.util
import json
from pathlib import Path
import tempfile
import unittest


spec = importlib.util.spec_from_file_location("site_builder", Path(__file__).resolve().parents[1] / "scripts" / "build_site.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class SiteTests(unittest.TestCase):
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

    def test_complete_coverage_checks_unknown_chapter_mapping(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            content = root / "content"
            content.mkdir()
            (content / "lab-guide.json").write_text(json.dumps({"chapters": [
                {"slug": "index", "sections": []}
            ]}), encoding="utf-8")
            (content / "chapters.json").write_text('{"chapters":[]}', encoding="utf-8")
            entries = [{"slide": number, "chapters": ["missing"]} for number in range(1, 95)]
            (content / "deck-coverage.json").write_text(json.dumps({"slideCount": 94, "entries": entries}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Unmapped"):
                module.load_chapters(root)


if __name__ == "__main__":
    unittest.main()
