#!/usr/bin/env python3
"""Build listings, structured data and the local data used by interactive controls."""

from __future__ import annotations

import argparse
import calendar
import html
import json
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable
from zoneinfo import ZoneInfo

from homepage_action import render_hero, render_promo
from ratification import render_meetings
from responsive_images import DEFAULT_IMAGE, image_data


ROOT = Path(__file__).resolve().parents[1]
BASE_URL = "https://www.local083.org"


def esc(value: object) -> str:
    return html.escape(str(value or ""), quote=True)


def date_value(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%d")


def long_date(value: str) -> str:
    date = date_value(value)
    return f"{date.strftime('%B')} {date.day}, {date.year}"


def short_date(value: str) -> str:
    date = date_value(value)
    return f"{date.strftime('%b')} {date.day}, {date.year}"


def public_news(items: list[dict]) -> list[dict]:
    """Return only committed public stories; scheduling changes status first."""
    published = [item for item in items if item.get("status", "published") == "published"]
    return sorted(published, key=lambda item: item.get("publishedAt", ""), reverse=True)


def renderable_events(items: list[dict]) -> list[dict]:
    valid = [item for item in items if item.get("date") and item.get("title") and item.get("url")]
    if not valid:
        raise ValueError("events/events.json contains no renderable events")
    return valid


def event_payload(data: object) -> tuple[datetime, list[dict]]:
    """Return the explicit editorial date and events from events.json.

    The committed fallback cannot use the build machine's clock without daily
    CI drift. Requiring `asOf` keeps builds repeatable while letting an editor
    advance the calendar snapshot in the same JSON edit that adds new events.
    """

    if not isinstance(data, dict):
        raise ValueError("events/events.json must contain an object with `asOf` and `events`")
    as_of = data.get("asOf")
    events = data.get("events")
    if not isinstance(as_of, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", as_of):
        raise ValueError("events/events.json `asOf` must use YYYY-MM-DD")
    if not isinstance(events, list):
        raise ValueError("events/events.json `events` must be an array")
    return date_value(as_of), events


def snapshot_event_month(items: list[dict], as_of: datetime) -> tuple[int, int, list[dict]]:
    valid = renderable_events(items)
    future = [item for item in valid if date_value(item["date"]) >= as_of]
    candidate_months = {
        (date_value(item["date"]).year, date_value(item["date"]).month)
        for item in (future or valid)
    }
    year, month = min(candidate_months) if future else max(candidate_months)
    selected = sorted(
        [item for item in valid if (date_value(item["date"]).year, date_value(item["date"]).month) == (year, month)],
        key=lambda item: (item["date"], item.get("time", ""), item["title"]),
    )
    return year, month, selected


HOME_EVENT_LIMIT = 2


def event_end(event: dict) -> datetime:
    """With no end time, keep the event up through its last Pacific day."""
    end = event.get("schema_end_date") or event["date"]
    if len(end) == 10:
        return (date_value(end) + timedelta(days=1)).replace(tzinfo=ZoneInfo("America/Los_Angeles"))
    instant = datetime.fromisoformat(end.replace("Z", "+00:00"))
    if instant.tzinfo is None:
        raise ValueError(f"Event end time requires a time zone: {end}")
    return instant


def homepage_events(payload: dict) -> list[dict]:
    as_of, items = event_payload(payload)
    # The hourly publisher records only actual cutoffs. Never use the build
    # machine's clock or alter the editor's calendar month and archive snapshot.
    cutoff = datetime.fromisoformat(payload["homepageAsOf"]) if payload.get("homepageAsOf") else None
    return sorted(
        (item for item in renderable_events(items) if date_value(item["date"]) >= as_of
         and (cutoff is None or event_end(item) > cutoff)),
        key=lambda item: (item["date"], item.get("time", ""), item["title"]),
    )


def past_events(items: list[dict], as_of: datetime, limit: int = 3) -> list[dict]:
    """Latest distinct event pages before the editorial date, newest first."""
    candidates = []
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get("title"), str) or not item["title"].strip():
            continue
        if not isinstance(item.get("url"), str) or not re.fullmatch(r"/events/[A-Za-z0-9._-]+\.html", item["url"]):
            continue
        try:
            start = date_value(item["date"])
        except (KeyError, TypeError, ValueError):
            continue
        end = start
        try:
            end = max(start, date_value(item.get("schema_end_date", "")[:10]))
        except (TypeError, ValueError):
            pass
        if end < as_of:
            candidates.append((end, start, item["url"], item))
    seen = set()
    result = []
    for _, _, url, item in sorted(candidates, key=lambda row: row[:3], reverse=True):
        if url not in seen:
            seen.add(url)
            result.append(item)
    return result[:limit]


def render_date_archive(items: list[dict], date_key: str) -> str:
    """Link every listed date, including sessions that share a detail page."""
    singular, plural = ("story", "stories") if date_key == "publishedAt" else ("event", "events")
    years: dict[int, dict[int, list[str]]] = {}
    for item in sorted(items, key=lambda record: record[date_key], reverse=True):
        date = date_value(item[date_key])
        url = item["url"]
        if not re.fullmatch(r"/(?!/)[A-Za-z0-9._~!$&'()*+,;=:@%/?#-]+", url):
            raise ValueError(f"Expected a site-relative archive URL: {url!r}")
        lang = ' lang="es"' if item.get("language") == "es" else ""
        rows = years.setdefault(date.year, {}).setdefault(date.month, [])
        rows.append(
            f'                            <li><a href="{esc(url)}">'
            f'<time datetime="{date:%Y-%m-%d}">{date:%b} {date.day}, {date.year}</time> '
            f'<span{lang}>{esc(item["title"])}</span></a></li>'
        )

    lines = []
    for year, months in years.items():
        count = sum(len(rows) for rows in months.values())
        noun = singular if count == 1 else plural
        lines.append(f'                <details><summary>{year} <span>{count} {noun}</span></summary>')
        for month, rows in months.items():
            lines.append(f'                    <details><summary>{calendar.month_name[month]} {year}</summary>')
            lines.append('                        <ul>')
            lines.extend(rows)
            lines.append('                        </ul>')
            lines.append('                    </details>')
        lines.append('                </details>')
    return "\n".join(lines)


def render_past_events(items: list[dict], as_of: datetime) -> str:
    cards = []
    for event in past_events(items, as_of):
        kind = event.get("type") or "Event"
        color, icon = "past-meeting", "•"
        if re.search(r"rally|strike vote", kind, re.I):
            color, icon = "past-rally", "✊"
        elif re.search(r"social|community", kind, re.I):
            color, icon = "past-community", "♥"
        elif re.search(r"cat", kind, re.I):
            icon = "⚡"
        elif re.search(r"meeting", kind, re.I):
            icon = "◎"
        label = date_value(event["date"]).strftime("%b %-d, %Y")
        details = " · ".join(str(event[key]) for key in ("time", "location_detail") if event.get(key))
        cards.append(f'''                    <a class="past-item {color}" href="{esc(event['url'])}">
                        <div class="past-item-top"><span class="past-icon" aria-hidden="true">{icon}</span><time datetime="{esc(event['date'])}">{esc(label)} · {esc(kind)}</time></div>
                        <h3>{esc(event['title'])}</h3>
                        <p>{esc(details)}</p>
                        <span class="arrow" aria-hidden="true">→</span>
                    </a>''')
    return "\n".join(cards) or '<p class="past-empty">No past events are listed yet.</p>'


def event_class(event_type: str = "") -> str:
    normalized = re.sub(r"[^a-z0-9]+", "-", event_type.lower()).strip("-")
    return normalized if normalized in {"membership-meeting", "zoom-meeting", "cat-meeting", "rally", "social-event"} else "default-event"


def event_icon(event_type: str = "") -> str:
    return {
        "membership-meeting": "◎",
        "zoom-meeting": "▣",
        "cat-meeting": "⚡",
        "rally": "✊",
        "social-event": "♥",
        "default-event": "•",
    }[event_class(event_type)]


def agenda_meta(event: dict) -> str:
    raw = event.get("time", "")
    location = event.get("location_detail") or "Details coming soon"
    if raw == "12:00 PM - 1:00 PM":
        time = "Noon–1 p.m."
    elif raw.lower().startswith("evening"):
        time = "Evening"
    else:
        time = raw.replace(" PT", "")
    if time == "Evening" and "details coming soon" in location.lower():
        return "Evening · Details coming soon"
    return f"{time} · {location}" if time else location


def replace_element_inner(source: str, element_id: str, inner: str) -> str:
    start = re.search(
        rf'<(?P<tag>[a-zA-Z][\w:-]*)\b[^>]*\bid=["\']{re.escape(element_id)}["\'][^>]*>',
        source,
    )
    if not start:
        raise ValueError(f"Required generated element is missing: #{element_id}")
    tag = start.group("tag")
    token_re = re.compile(rf'</?{re.escape(tag)}\b[^>]*>', re.IGNORECASE)
    depth = 1
    for token in token_re.finditer(source, start.end()):
        if token.group(0).startswith("</"):
            depth -= 1
        elif not token.group(0).rstrip().endswith("/>"):
            depth += 1
        if depth == 0:
            return source[: start.end()] + "\n" + inner.rstrip() + "\n" + source[token.start() :]
    raise ValueError(f"Generated element is not closed: #{element_id}")


def replace_js_data(source: str, variable: str, items: list[dict] | dict) -> str:
    rendered = json.dumps(items, ensure_ascii=False, indent=2).replace("</", "<\\/")
    opening, closing = ("\\[", "\\]") if isinstance(items, list) else ("\\{", "\\}")
    pattern = re.compile(rf"(?P<indent>[ \t]*)const\s+{re.escape(variable)}\s*=\s*{opening}.*?{closing};", re.DOTALL)
    match = pattern.search(source)
    if not match:
        raise ValueError(f"Required JavaScript fallback is missing: {variable}")
    indent = match.group("indent")
    indented = rendered.replace("\n", "\n" + indent)
    return source[: match.start()] + f"{indent}const {variable} = {indented};" + source[match.end() :]


def update_json_ld(source: str, update: Callable[[list[dict]], None]) -> str:
    pattern = re.compile(r'(<script\s+type=["\']application/ld\+json["\']>\s*)(\{.*?\})(\s*</script>)', re.DOTALL)
    changed = False

    def replace(match: re.Match[str]) -> str:
        nonlocal changed
        data = json.loads(match.group(2))
        graph = data.get("@graph")
        if not isinstance(graph, list):
            return match.group(0)
        update(graph)
        changed = True
        return match.group(1) + json.dumps(data, ensure_ascii=False, indent=2) + match.group(3)

    rendered = pattern.sub(replace, source, count=1)
    if not changed:
        raise ValueError("Required @graph JSON-LD block was not found")
    return rendered


LEAD_SIZES = ("(max-width: 540px) calc(100vw - 2rem), (max-width: 800px) calc(100vw - 3rem), "
              "(max-width: 1050px) calc(54vw - 1.7rem), min(calc(38vw - 1.65rem), 459px)")
GRID_SIZES = "auto, (max-width: 800px) calc(100vw - 2rem), (max-width: 1050px) 52vw, min(35vw, 428px)"
HOME_SIZES = "auto, (max-width: 639px) calc(100vw - 3rem), (max-width: 767px) 590px, (max-width: 1023px) 718px, "


def news_images(news: list[dict], root: Path = ROOT) -> dict:
    urls = {article.get("image") or DEFAULT_IMAGE for article in news}
    return {url: image_data(url, root) for url in sorted(urls)}


def image_attributes(image: dict, sizes: str) -> str:
    responsive = f' srcset="{esc(image["srcset"])}" sizes="{sizes}"' if image["srcset"] else ""
    return f'src="{esc(image["src"])}"{responsive} width="{image["width"]}" height="{image["height"]}"'


def primary_topic(article: dict) -> str:
    return (article.get("tags") or ["Update"])[0]


def news_theme(article: dict) -> str:
    tags = set(article.get("tags") or [])
    if tags & {"Events", "Membership Meetings"}:
        return "theme-events"
    if tags & {"Action", "Rally"}:
        return "theme-action"
    if "Leadership" in tags:
        return "theme-leadership"
    if "Update" in tags:
        return "theme-update"
    return ""


def news_icon(article: dict) -> tuple[str, str]:
    tags = set(article.get("tags") or [])
    if tags & {"Events", "Membership Meetings"}:
        return "◫", "latest-icon-events"
    if tags & {"Action", "Rally"}:
        return "✦", "latest-icon-action"
    if "Leadership" in tags:
        return "★", "latest-icon-leadership"
    if tags & {"Contract", "Benefits", "Economics", "Bargaining"}:
        return "⇄", "latest-icon-contract"
    if "Update" in tags:
        return "!", "latest-icon-update"
    return "•", ""


def choose_lead(news: list[dict]) -> dict:
    return next((item for item in news if item.get("featured")), None) or next(
        (item for item in news if item.get("image") and not item["image"].endswith("/card.webp")),
        news[0],
    )


def render_news_lead(article: dict, images: dict) -> str:
    media = image_attributes(images[article.get("image") or DEFAULT_IMAGE], LEAD_SIZES)
    credit = '\n                        <span class="photo-credit">Photo by Sylv Sharp, SEIU 503</span>' if "mcnary-field-rally-recap" in article["url"] else ""
    return f'''                    <a class="lead-image-wrap" href="{esc(article['url'])}">
                        <img {media} alt="{esc(article.get('alt') or article['title'])}" fetchpriority="high">{credit}
                    </a>
                    <div class="lead-copy">
                        <div class="story-kicker"><span>Lead story · {esc(primary_topic(article))}</span><time datetime="{esc(article['publishedAt'])}">{esc(long_date(article['publishedAt']))}</time></div>
                        <h2>{esc(article['title'])}</h2>
                        <p>{esc(article.get('description'))}</p>
                        <a class="story-link" href="{esc(article['url'])}">Read the story <span aria-hidden="true">→</span></a>
                    </div>'''


def render_latest(news: list[dict], images: dict) -> str:
    rows = []
    for article in news[:8]:
        symbol, class_name = news_icon(article)
        rows.append(f'''                        <a class="latest-item" href="{esc(article['url'])}">
                            <span class="latest-thumb"><img src="{esc(images[article.get('image') or DEFAULT_IMAGE]['thumb'])}" alt="" width="96" height="96" loading="lazy"><span class="latest-icon {class_name}" aria-hidden="true">{symbol}</span></span>
                            <span class="latest-copy"><time class="latest-date" datetime="{esc(article['publishedAt'])}">{esc(short_date(article['publishedAt']))}</time><span class="latest-title">{esc(article['title'])}</span></span>
                            <span class="latest-arrow" aria-hidden="true">→</span>
                        </a>''')
    return "\n".join(rows)


def render_story_card(article: dict, images: dict, *, wide: bool = False) -> str:
    media = image_attributes(images[article.get("image") or DEFAULT_IMAGE], GRID_SIZES)
    author = (article.get("author") or {}).get("name") or "SEIU Local 503, Local 083"
    classes = " ".join(value for value in ("story-card", news_theme(article), "is-wide" if wide else "") if value)
    return f'''                <article class="{classes}">
                    <a class="story-image-link" href="{esc(article['url'])}"><img class="story-image" {media} alt="{esc(article.get('alt') or article['title'])}" loading="lazy"></a>
                    <div class="story-body">
                        <div class="story-meta"><span class="story-topic">{esc(primary_topic(article))}</span><time datetime="{esc(article['publishedAt'])}">{esc(long_date(article['publishedAt']))}</time></div>
                        <h3><a href="{esc(article['url'])}">{esc(article['title'])}</a></h3>
                        <p class="story-description">{esc(article.get('description'))}</p>
                        <div class="story-footer"><span class="story-author">{esc(author)}</span><a class="story-read" href="{esc(article['url'])}" aria-label="Read {esc(article['title'])}">Read the story →</a></div>
                    </div>
                </article>'''


def render_home_news(news: list[dict], images: dict) -> str:
    lead, *side = news
    media = image_attributes(images[lead.get("image") or DEFAULT_IMAGE], HOME_SIZES + "(max-width: 1279px) 560px, (max-width: 1535px) 711px, 862px")
    main = f'''                <article class="news-card bg-white rounded-2xl border border-border-color overflow-hidden group">
                    <a href="{esc(lead['url'])}" class="block news-card-media aspect-[16/9]" aria-label="Read {esc(lead['title'])}"><img {media} alt="{esc(lead.get('alt') or lead['title'])}" loading="lazy" decoding="async"></a>
                    <div class="p-6 md:p-8">
                        <div class="flex items-center gap-3 text-sm mb-4"><span class="bg-brand-purple-light text-brand-purple-dark font-bold rounded-full px-3 py-1">{esc(primary_topic(lead))}</span><span class="text-text-secondary">{esc(long_date(lead['publishedAt']))}</span></div>
                        <h3 class="font-bold text-3xl md:text-4xl leading-tight mb-4">{esc(lead['title'])}</h3>
                        <p class="text-text-secondary leading-relaxed">{esc(lead.get('description'))}</p>
                        <a href="{esc(lead['url'])}" class="text-brand-purple font-bold mt-5 inline-block group-hover:underline" aria-label="Read {esc(lead['title'])}">Read the story →</a>
                    </div>
                </article>'''
    side_rows = []
    for article in side:
        media = image_attributes(images[article.get("image") or DEFAULT_IMAGE], HOME_SIZES + "(max-width: 1279px) 388px, (max-width: 1535px) 493px, 598px")
        side_rows.append(f'''                    <article class="news-card bg-white rounded-2xl border border-border-color overflow-hidden group">
                        <a href="{esc(article['url'])}" class="block news-card-media aspect-[16/7]" aria-label="Read {esc(article['title'])}"><img {media} alt="{esc(article.get('alt') or article['title'])}" loading="lazy" decoding="async"></a>
                        <div class="p-5 md:p-6"><div class="flex items-center gap-3 text-xs mb-3"><span class="font-bold uppercase tracking-wide text-brand-purple">{esc(primary_topic(article))}</span><span class="text-text-secondary">{esc(long_date(article['publishedAt']))}</span></div><h3 class="font-bold text-xl md:text-2xl leading-tight mb-3">{esc(article['title'])}</h3><p class="text-text-secondary text-sm leading-relaxed">{esc(article.get('description'))}</p><a href="{esc(article['url'])}" class="text-brand-purple font-bold mt-4 inline-block group-hover:underline" aria-label="Read {esc(article['title'])}">Read the story →</a></div>
                    </article>''')
    return main + '\n                <div class="space-y-6">\n' + "\n".join(side_rows) + "\n                </div>"


def render_home_event(event: dict, hidden: bool = False) -> str:
    date = date_value(event["date"])
    end = event_end(event).isoformat()
    metadata = json.dumps({"section": "home_upcoming", "event_id": Path(event["url"]).stem.lower()})
    featured = bool(event.get("featured"))
    border = "border-2 border-brand-purple shadow-xl" if featured else "border border-border-color"
    badge = "bg-brand-purple text-white" if featured else "bg-brand-purple-light text-brand-purple-dark"
    footer = "bg-brand-purple-light" if featured else "bg-gray-50"
    raw_time = event.get("time", "")
    time = "Noon" if raw_time.startswith("12:00 PM") else "Evening" if raw_time.lower().startswith("evening") else raw_time.split(" - ")[0].replace(" PT", "")
    return f'''                <article class="event-card bg-white rounded-2xl {border} overflow-hidden flex flex-col" data-event-end="{esc(end)}"{' hidden' if hidden else ''}>
                    <div class="p-6 md:p-7 flex-grow"><div class="flex items-start justify-between gap-4 mb-6"><div class="event-date" aria-label="{esc(date.strftime('%A'))}, {esc(long_date(event['date']))}"><span class="event-date-month">{esc(date.strftime('%b'))}</span><span class="event-date-day">{date.day}</span></div><div class="text-right"><div class="{badge} inline-flex font-bold rounded-full px-3 py-1 text-xs uppercase tracking-wide">{esc(event.get('type') or 'Event')}</div><div class="mt-3 text-sm font-semibold text-text-secondary"><span aria-hidden="true">●</span> {esc(time)}</div></div></div>
                        <h3 class="font-bold text-2xl md:text-3xl mb-3">{esc(event['title'])}</h3><p class="text-text-secondary leading-relaxed">{esc(event.get('description'))}</p><p class="mt-3 text-sm text-text-secondary"><strong>Where:</strong> {esc(event.get('location_detail') or 'Details coming soon')}</p>
                    </div>
                    <div class="{footer} border-t border-border-color p-4 flex items-center justify-between gap-3"><span class="text-sm font-bold text-text-primary">{esc(date.strftime('%a'))}, {esc(short_date(event['date']))}</span><a href="{esc(event['url'])}" class="font-bold text-brand-purple hover:underline" aria-label="View {esc(event['title'])} details" data-ph-event="event_details_click" data-ph-label="{esc(event['title'])}" data-ph-metadata="{esc(metadata)}">View event details →</a></div>
                </article>'''


def render_home_events(events: list[dict]) -> str:
    cards = [render_home_event(event, i >= HOME_EVENT_LIMIT) for i, event in enumerate(events)]
    empty = f'''                <div data-events-empty{' hidden' if events else ''} class="col-span-full flex flex-col items-center justify-center py-12 px-6 bg-white rounded-xl border border-border-color border-dashed">
                    <svg xmlns="http://www.w3.org/2000/svg" class="h-12 w-12 text-gray-400 mb-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2" aria-hidden="true">
                        <path stroke-linecap="round" stroke-linejoin="round" d="M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z" />
                    </svg>
                    <h3 class="text-xl font-bold text-brand-purple-dark mb-2">No upcoming events</h3>
                    <p class="text-text-secondary mb-6 text-center max-w-md">No upcoming events are currently announced. Browse past events or check back for new dates.</p>
                    <a href="/events.html#past-events" class="btn btn-outline">View past events</a>
                </div>'''
    return "\n".join([*cards, empty])


def render_agenda(events: list[dict]) -> str:
    rows = []
    for event in events:
        date = date_value(event["date"])
        rows.append(f'''                        <article class="agenda-card {event_class(event.get('type', ''))}">
                            <div class="agenda-date"><span>{esc(date.strftime('%a'))}</span><strong>{date.day}</strong></div>
                            <div class="agenda-copy"><span class="agenda-type"><span class="event-icon" aria-hidden="true">{event_icon(event.get('type', ''))}</span>{esc(event.get('type') or 'Local 083 event')}</span><h3>{esc(event['title'])}</h3><p>{esc(agenda_meta(event))}</p></div>
                            <a class="agenda-link" href="{esc(event['url'])}" aria-label="View {esc(event['title'])} details">View event details →</a>
                        </article>''')
    return "\n".join(rows)


def render_glance(events: list[dict], month: int) -> str:
    rows = []
    for event in events[:2]:
        date = date_value(event["date"])
        rows.append(f'''                        <div class="glance-date {event_class(event.get('type', ''))}">
                            <strong>{date.day}</strong><div class="glance-date-copy"><small>{esc(date.strftime('%a'))} · {esc(calendar.month_name[month])}</small><span>{event_icon(event.get('type', ''))} <a href="{esc(event['url'])}">{esc(event['title'])}</a></span></div>
                        </div>''')
    if len(events) > 2:
        rows.append(f'                        <span class="glance-more">+{len(events) - 2} more in the calendar</span>')
    return "\n".join(rows)


def update_news_graph(graph: list[dict], news: list[dict]) -> None:
    item_list = next((item for item in graph if item.get("@type") == "ItemList"), None)
    if item_list is None:
        item_list = {"@type": "ItemList", "@id": f"{BASE_URL}/news.html#news-list"}
        graph.append(item_list)
    entries = news[:8]
    item_list["numberOfItems"] = len(entries)
    item_list["itemListElement"] = [
        {"@type": "ListItem", "position": position, "url": f"{BASE_URL}{item['url']}", "name": item["title"]}
        for position, item in enumerate(entries, 1)
    ]


def update_events_graph(graph: list[dict], events: list[dict]) -> None:
    graph[:] = [item for item in graph if item.get("@type") != "Event"]
    list_id = f"{BASE_URL}/events.html#event-list"
    item_list = next((item for item in graph if item.get("@id") == list_id), None)
    if item_list is None:
        item_list = {"@type": "ItemList", "@id": list_id}
        graph.append(item_list)
    item_list["numberOfItems"] = len(events)
    item_list["itemListElement"] = [
        {"@type": "ListItem", "position": position, "name": event["title"], "url": f"{BASE_URL}{event['url']}"}
        for position, event in enumerate(events, 1)
    ]


def update_home_graph(graph: list[dict], news: list[dict], events: list[dict]) -> None:
    graph[:] = [item for item in graph if item.get("@id") not in {f"{BASE_URL}/#home-news-list", f"{BASE_URL}/#home-event-list"}]
    graph.extend((
        {
            "@type": "ItemList",
            "@id": f"{BASE_URL}/#home-news-list",
            "name": "Latest Local 083 news",
            "numberOfItems": len(news),
            "itemListElement": [
                {"@type": "ListItem", "position": position, "url": f"{BASE_URL}{item['url']}", "name": item["title"]}
                for position, item in enumerate(news, 1)
            ],
        },
        {
            "@type": "ItemList",
            "@id": f"{BASE_URL}/#home-event-list",
            "name": "Latest announced Local 083 events",
            "numberOfItems": min(HOME_EVENT_LIMIT, len(events)),
            "itemListElement": [
                {"@type": "ListItem", "position": position, "url": f"{BASE_URL}{item['url']}", "name": item["title"]}
                for position, item in enumerate(events[:HOME_EVENT_LIMIT], 1)
            ],
        },
    ))


def build(root: Path = ROOT) -> list[Path]:
    news = public_news(json.loads((root / "news" / "news.json").read_text(encoding="utf-8")))
    calendar_data = json.loads((root / "events" / "events.json").read_text(encoding="utf-8"))
    as_of, events_all = event_payload(calendar_data)
    if not news:
        raise ValueError("news/news.json contains no published stories")
    year, month, events = snapshot_event_month(events_all, as_of)

    images = news_images(news, root)
    news_path = root / "news.html"
    source = news_path.read_text(encoding="utf-8")
    lead = choose_lead(news)
    archive = [item for item in news if item["url"] != lead["url"]][:7]
    source = replace_element_inner(source, "lead-story", render_news_lead(lead, images))
    source = replace_element_inner(source, "latest-list", render_latest(news, images))
    source = replace_element_inner(source, "stories-grid", "\n".join(render_story_card(item, images, wide=index == 0) for index, item in enumerate(archive)))
    source = replace_element_inner(source, "latest-count", f"{min(8, len(news))} recent {'story' if len(news) == 1 else 'stories'}")
    source = replace_element_inner(source, "results-status", f"Showing {len(archive)} of {max(0, len(news) - 1)} stories")
    source = replace_element_inner(source, "news-by-date", render_date_archive(news, "publishedAt"))
    source = replace_js_data(source, "fallbackNews", news)
    # Filtering and pagination only need the grid images. Thumbnails stay in static HTML.
    grid_images = {
        url: {key: image[key] for key in ("src", "srcset", "width", "height")}
        for url, image in images.items()
    }
    source = replace_js_data(source, "newsImages", grid_images)
    source = update_json_ld(source, lambda graph: update_news_graph(graph, news))
    news_path.write_text(source, encoding="utf-8")

    events_path = root / "events.html"
    source = events_path.read_text(encoding="utf-8")
    source = replace_element_inner(source, "agenda-list", render_agenda(events))
    source = replace_element_inner(source, "past-events-list", render_past_events(events_all, as_of))
    source = replace_element_inner(source, "events-by-date", render_date_archive(renderable_events(events_all), "date"))
    source = replace_element_inner(source, "intro-count-number", str(len(events)))
    source = replace_element_inner(source, "intro-count-label", f"{'event' if len(events) == 1 else 'events'} announced<br>in {calendar.month_name[month]}")
    source = replace_element_inner(source, "intro-date-list", render_glance(events, month))
    source = replace_element_inner(source, "month-label", f"{calendar.month_name[month]} {year}")
    source = replace_js_data(source, "fallbackEvents", events_all)
    source = update_json_ld(source, lambda graph: update_events_graph(graph, events))
    events_path.write_text(source, encoding="utf-8")

    action_path = root / "data" / "current-action.json"
    actions = json.loads(action_path.read_text(encoding="utf-8")) if action_path.exists() else {}
    ratified = actions.get("actions", {}).get(actions.get("defaultAction"), {}).get("type") == "contract_victory"
    home_path = root / "index.html"
    source = home_path.read_text(encoding="utf-8")
    if 'id="ratification-meetings"' in source:
        source = replace_element_inner(source, "ratification-meetings", render_meetings(events_all, ratified=ratified))
    hub_path = root / "2026-bargaining" / "index.html"
    if hub_path.exists():
        hub_source = hub_path.read_text(encoding="utf-8")
        if 'id="ratification-meetings"' in hub_source:
            hub_source = replace_element_inner(hub_source, "ratification-meetings", render_meetings(events_all, ratified=ratified))
            hub_path.write_text(hub_source, encoding="utf-8")
    if 'id="homepage-action"' in source:
        action = actions["actions"][actions["slots"]["homepageHero"]]
        source = replace_element_inner(source, "homepage-action", render_hero(action, root, fallback=actions.get("fallback")))
        source = replace_element_inner(source, "homepage-action-promo", render_promo(action))
    # Take one editorial lead and the next two stories in newsroom date order.
    # Pass the same selection to the visible cards and search metadata.
    home_news = [lead, *archive[:2]]
    home_events = homepage_events(calendar_data)
    source = replace_element_inner(source, "upcoming-events-container", render_home_events(home_events))
    source = replace_element_inner(source, "news-grid-container", render_home_news(home_news, images))
    source = update_json_ld(source, lambda graph: update_home_graph(graph, home_news, home_events))
    home_path.write_text(source, encoding="utf-8")

    return [home_path, news_path, events_path]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help=argparse.SUPPRESS)
    args = parser.parse_args()
    for path in build(args.root.resolve()):
        print(f"Wrote {path}")


if __name__ == "__main__":
    main()
