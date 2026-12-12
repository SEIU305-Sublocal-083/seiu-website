"""Check the search result and sharing metadata on every indexable page."""

import sys
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from public_pages import default_url, discover_public_pages  # noqa: E402


class PageHead(HTMLParser):
    def __init__(self):
        super().__init__()
        self.titles = []
        self.in_title = False
        self.descriptions = []
        self.canonicals = []
        self.share_urls = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "title":
            self.in_title = True
            self.titles.append("")
        if tag == "meta" and values.get("name") == "description":
            self.descriptions.append(values.get("content", "").strip())
        if tag == "meta" and values.get("property") == "og:url":
            self.share_urls.append(values.get("content"))
        if tag == "link" and values.get("rel") == "canonical":
            self.canonicals.append(values.get("href"))

    def handle_data(self, data):
        if self.in_title:
            self.titles[-1] += data

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False


class SearchMetadataTests(unittest.TestCase):
    def test_indexable_pages_have_unique_metadata_and_consistent_urls(self):
        seen = {}
        for page in discover_public_pages():
            if not page.in_sitemap:
                continue
            url = default_url(page.path)
            with self.subTest(url=url):
                head = PageHead()
                head.feed(page.path.read_text(encoding="utf-8").partition("</head>")[0])
                self.assertEqual(head.canonicals, [url])
                self.assertEqual(head.share_urls, [url])
                for key, values in (("title", head.titles), ("description", head.descriptions)):
                    self.assertEqual(len(values), 1, key)
                    value = " ".join(values[0].split())
                    self.assertTrue(value, key)
                    self.assertNotIn((key, value), seen, f"Duplicate {key} from {seen.get((key, value))}")
                    seen[key, value] = url
