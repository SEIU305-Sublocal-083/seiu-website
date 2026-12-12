#!/usr/bin/env python3
"""Publish due Local 083 news, close dated actions and rebuild the static site."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from generate_static_content import event_end, homepage_events
from expire_promotions import expire_campaign, expire_news, expired_pages


ROOT = Path(__file__).resolve().parent.parent
NEWS_JSON = ROOT / "news" / "news.json"
OREGON_TZ = ZoneInfo("America/Los_Angeles")
BASE_URL = "https://www.local083.org"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Report due stories and expirations without changing files.")
    parser.add_argument("--now", help="Override current time with an ISO timestamp for testing.")
    return parser.parse_args()


def local_now(value: str | None) -> datetime:
    if not value:
        return datetime.now(OREGON_TZ)
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=OREGON_TZ)
    return parsed.astimezone(OREGON_TZ)


def due_on(article: dict) -> datetime:
    value = article.get("publishedAt", "")
    if len(value) == 10:
        return datetime.strptime(value, "%Y-%m-%d").replace(tzinfo=OREGON_TZ)
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(OREGON_TZ)


def remove_noindex(path: Path) -> None:
    source = path.read_text(encoding="utf-8")
    updated, count = re.subn(
        r"\s*<meta\s+name=[\"']robots[\"']\s+content=[\"'][^\"']*noindex[^\"']*[\"']\s*/?>\s*",
        "\n    ",
        source,
        count=1,
        flags=re.IGNORECASE,
    )
    if count != 1:
        raise RuntimeError(f"Expected one noindex robots tag in {path.relative_to(ROOT)}")
    path.write_text(updated, encoding="utf-8")


def run(command: list[str]) -> None:
    subprocess.run(command, cwd=ROOT, check=True)


def main() -> int:
    args = parse_args()
    now = local_now(args.now)
    news = json.loads(NEWS_JSON.read_text(encoding="utf-8"))
    due = [item for item in news if item.get("status") == "scheduled" and due_on(item) <= now]
    for item in due:
        item["status"] = "published"

    campaign_path = ROOT / "data" / "current-action.json"
    campaign = json.loads(campaign_path.read_text(encoding="utf-8"))
    closed_slots = expire_campaign(campaign, now)
    closed_stories = expire_news(news, now)
    closed_pages = expired_pages(ROOT, now)
    events_path = ROOT / "events" / "events.json"
    calendar = json.loads(events_path.read_text(encoding="utf-8"))
    elapsed = [end for event in homepage_events(calendar) if (end := event_end(event)) <= now]
    if not (due or closed_slots or closed_stories or closed_pages or elapsed):
        print(f"No scheduled changes are due as of {now.isoformat()}")
        return 0

    for item in due:
        print(f"Publish {item['publishedAt']}: {item['title']}")
    for slot in closed_slots:
        print(f"Switch to fallback campaign: {slot}")
    for url in closed_stories:
        print(f"End news promotion: {url}")
    for page in closed_pages:
        print(f"Close dated actions: {page.relative_to(ROOT)}")
    if elapsed:
        calendar["homepageAsOf"] = max(elapsed).isoformat()
        print(f"Retire homepage event cards through {calendar['homepageAsOf']}")
    if args.dry_run:
        return 0

    for page, source in closed_pages.items():
        page.write_text(source, encoding="utf-8")
    for item in due:
        remove_noindex(ROOT / item["url"].lstrip("/"))
    if elapsed:
        events_path.write_text(json.dumps(calendar, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if due or closed_stories:
        NEWS_JSON.write_text(json.dumps(news, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if closed_slots:
        campaign_path.write_text(json.dumps(campaign, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    run(["python3", "scripts/build_site.py"])
    run(["python3", "scripts/site_quality_check.py", "--strict-placeholders"])

    sitemap = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
    rss = (ROOT / "news" / "rss.xml").read_text(encoding="utf-8")
    for item in due:
        absolute = f"{BASE_URL}{item['url']}"
        if absolute not in sitemap or absolute not in rss:
            raise RuntimeError(f"Published story missing from sitemap or RSS: {absolute}")
    print(f"Applied scheduled changes as of {now.isoformat()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
