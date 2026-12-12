import json
import re
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import generate_static_content as static  # noqa: E402


def graph() -> str:
    return '<script type="application/ld+json">{"@context":"https://schema.org","@graph":[{"@type":"ItemList"}]}</script>'


class StaticContentTests(unittest.TestCase):
    def test_calendar_structured_data_links_to_detail_pages(self):
        items = [
            {"@type": "WebPage"},
            {"@type": "Event", "name": "Stale embedded event"},
        ]
        events = [
            {
                "title": "CAT Meeting",
                "url": "/events/cat.html",
                "location_detail": "Online via Zoom",
                "virtual_url": "https://example.com/join",
                "schema_end_date": "2026-09-17T19:00:00-07:00",
            },
            {"title": "Open House", "url": "/events/open-house.html"},
        ]

        static.update_events_graph(items, events)
        static.update_events_graph(items, events)

        self.assertEqual([item["@type"] for item in items], ["WebPage", "ItemList"])
        self.assertEqual(items[1]["numberOfItems"], 2)
        self.assertEqual(items[1]["itemListElement"], [
            {"@type": "ListItem", "position": 1, "name": "CAT Meeting", "url": f"{static.BASE_URL}/events/cat.html"},
            {"@type": "ListItem", "position": 2, "name": "Open House", "url": f"{static.BASE_URL}/events/open-house.html"},
        ])

    def test_date_archive_preserves_multiple_dates_for_the_same_page(self):
        events = [
            {"title": "Workshop", "url": "/events/workshop.html", "date": day}
            for day in ("2025-12-15", "2026-01-05", "2026-01-12", "2026-02-02")
        ]
        archive = static.render_date_archive(events, "date")
        self.assertEqual(archive.count('href="/events/workshop.html"'), 4)
        self.assertEqual(archive.count("<summary>January 2026</summary>"), 1)
        self.assertLess(archive.index("February 2026"), archive.index("January 2026"))
        self.assertLess(archive.index("January 2026"), archive.index("December 2025"))
        self.assertLess(archive.index('datetime="2026-01-12"'), archive.index('datetime="2026-01-05"'))
        self.assertIn("3 events", archive)
        self.assertIn("1 event</span>", archive)

    def test_news_archive_only_links_published_stories_and_marks_spanish(self):
        stories = [
            {"title": "Salud & <seguridad>", "url": f"/news/es/{status}.html",
             "language": "es", "publishedAt": "2026-03-01", "status": status}
            for status in ("review", "draft", "scheduled", "published")
        ]
        archive = static.render_date_archive(static.public_news(stories), "publishedAt")
        self.assertEqual(archive.count("<a "), 1)
        self.assertIn('href="/news/es/published.html"', archive)
        self.assertIn('<span lang="es">Salud &amp; &lt;seguridad&gt;</span>', archive)
        for invalid in ("javascript:alert(1)", "//example.com/story"):
            with self.assertRaises(ValueError):
                static.render_date_archive([{**stories[-1], "url": invalid}], "publishedAt")

    def test_home_events_use_exact_ends_and_local_midnight_for_date_only_entries(self):
        events = [
            {"title": "Workshop", "url": "/events/meeting.html", "date": date}
            for date in ("2026-03-07", "2026-03-08", "2026-03-09")
        ]
        events[2]["schema_end_date"] = "2026-03-09T12:15:00-07:00"
        rendered = static.render_home_events(events)
        self.assertIn('data-event-end="2026-03-08T00:00:00-08:00">', rendered)
        self.assertIn('data-event-end="2026-03-09T00:00:00-07:00">', rendered)
        self.assertIn('data-event-end="2026-03-09T12:15:00-07:00" hidden>', rendered)
        self.assertIn('data-events-empty hidden', rendered)
        self.assertNotIn('data-events-empty hidden', static.render_home_events([]))
        events[2]["schema_end_date"] = "2026-03-09T12:15:00"
        with self.assertRaisesRegex(ValueError, "time zone"):
            static.render_home_events(events)

    def test_element_replacement_handles_nested_same_name_tags(self):
        source = '<div id="target"><div>old</div></div><div>after</div>'
        self.assertEqual(
            static.replace_element_inner(source, "target", "  <p>new</p>"),
            '<div id="target">\n  <p>new</p>\n</div><div>after</div>',
        )

    def test_build_is_repeatable_and_excludes_scheduled_news(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "news").mkdir()
            (root / "events").mkdir()
            news = [
                {
                    "status": "scheduled", "title": "Tomorrow", "description": "Not public", "url": "/news/tomorrow.html",
                    "image": "/images/card.webp", "alt": "Card", "tags": ["Update"], "publishedAt": "2026-07-13", "featured": True,
                },
                {
                    "title": "Published story", "description": "Public", "url": "/news/published.html", "image": "/images/feature.webp",
                    "alt": "Feature", "tags": ["Bargaining"], "author": {"name": "Local 083"}, "publishedAt": "2026-07-12", "featured": False,
                },
                {
                    "title": "Meeting update", "description": "Room confirmed", "url": "/news/meeting.html", "image": "/images/card.webp",
                    "alt": "Card", "tags": ["Events", "Update"], "author": {"name": "Local 083"}, "publishedAt": "2026-07-11", "featured": False,
                },
            ]
            # The newer of two featured stories leads even when two other
            # stories were published more recently. Scheduled stories stay out.
            news.extend([
                {**news[1], "title": "Older lead", "url": "/news/older.html", "featured": True, "publishedAt": "2026-07-09"},
                {**news[1], "title": "Current lead", "url": "/news/lead.html", "featured": True, "publishedAt": "2026-07-10"},
            ])
            events = [
                {"date": "2026-06-01", "time": "Noon", "title": "Older", "description": "Older event", "type": "Meeting", "url": "/events/older.html", "location_detail": "Online"},
                {"date": "2026-07-20", "time": "Evening", "title": "CAT Meeting", "description": "Organize", "type": "CAT Meeting", "url": "/events/cat.html", "location_detail": "Online"},
                {"date": "2027-01-05", "time": "Noon", "title": "Far Future", "description": "Later", "type": "Meeting", "url": "/events/future.html", "location_detail": "Online"},
            ]
            (root / "news" / "news.json").write_text(json.dumps(news), encoding="utf-8")
            (root / "events" / "events.json").write_text(
                json.dumps({"asOf": "2026-07-12", "events": events}), encoding="utf-8"
            )
            (root / "news.html").write_text(
                graph()
                + '<article id="lead-story">old</article><div id="latest-list">old</div>'
                + '<span id="latest-count">old</span><p id="results-status">old</p><div id="stories-grid">old</div>'
                + '<div id="news-by-date"></div>'
                + '<script>const fallbackNews = [{"old": true}];\nconst newsImages = {};\n</script>',
                encoding="utf-8",
            )
            (root / "events.html").write_text(
                graph()
                + '<strong id="intro-count-number">0</strong><span id="intro-count-label">old</span><div id="intro-date-list">old</div>'
                + '<h2 id="month-label">old</h2><div id="agenda-list">old</div><div id="past-events-list">old</div>'
                + '<div id="events-by-date"></div>'
                + '<script>const fallbackEvents = [{"old": true}];</script>',
                encoding="utf-8",
            )
            (root / "index.html").write_text(
                graph() + '<div id="upcoming-events-container">old</div><div id="news-grid-container">old</div>',
                encoding="utf-8",
            )

            static.build(root)
            first = {name: (root / name).read_text(encoding="utf-8") for name in ("index.html", "news.html", "events.html")}
            static.build(root)
            second = {name: (root / name).read_text(encoding="utf-8") for name in first}

            self.assertEqual(first, second)
            home = first["index.html"]
            expected = ["/news/lead.html", "/news/published.html", "/news/meeting.html"]
            self.assertNotIn("Tomorrow", home)
            self.assertEqual(re.findall(r'<a href="([^"]+)" class="block news-card-media ', home), expected)
            metadata = json.loads(home.split(">", 1)[1].split("</script>", 1)[0])["@graph"]
            listing = next(entry for entry in metadata if entry.get("@id") == f"{static.BASE_URL}/#home-news-list")
            self.assertEqual(listing["numberOfItems"], len(expected))
            self.assertEqual([story["url"] for story in listing["itemListElement"]], [static.BASE_URL + path for path in expected])
            self.assertIn("Published story", first["news.html"])
            self.assertNotIn("Tomorrow", first["news.html"])
            self.assertIn('href="/news/published.html"', first["news.html"].split('id="news-by-date">')[1])
            self.assertIn('href="/events/future.html"', first["events.html"].split('id="events-by-date">')[1])
            self.assertIn("CAT Meeting", first["events.html"])
            self.assertIn("July 2026", first["events.html"])

            events.append({
                "date": "2026-08-06", "time": "Noon", "title": "August Meeting", "description": "Newly announced",
                "type": "Membership Meeting", "url": "/events/august.html", "location_detail": "Online",
            })
            (root / "events" / "events.json").write_text(
                json.dumps({"asOf": "2026-08-01", "events": events}), encoding="utf-8"
            )
            static.build(root)
            updated_events = (root / "events.html").read_text(encoding="utf-8")
            updated_home = (root / "index.html").read_text(encoding="utf-8")
            self.assertIn("August 2026", updated_events)
            self.assertIn("August Meeting", updated_home)

            (root / "events" / "events.json").write_text(
                json.dumps({"asOf": "2028-01-01", "events": events}), encoding="utf-8"
            )
            static.build(root)
            no_upcoming_home = (root / "index.html").read_text(encoding="utf-8")
            self.assertIn("No upcoming events", no_upcoming_home)
            self.assertIn('/events.html#past-events', no_upcoming_home)


if __name__ == "__main__":
    unittest.main()
