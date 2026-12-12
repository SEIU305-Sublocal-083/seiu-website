"""Discover the site's checked-in WebP variants, without a build-time image library.

For a new image, encode proportional siblings such as name-480w.webp and
name-960w.webp, plus name-192.webp for the latest-news rail. For example:
convert name.webp -resize 480x -strip -quality 78 -define webp:method=6 name-480w.webp
"""

from __future__ import annotations

import re
import struct
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_IMAGE = "/images/card.webp"


def dimensions(path: Path) -> tuple[int, int]:
    """Read the canvas size from common news image headers, without decoding pixels."""
    with path.open("rb") as image:
        header = image.read(30)
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return struct.unpack_from(">II", header, 16)
    if header[8:16] == b"WEBPVP8 ":
        width, height = struct.unpack_from("<HH", header, 26)
        return width & 0x3fff, height & 0x3fff
    if header[8:16] == b"WEBPVP8L":
        packed, = struct.unpack_from("<I", header, 21)
        return (packed & 0x3fff) + 1, ((packed >> 14) & 0x3fff) + 1
    if header[8:16] == b"WEBPVP8X":
        return int.from_bytes(header[24:27], "little") + 1, int.from_bytes(header[27:30], "little") + 1
    raise ValueError(f"Expected a WebP or PNG image: {path}")


def image_data(url: str, root: Path = ROOT, *, backdrop: bool = False) -> dict:
    """Use only local, known-good variants. Preserve the original URL for all other images."""
    url = url or DEFAULT_IMAGE
    data = {"src": url, "srcset": "", "width": 1200, "height": 675, "thumb": url}
    if not re.fullmatch(r"/images/[\w.-]+\.(?:webp|png)", url):
        return data
    original = root / url.lstrip("/")
    if not original.is_file():
        return data

    data["width"], data["height"] = dimensions(original)
    thumbnail = original.with_name(f"{original.stem}-192.webp")
    if thumbnail.is_file():
        data["thumb"] = f"/images/{thumbnail.name}"
    variants = {}
    for sibling in original.parent.glob(f"{original.stem}-*w.webp"):
        match = re.fullmatch(r"(\d+)w", sibling.stem[len(original.stem) + 1:])
        if not match:
            continue
        width = int(match[1])
        if dimensions(sibling)[0] != width:
            raise ValueError(f"Responsive image width does not match filename: {sibling}")
        variants[width] = f"/images/{sibling.name}"
    if variants:
        if backdrop:
            variants[data["width"]] = url
        else:
            data["src"] = variants.get(960, url)
        data["srcset"] = ", ".join(f"{src} {width}w" for width, src in sorted(variants.items()))
    return data
