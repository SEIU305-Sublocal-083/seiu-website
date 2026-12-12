"""Close explicitly dated promotions without unpublishing archival pages."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from public_pages import public_html_paths


def deadline(value: str) -> datetime:
    """Require the same explicit instant in Python and the browser."""
    if not isinstance(value, str) or not re.fullmatch(
        r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:Z|[+-]\d{2}:\d{2})", value
    ):
        raise ValueError(f"Expected an ISO timestamp with seconds and a UTC offset, got {value!r}")
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


# The author supplies both versions. Only replace a complete, non-nested pair.
BLOCK = re.compile(
    r'<div data-expires-at="([^"]+)">(?:(?!</?div\b).)*?'
    r'<template data-after-expiry>((?:(?!</?template\b).)*)</template>\s*</div>',
    re.DOTALL,
)
SCRIPT = '<script defer src="/js/expire-promotions.js"></script>'


def expired_pages(root: Path, now: datetime) -> dict[Path, str]:
    changes = {}
    for path in public_html_paths(root):
        source = path.read_text(encoding="utf-8")
        if "data-expires-at=" not in source:
            continue

        def replace(match: re.Match) -> str:
            timestamp, closed = match.groups()
            if not closed.strip():
                raise ValueError(f"Missing closed message in {path}")
            return closed.strip() if now >= deadline(timestamp) else match.group()

        updated, count = BLOCK.subn(replace, source)
        if count != source.count("data-expires-at=") or count != source.count("<template data-after-expiry>"):
            raise ValueError(f"Malformed or nested expiration blocks in {path}")
        if updated != source:
            if "data-expires-at=" not in updated:
                updated = re.sub(r"(?m)^[ \t]*" + re.escape(SCRIPT) + r"[ \t]*\n?", "", updated)
            changes[path] = updated
    return changes


def expire_news(news: list[dict], now: datetime) -> list[str]:
    changed = []
    for item in news:
        if item.get("status", "published") != "published" or "promotion" not in item:
            continue
        promo = item["promotion"]
        if now >= deadline(promo["expiresAt"]):
            item["featured"] = False
            for field in ("title", "description"):
                if field in promo:
                    item[field] = promo[field]
            del item["promotion"]
            changed.append(item["url"])
    return changed


def expire_campaign(payload: dict, now: datetime) -> list[str]:
    """Use the editor-approved evergreen fallback for any expired live slot."""
    changed = []
    for group, keys in ((payload, ["defaultAction"]), (payload["slots"], list(payload["slots"]))):
        for key in keys:
            action = payload["actions"][group[key]]
            until = action.get("visibility", {}).get("until")
            # Existing action visibility includes its final second.
            if until and now > deadline(until):
                fallback = payload["fallback"]
                if fallback.get("visibility") or payload["actions"].get(fallback["slug"]) != fallback:
                    raise ValueError("Campaign expiration needs a matching evergreen fallback action")
                group[key] = fallback["slug"]
                changed.append(key)
    return changed
