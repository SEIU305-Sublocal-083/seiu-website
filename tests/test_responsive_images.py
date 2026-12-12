import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import generate_static_content as static  # noqa: E402
from homepage_action import render_hero  # noqa: E402
from responsive_images import dimensions, image_data  # noqa: E402


def photo(name):
    return "/images/" + next((ROOT / "images").glob(f"*-{name}.webp")).name


class ResponsiveImageTests(unittest.TestCase):
    def test_recent_photos_have_smaller_variants_and_rail_thumbnails(self):
        for name, size in (
            ("austin-hall-college-of-business", (1368, 912)),
            ("osu-memorial-union", (1600, 900)),
            ("kerr-administration-sunset", (1200, 630)),
        ):
            with self.subTest(name=name):
                url = photo(name)
                image = image_data(url)
                self.assertEqual((image["width"], image["height"]), size)
                self.assertTrue(image["src"].endswith("-960w.webp"))
                self.assertTrue(image["thumb"].endswith("-192.webp"))
                self.assertEqual(dimensions(ROOT / image["thumb"].lstrip("/"))[0], 192)
                widths = []
                for candidate in image["srcset"].split(", "):
                    path, descriptor = candidate.split()
                    variant = ROOT / path.lstrip("/")
                    width, height = dimensions(variant)
                    self.assertEqual(descriptor, f"{width}w")
                    self.assertAlmostEqual(height, width * size[1] / size[0], delta=0.5)
                    self.assertLess(variant.stat().st_size, (ROOT / url.lstrip("/")).stat().st_size)
                    widths.append(width)
                self.assertEqual(widths, [480, 768, 960, 1200])

    def test_static_and_browser_news_share_the_same_image_details(self):
        article = {"image": photo("austin-hall-college-of-business"), "title": "Example",
                   "publishedAt": "2026-10-01", "url": "/news/example.html"}
        images = static.news_images([article, article])
        self.assertEqual(len(images), 1)
        source = static.replace_js_data("const newsImages = {};", "newsImages", images)
        image = json.loads(source.removeprefix("const newsImages = ").removesuffix(";"))[article["image"]]
        self.assertIn(f'src="{image["thumb"]}"', static.render_latest([article], images))
        for markup in (
            static.render_news_lead(article, images),
            static.render_story_card(article, images),
            static.render_home_news([article], images),
        ):
            self.assertIn(f'src="{image["src"]}"', markup)
            self.assertIn(f'srcset="{image["srcset"]}"', markup)
            self.assertIn('width="1368" height="912"', markup)
        browser = (ROOT / "news.html").read_text(encoding="utf-8")
        self.assertIn(f'sizes="{static.LEAD_SIZES}"', static.render_news_lead(article, images))
        self.assertIn(f'sizes="{static.GRID_SIZES}"', browser)

    def test_hero_keeps_original_and_load_priority_with_or_without_siblings(self):
        action = json.loads((ROOT / "data/current-action.json").read_text())["fallback"]
        url = photo("damien-speaks")
        action["image"] = {"src": url, "width": 2560, "height": 1707}
        backdrop = render_hero(action).split(">", 1)[0]
        self.assertIn(f'src="{url}"', backdrop)
        self.assertIn('sizes="100vw"', backdrop)
        self.assertIn('fetchpriority="high"', backdrop)
        self.assertIn("-960w.webp 960w", backdrop)
        self.assertIn(f"{url} 2560w", backdrop)
        action["image"]["src"] = "/images/future-photo.webp"
        self.assertNotIn("srcset", render_hero(action))

    def test_filename_must_match_actual_width(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "images").mkdir()
            original = (ROOT / photo("kerr-administration-sunset").lstrip("/")).read_bytes()
            (root / "images/example.webp").write_bytes(original)
            (root / "images/example-480w.webp").write_bytes(original)
            with self.assertRaisesRegex(ValueError, "width does not match"):
                image_data("/images/example.webp", root)


if __name__ == "__main__":
    unittest.main()
