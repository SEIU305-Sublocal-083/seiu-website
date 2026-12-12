import json
import re
import sys
import unittest
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from generate_static_content import event_end


class RuntimeDataContractTests(unittest.TestCase):
    def source(self, relative_path: str) -> str:
        return (ROOT / relative_path).read_text(encoding="utf-8")

    def test_home_uses_generated_news_and_browser_feeds_require_published_status(self):
        index = self.source("index.html")
        newsroom = self.source("news.html")
        legacy_feed = self.source("js/news.js")

        self.assertNotIn("/news/news.json", index)
        self.assertNotRegex(newsroom, r"""fetch\(['"]/news/news\.json""")
        start = newsroom.index("const fallbackNews = ") + len("const fallbackNews = ")
        articles, _ = json.JSONDecoder().raw_decode(newsroom[start:])
        published = [item for item in json.loads(self.source("news/news.json"))
                     if item.get("status", "published") == "published"]
        self.assertEqual(articles, sorted(published, key=lambda item: item.get("publishedAt", ""), reverse=True))
        self.assertIn("safeCapture('home_news_loaded'", index)
        self.assertIn("document.querySelectorAll('#news-grid-container .news-card').length", index)
        self.assertIn("if (status !== 'published') return false;", newsroom)
        self.assertIn("if (status !== 'published') return false;", legacy_feed)

    def test_calendar_uses_the_build_snapshot_without_an_extra_download(self):
        index = self.source("index.html")
        calendar = self.source("events.html")
        payload = json.loads(self.source("events/events.json"))

        start = calendar.index("const fallbackEvents = ") + len("const fallbackEvents = ")
        events, _ = json.JSONDecoder().raw_decode(calendar[start:])
        self.assertEqual(events, payload["events"])
        self.assertNotRegex(index + calendar, r"""fetch\(['"]/events/events\.json""")
        self.assertIn("data-events-empty", index)
        upcoming = [item for item in events if item["date"] >= payload["asOf"]]
        if "homepageAsOf" in payload:
            cutoff = datetime.fromisoformat(payload["homepageAsOf"])
            upcoming = [item for item in upcoming if event_end(item) > cutoff]
        cards = re.findall(r'<article [^>]*data-event-end="[^"]+"[^>]*>', index)
        self.assertEqual(len(cards), len(upcoming))
        self.assertEqual(sum(" hidden" not in card for card in cards), min(2, len(upcoming)))

    def test_ratification_retires_the_pre_settlement_email_action(self):
        payload = json.loads(self.source("data/current-action.json"))
        self.assertNotIn("osu-president", payload["emailActions"])
        self.assertIn("cc=${encodeURIComponent(cc)}", self.source("js/current-action.js"))

        fallback_pages = (
            "news/2026-07-09-latest-bargaining-update.html",
            "news/2026-07-09-tell-universities-hell-no.html",
        )
        fallback_href = "mailto:pres.office@oregonstate.edu?cc=trustees@oregonstate.edu"
        for page in fallback_pages:
            with self.subTest(page=page):
                self.assertIn(fallback_href, self.source(page))

    def test_current_action_routes_to_ratified_news_and_retires_mobilization(self):
        payload = json.loads(self.source("data/current-action.json"))
        action = payload["actions"][payload["defaultAction"]]
        self.assertTrue(all(slug == action["slug"] for slug in payload["slots"].values()))
        self.assertEqual(action["ctas"][0]["href"], "/news/2026-10-15-we-have-a-new-contract.html")
        self.assertEqual(payload["fallback"], action)
        self.assertNotIn("ballot", json.dumps(action).lower())
        for slug, old_action in payload["actions"].items():
            if old_action["type"] != "contract_victory":
                self.assertIn("until", old_action["visibility"])
        for slug in ("strike-september-28", "strike-notice-delivered", "fair-contract-won"):
            self.assertEqual(payload["actions"][slug]["type"], "contract_victory")
        for page in ("index.html", "action/index.html", "strike/index.html"):
            source = self.source(page)
            self.assertIn("/2026-bargaining/", source)
            self.assertNotIn("data-strike-countdown", source)
            self.assertNotIn("WE’RE GOING ON STRIKE.", source)
            self.assertNotIn("data-home-strike-clock", source)

    def test_homepage_result_keeps_a_static_fallback(self):
        payload = json.loads(self.source("data/current-action.json"))
        action = payload["actions"][payload["slots"]["homepageHero"]]
        self.assertEqual(action["type"], "contract_victory")
        self.assertIn(action["headline"], self.source("index.html"))
        self.assertIn(action["summary"], self.source("index.html"))
        self.assertNotIn('role="timer"', self.source("index.html"))
        self.assertNotIn('id="ratification-meetings"', self.source("index.html"))
        for cta in action["ctas"][:2]:
            self.assertIn(cta["href"], self.source("index.html"))
            self.assertTrue((ROOT / cta["href"].lstrip("/")).is_file())
        self.assertIn("homepage-celebration.js", self.source("index.html"))

    def test_bargaining_hub_has_no_redirect_and_no_personal_ballot(self):
        source = self.source("2026-bargaining/index.html")
        self.assertNotIn('http-equiv="refresh"', source)
        self.assertNotIn('evoting?id=', source)
        self.assertIn('id="vote"', source)
        self.assertIn('id="ratification-meetings"', source)
        self.assertIn("Voting has concluded", source)
        self.assertIn("Past ratification meetings", source)
        self.assertNotIn("Our tentative agreement is ready for member review", source)
        self.assertIn("Full agreement: public link not yet verified", source)


if __name__ == "__main__":
    unittest.main()
