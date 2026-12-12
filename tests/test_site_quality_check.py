import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import site_quality_check as sq  # noqa: E402
import public_pages as pp  # noqa: E402


class PathExistsTests(unittest.TestCase):
    def test_directory_only_path_is_not_treated_as_valid_page(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "events").mkdir()

            self.assertFalse(sq.path_exists(base / "events"))

    def test_html_file_without_extension_is_resolved(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "about.html").write_text("<html></html>", encoding="utf-8")

            self.assertTrue(sq.path_exists(base / "about"))


class DraftTests(unittest.TestCase):
    def test_deployment_excludes_working_material(self):
        self.assertFalse((ROOT / ".nojekyll").exists())
        config = (ROOT / "_config.yml").read_text(encoding="utf-8")
        exclusions = config.split("exclude:\n", 1)[1].splitlines()
        for path in ("test-pages", "test-pages.html", "welcome", "templates", "marketing",
                     "review-images", "slides/membership-meeting-template", "data/leadership-email-drafts.json"):
            self.assertIn(f"  - {path}", exclusions)

    def test_existing_draft_is_not_a_valid_public_link(self):
        with TemporaryDirectory() as tmp, patch.object(sq, "ROOT", Path(tmp)):
            draft = sq.ROOT / "test-pages" / "story.html"
            draft.parent.mkdir()
            draft.write_text("<title>Story (Draft)</title>", encoding="utf-8")
            page = sq.ROOT / "index.html"
            page.write_text('<a href="/test-pages/story">Story</a>', encoding="utf-8")
            self.assertEqual(len(sq.check_html_links([page])), 1)
            self.assertEqual(sq.find_placeholder_issues([draft], strict=True)[0].level, "ERROR")

    def test_review_records_do_not_belong_in_public_json(self):
        with TemporaryDirectory() as tmp, patch.object(sq, "ROOT", Path(tmp)):
            news = sq.ROOT / "news" / "news.json"
            news.parent.mkdir()
            story = dict.fromkeys(sq.REQUIRED_NEWS_FIELDS, "Example")
            story["publishedAt"] = "2025-05-01"
            news.write_text(json.dumps([dict(story, status=s) for s in ("published", "review", "draft")]))
            self.assertEqual([issue.source for issue in sq.check_news_json()], ["news/news.json[1]", "news/news.json[2]"])


class HtmlLinkTests(unittest.TestCase):
    def test_sms_contacts_are_not_treated_as_local_file_paths(self):
        with TemporaryDirectory() as tmp:
            page = Path(tmp) / "support.html"
            page.write_text('<a href="sms:898211">Text 211</a>', encoding="utf-8")
            original_root = sq.ROOT
            try:
                sq.ROOT = Path(tmp)
                self.assertEqual(sq.check_html_links([page]), [])
            finally:
                sq.ROOT = original_root

    def test_flags_active_hash_only_links_but_not_commented_markup(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            page = root / "example.html"
            page.write_text(
                '<a href="#">Broken</a><!-- <a href="#">Ignored</a> -->',
                encoding="utf-8",
            )
            original_root = sq.ROOT
            try:
                sq.ROOT = root
                issues = sq.check_html_links([page])
            finally:
                sq.ROOT = original_root

            self.assertEqual(len(issues), 1)
            self.assertIn("placeholder link", issues[0].message)


class PublicPageDiscoveryTests(unittest.TestCase):
    def test_discovers_nested_public_sections_and_excludes_drafts(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "index.html").write_text('<link rel="canonical" href="https://www.local083.org/">', encoding="utf-8")
            (root / "action").mkdir()
            (root / "action" / "index.html").write_text("<html></html>", encoding="utf-8")
            (root / "test-pages").mkdir()
            (root / "test-pages" / "draft.html").write_text("<html></html>", encoding="utf-8")
            (root / ".tmp" / "review").mkdir(parents=True)
            (root / ".tmp" / "review" / "private-notes.html").write_text("<p>Not public</p>", encoding="utf-8")
            (root / "output" / "email").mkdir(parents=True)
            (root / "output" / "email" / "draft.html").write_text("<p>Email preview, not a public page</p>", encoding="utf-8")
            (root / "scheduled.html").write_text('<meta name="robots" content="noindex">', encoding="utf-8")

            pages = pp.discover_public_pages(root)
            rels = {page.path.relative_to(root).as_posix() for page in pages}

            self.assertEqual(rels, {"action/index.html", "index.html", "scheduled.html"})
            self.assertEqual(pp.sitemap_urls(root), [
                "https://www.local083.org/",
                "https://www.local083.org/action/",
            ])

    def test_404_is_audited_but_not_sitemapped(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "404.html").write_text("<html></html>", encoding="utf-8")

            self.assertEqual(pp.public_html_paths(root), [root / "404.html"])
            self.assertEqual(pp.sitemap_urls(root), [])


if __name__ == "__main__":
    unittest.main()
