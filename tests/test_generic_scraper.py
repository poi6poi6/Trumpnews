from __future__ import annotations

import os
import tempfile
import unittest
from unittest.mock import MagicMock

from bs4 import BeautifulSoup

from src.models.article import Article
from src.scrapers.generic_scraper import GenericScraper
from src.storage.cache import Cache


FIXTURE_HTML = """
<!doctype html>
<html>
<head>
    <meta name="author" content="Jane Reporter">
    <meta property="article:published_time" content="2026-05-14T08:30:00Z">
    <title>Trump arrives in Beijing</title>
</head>
<body>
    <article>
        <h1>Trump arrives in Beijing</h1>
        <p>President Trump touched down in Beijing on Thursday for high-stakes trade talks.</p>
        <p>The visit comes amid escalating tensions over tariffs and Taiwan.</p>
        <p>Short</p>
    </article>
</body>
</html>
"""

HTML_WITHOUT_META = """
<html><body>
<div class="byline-author">By Sam Writer</div>
<time datetime="2026-04-01T12:00:00Z">April 1</time>
<p>This is a paragraph of substantial length that should be picked up.</p>
</body></html>
"""


class TestGenericScraperExtraction(unittest.TestCase):
    def setUp(self):
        self.scraper = GenericScraper()
        self.soup = BeautifulSoup(FIXTURE_HTML, "html.parser")

    def test_extract_content_uses_article_tag(self):
        content = self.scraper.extract_content(self.soup)
        self.assertIn("Beijing on Thursday", content)
        self.assertIn("tariffs and Taiwan", content)
        self.assertNotIn("Short", content)

    def test_extract_author_from_meta(self):
        author = self.scraper.extract_author(self.soup)
        self.assertEqual(author, "Jane Reporter")

    def test_extract_date_from_meta(self):
        date = self.scraper.extract_date(self.soup)
        self.assertIsNotNone(date)
        self.assertEqual(date.year, 2026)
        self.assertEqual(date.month, 5)

    def test_fallback_to_byline_class(self):
        soup = BeautifulSoup(HTML_WITHOUT_META, "html.parser")
        self.assertEqual(self.scraper.extract_author(soup), "By Sam Writer")

    def test_fallback_to_time_tag(self):
        soup = BeautifulSoup(HTML_WITHOUT_META, "html.parser")
        date = self.scraper.extract_date(soup)
        self.assertIsNotNone(date)
        self.assertEqual(date.month, 4)


class TestGenericScraperEnrich(unittest.TestCase):
    def setUp(self):
        self.session = MagicMock()
        self.session.get.return_value = MagicMock(
            text=FIXTURE_HTML,
            raise_for_status=MagicMock(),
        )
        self.scraper = GenericScraper(session=self.session)

    def test_enrich_fills_missing_fields(self):
        article = Article(
            source="newsapi",
            title="Trump arrives",
            url="https://example.com/a",
            description="...",
        )
        result = self.scraper.enrich(article)
        self.assertEqual(result.author, "Jane Reporter")
        self.assertIsNotNone(result.content)
        self.assertIn("Beijing", result.content)
        self.assertIsNotNone(result.published_at)

    def test_enrich_preserves_existing_values(self):
        article = Article(
            source="rss:bbc",
            title="t", url="https://example.com/a",
            content="pre-existing content",
            author="Original Author",
        )
        result = self.scraper.enrich(article)
        self.assertEqual(result.content, "pre-existing content")
        self.assertEqual(result.author, "Original Author")

    def test_enrich_skips_without_url(self):
        article = Article(source="s", title="t", url="")
        result = self.scraper.enrich(article)
        self.assertIsNone(result.content)
        self.session.get.assert_not_called()

    def test_network_error_returns_article_unchanged(self):
        import requests
        self.session.get.side_effect = requests.ConnectionError("offline")
        article = Article(source="s", title="t", url="https://x/y")
        result = self.scraper.enrich(article)
        self.assertIsNone(result.content)


class TestGenericScraperCaching(unittest.TestCase):
    def setUp(self):
        fd, self.cache_path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.cache = Cache(db_path=self.cache_path, default_ttl=60)
        self.session = MagicMock()
        self.session.get.return_value = MagicMock(
            text=FIXTURE_HTML, raise_for_status=MagicMock(),
        )
        self.scraper = GenericScraper(session=self.session, cache=self.cache)

    def tearDown(self):
        try:
            os.remove(self.cache_path)
        except OSError:
            pass

    def test_same_url_fetched_once(self):
        article1 = Article(source="s", title="t", url="https://example.com/a")
        article2 = Article(source="s", title="t", url="https://example.com/a")
        self.scraper.enrich(article1)
        self.scraper.enrich(article2)
        self.assertEqual(self.session.get.call_count, 1)

    def test_different_urls_fetched_separately(self):
        self.scraper.enrich(Article(source="s", title="t", url="https://example.com/a"))
        self.scraper.enrich(Article(source="s", title="t", url="https://example.com/b"))
        self.assertEqual(self.session.get.call_count, 2)


if __name__ == "__main__":
    unittest.main()
