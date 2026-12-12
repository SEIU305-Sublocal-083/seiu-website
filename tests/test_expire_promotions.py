import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import publish_scheduled_news as publisher
from homepage_action import render_hero
from generate_static_content import homepage_events
from expire_promotions import SCRIPT, deadline, expire_campaign, expire_news, expired_pages


END = "2026-12-17T13:00:00-08:00"
BLOCK = f'''<div data-expires-at="{END}">
    <a href="/register">Register</a>
    <template data-after-expiry><p>Registration has closed.</p></template>
</div>'''


class ExpirationTests(unittest.TestCase):
    def test_public_deadlines_can_close_before_the_hourly_job_runs(self):
        future = deadline("9998-01-01T00:00:00Z")
        for path in expired_pages(ROOT, future):
            self.assertIn(SCRIPT, path.read_text(encoding="utf-8"), path)
        expire_news(json.loads((ROOT / "news/news.json").read_text(encoding="utf-8")), future)
        expire_campaign(json.loads((ROOT / "data/current-action.json").read_text(encoding="utf-8")), future)

    def test_hourly_job_handles_only_expirations_and_preserves_archives(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "news").mkdir()
            (root / "data").mkdir()
            (root / "events").mkdir()
            events_path = root / "events" / "events.json"
            meeting = {"date": "2026-12-17", "title": "Meeting", "url": "/events/meeting.html"}
            events = [{**meeting, "schema_end_date": END}, {**meeting, "title": "Evening meeting"}]
            events_path.write_text(json.dumps({"asOf": "2026-12-07", "events": events}))
            (root / "test-pages").mkdir()
            page = root / "news" / "notice.html"
            page.write_text(f"{SCRIPT}\n<h1>Notice</h1>{BLOCK}")
            draft = root / "test-pages" / "draft.html"
            draft.write_text(BLOCK)
            news = root / "news" / "news.json"
            news.write_text("[]")
            (root / "data" / "current-action.json").write_text(json.dumps({
                "actions": {"general": {}}, "defaultAction": "general", "slots": {}
            }))
            (root / "sitemap.xml").touch()
            (root / "news" / "rss.xml").touch()
            args = ["publish_scheduled_news.py", "--now", "2026-12-17T21:00:00Z"]
            with (
                patch.object(publisher, "ROOT", root),
                patch.object(publisher, "NEWS_JSON", news),
                patch.object(publisher, "run") as run,
            ):
                self.assertFalse(expired_pages(root, deadline("2026-12-17T20:59:59Z")))
                with patch.object(sys, "argv", args + ["--dry-run"]):
                    self.assertEqual(publisher.main(), 0)
                    run.assert_not_called()
                    self.assertIn(BLOCK, page.read_text())
                    self.assertNotIn("homepageAsOf", events_path.read_text())
                with patch.object(sys, "argv", args):
                    self.assertEqual(publisher.main(), 0)
                    self.assertEqual(publisher.main(), 0)
                self.assertEqual(run.call_count, 2)  # One build and one quality check.
                self.assertEqual(page.read_text(), "<h1>Notice</h1><p>Registration has closed.</p>")
                self.assertEqual(draft.read_text(), BLOCK)
                snapshot = json.loads(events_path.read_text())
                self.assertEqual(snapshot, {"asOf": "2026-12-07", "events": events, "homepageAsOf": END})
                self.assertEqual(homepage_events(snapshot), [events[1]])

    def test_duplicate_or_missing_markers_and_ambiguous_deadlines_fail(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for invalid in (BLOCK.replace(END, END[:19]), BLOCK.replace("</template>", ""),
                            BLOCK.replace("Register", BLOCK)):
                (root / "notice.html").write_text(invalid)
                with self.assertRaises(ValueError):
                    expired_pages(root, deadline(END))

    def test_news_keeps_original_url_status_and_publication_date(self):
        story = {"title": "Survey", "url": "/news/survey.html", "publishedAt": "2026-12-01",
                 "status": "published", "featured": True, "promotion": {"expiresAt": END, "title": "Survey closed"}}
        expected = {**story, "title": "Survey closed", "featured": False}
        del expected["promotion"]
        draft = {**story, "status": "draft"}
        self.assertEqual(expire_news([story, draft], deadline(END)), [story["url"]])
        self.assertEqual(story, expected)
        self.assertTrue(draft["featured"])

    def test_homepage_registers_only_the_campaign_behavior_it_uses(self):
        fallback = json.loads((ROOT / "data/current-action.json").read_text())["fallback"]
        self.assertNotIn("/js/current-action.js", render_hero(fallback))
        self.assertNotIn("/js/homepage-strike.js", render_hero(fallback))
        live = render_hero({**fallback, "liveUpdates": True})
        self.assertIn('data-campaign="live"', live)
        dated = render_hero({**fallback, "visibility": {"until": END}}, fallback=fallback)
        self.assertIn('data-campaign="dated"', dated)
        payload = dated.split('id="homepage-action-expiry">')[1].split("</script>")[0]
        self.assertEqual(json.loads(payload), {"until": END, "fallback": fallback})

    def test_only_elapsed_campaign_slots_switch_to_approved_fallback(self):
        action = {"slug": "vote", "visibility": {"until": END}}
        general = {"slug": "general"}
        payload = {"actions": {"vote": action, "general": general}, "defaultAction": "vote",
                   "slots": {"homepageHero": "vote", "homepagePromo": "general"}, "fallback": action}
        self.assertEqual(expire_campaign(payload, deadline(END)), [])
        now = deadline("2026-12-17T21:00:01Z")
        with self.assertRaises(ValueError):
            expire_campaign(payload, now)
        payload["fallback"] = general
        self.assertEqual(expire_campaign(payload, now), ["defaultAction", "homepageHero"])
        self.assertEqual(payload["slots"]["homepageHero"], "general")
        self.assertEqual(payload["actions"]["vote"], action)
        self.assertEqual(expire_campaign(payload, now), [])


if __name__ == "__main__":
    unittest.main()
