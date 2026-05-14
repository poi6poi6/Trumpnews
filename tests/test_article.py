from __future__ import annotations

import unittest
from datetime import datetime

from src.models.article import Article


class TestArticleFingerprint(unittest.TestCase):
    def test_url_lowercased_and_stripped(self):
        a = Article(source="x", title="t", url="HTTPS://Example.com/Path/")
        self.assertEqual(a.fingerprint(), "https://example.com/path")

    def test_query_string_removed(self):
        a = Article(source="x", title="t", url="https://x.com/page?utm=abc")
        self.assertEqual(a.fingerprint(), "https://x.com/page")

    def test_two_articles_same_url_share_fingerprint(self):
        a = Article(source="newsapi", title="A", url="https://x.com/p")
        b = Article(source="rss:bbc", title="B", url="https://x.com/p")
        self.assertEqual(a.fingerprint(), b.fingerprint())

    def test_missing_url_falls_back_to_title(self):
        a = Article(source="src", title="Hello", url="")
        self.assertEqual(a.fingerprint(), "src::hello")


class TestArticleEnrichment(unittest.TestCase):
    def test_unenriched_when_no_content(self):
        self.assertFalse(Article(source="s", title="t", url="u").is_enriched())

    def test_enriched_when_content_set(self):
        a = Article(source="s", title="t", url="u", content="full body text")
        self.assertTrue(a.is_enriched())

    def test_to_dict_serializes_datetime(self):
        a = Article(
            source="s", title="t", url="u",
            published_at=datetime(2026, 5, 14, 9, 0, 0),
        )
        data = a.to_dict()
        self.assertEqual(data["published_at"], "2026-05-14T09:00:00")
        self.assertNotIn("raw", data)


if __name__ == "__main__":
    unittest.main()
