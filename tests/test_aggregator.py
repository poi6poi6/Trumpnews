from __future__ import annotations

import os
import tempfile
import unittest
from datetime import datetime
from unittest.mock import MagicMock

from src.models.article import Article
from src.processing.aggregator import NewsAggregator
from src.processing.cleaner import Cleaner
from src.scrapers.base import ArticleScraper
from src.sources.base import NewsSource
from src.storage.database import ArticleStorage


class _FakeSource(NewsSource):
    def __init__(self, name: str, articles):
        self._n = name
        self._a = articles

    @property
    def name(self) -> str:
        return self._n

    def fetch(self, query, limit=20, category=None):
        return list(self._a)


class _FailingSource(NewsSource):
    @property
    def name(self) -> str:
        return "broken"

    def fetch(self, query, limit=20, category=None):
        raise RuntimeError("boom")


class _PassthroughScraper(ArticleScraper):
    def __init__(self):
        self.calls = 0

    def enrich(self, article: Article) -> Article:
        self.calls += 1
        if not article.content:
            article.content = f"scraped:{article.url}"
        return article


def _article(url, source="newsapi", title="t"):
    return Article(source=source, title=title, url=url)


class TestNewsAggregator(unittest.TestCase):
    def setUp(self):
        fd, self.db_path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.storage = ArticleStorage(db_path=self.db_path)
        self.scraper = _PassthroughScraper()

    def tearDown(self):
        try:
            os.remove(self.db_path)
        except OSError:
            pass

    def test_requires_at_least_one_source(self):
        with self.assertRaises(ValueError):
            NewsAggregator(sources=[], scraper=self.scraper, storage=self.storage)

    def test_combines_articles_from_all_sources(self):
        s1 = _FakeSource("a", [_article("https://x/1"), _article("https://x/2")])
        s2 = _FakeSource("b", [_article("https://x/3")])
        agg = NewsAggregator(sources=[s1, s2], scraper=self.scraper, storage=self.storage)
        result = agg.run(query="t", enrich=False)
        self.assertEqual(len(result), 3)

    def test_dedupes_cross_source(self):
        same = _article("https://x/1")
        s1 = _FakeSource("a", [same])
        s2 = _FakeSource("b", [_article("https://x/1")])
        agg = NewsAggregator(sources=[s1, s2], scraper=self.scraper, storage=self.storage)
        result = agg.run(query="t", enrich=False)
        self.assertEqual(len(result), 1)

    def test_enrich_calls_scraper_for_each(self):
        s = _FakeSource("a", [_article("https://x/1"), _article("https://x/2")])
        agg = NewsAggregator(sources=[s], scraper=self.scraper, storage=self.storage)
        result = agg.run(query="t", enrich=True)
        self.assertEqual(self.scraper.calls, 2)
        self.assertTrue(all(a.content for a in result))

    def test_enrich_false_skips_scraper(self):
        s = _FakeSource("a", [_article("https://x/1")])
        agg = NewsAggregator(sources=[s], scraper=self.scraper, storage=self.storage)
        agg.run(query="t", enrich=False)
        self.assertEqual(self.scraper.calls, 0)

    def test_results_persisted_to_storage(self):
        s = _FakeSource("a", [_article("https://x/1"), _article("https://x/2")])
        agg = NewsAggregator(sources=[s], scraper=self.scraper, storage=self.storage)
        agg.run(query="t", enrich=False)
        self.assertEqual(self.storage.count(), 2)

    def test_failing_source_does_not_break_pipeline(self):
        good = _FakeSource("a", [_article("https://x/1")])
        bad = _FailingSource()
        agg = NewsAggregator(sources=[good, bad], scraper=self.scraper, storage=self.storage)
        result = agg.run(query="t", enrich=False)
        self.assertEqual(len(result), 1)

    def test_sources_override_uses_provided_subset(self):
        s1 = _FakeSource("a", [_article("https://x/1")])
        s2 = _FakeSource("b", [_article("https://x/2")])
        agg = NewsAggregator(sources=[s1, s2], scraper=self.scraper, storage=self.storage)
        result = agg.run(query="t", enrich=False, sources=[s1])
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].url, "https://x/1")

    def test_progress_callback_invoked(self):
        seen = []
        s = _FakeSource("a", [_article("https://x/1"), _article("https://x/2")])
        agg = NewsAggregator(sources=[s], scraper=self.scraper, storage=self.storage)
        agg.run(
            query="t", enrich=True,
            on_progress=lambda url, i, total: seen.append((url, i, total)),
        )
        self.assertEqual(len(seen), 2)
        self.assertEqual(seen[0][1:], (1, 2))
        self.assertEqual(seen[1][1:], (2, 2))


if __name__ == "__main__":
    unittest.main()
