from __future__ import annotations

import os
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from src.sources.newsapi_source import NewsAPISource
from src.storage.cache import Cache


def _fake_response(payload: dict, status_code: int = 200):
    resp = MagicMock()
    resp.status_code = status_code
    resp.json.return_value = payload
    resp.raise_for_status = MagicMock()
    return resp


class TestNewsAPISourceConstruction(unittest.TestCase):
    def test_requires_api_key(self):
        with self.assertRaises(ValueError):
            NewsAPISource(api_key="")

    def test_name_is_newsapi(self):
        source = NewsAPISource(api_key="abc")
        self.assertEqual(source.name, "newsapi")


class TestNewsAPISourceRequestBuilding(unittest.TestCase):
    def setUp(self):
        self.session = MagicMock()
        self.source = NewsAPISource(api_key="KEY", session=self.session)

    def test_no_category_uses_everything_endpoint(self):
        self.session.get.return_value = _fake_response({"status": "ok", "articles": []})
        self.source.fetch(query="Trump", limit=5)
        args, kwargs = self.session.get.call_args
        self.assertEqual(args[0], NewsAPISource.EVERYTHING_URL)
        self.assertEqual(kwargs["params"]["q"], "Trump")
        self.assertEqual(kwargs["params"]["pageSize"], 5)
        self.assertEqual(kwargs["params"]["sortBy"], "publishedAt")
        self.assertNotIn("category", kwargs["params"])

    def test_valid_category_uses_top_headlines(self):
        self.session.get.return_value = _fake_response({"status": "ok", "articles": []})
        self.source.fetch(query="Trump", limit=3, category="business")
        args, kwargs = self.session.get.call_args
        self.assertEqual(args[0], NewsAPISource.TOP_HEADLINES_URL)
        self.assertEqual(kwargs["params"]["category"], "business")

    def test_invalid_category_falls_back_to_everything(self):
        self.session.get.return_value = _fake_response({"status": "ok", "articles": []})
        self.source.fetch(query="Trump", limit=3, category="not-a-real-category")
        args, _ = self.session.get.call_args
        self.assertEqual(args[0], NewsAPISource.EVERYTHING_URL)

    def test_page_size_clamped(self):
        self.session.get.return_value = _fake_response({"status": "ok", "articles": []})
        self.source.fetch(query="x", limit=500)
        _, kwargs = self.session.get.call_args
        self.assertEqual(kwargs["params"]["pageSize"], 100)


class TestNewsAPISourceParsing(unittest.TestCase):
    def setUp(self):
        self.session = MagicMock()
        self.source = NewsAPISource(api_key="KEY", session=self.session)

    def test_parses_articles(self):
        payload = {
            "status": "ok",
            "articles": [
                {
                    "title": "Trump arrives in Beijing",
                    "url": "https://example.com/a",
                    "description": "Summary.",
                    "publishedAt": "2026-05-14T08:30:00Z",
                    "author": "Jane Reporter",
                    "source": {"id": "bbc-news", "name": "BBC News"},
                }
            ],
        }
        self.session.get.return_value = _fake_response(payload)
        articles = self.source.fetch(query="Trump")
        self.assertEqual(len(articles), 1)
        article = articles[0]
        self.assertEqual(article.source, "newsapi")
        self.assertEqual(article.title, "Trump arrives in Beijing")
        self.assertEqual(article.url, "https://example.com/a")
        self.assertEqual(article.author, "Jane Reporter")
        self.assertEqual(article.category, "BBC News")
        self.assertIsNotNone(article.published_at)
        self.assertEqual(article.published_at.year, 2026)
        self.assertIsNone(article.content)

    def test_api_error_status_raises(self):
        self.session.get.return_value = _fake_response(
            {"status": "error", "message": "bad key"}
        )
        with self.assertRaises(RuntimeError):
            self.source.fetch(query="Trump")

    def test_invalid_publishedat_handled(self):
        payload = {
            "status": "ok",
            "articles": [{"title": "t", "url": "u", "publishedAt": "garbage"}],
        }
        self.session.get.return_value = _fake_response(payload)
        articles = self.source.fetch(query="x")
        self.assertIsNone(articles[0].published_at)


class TestNewsAPISourceCaching(unittest.TestCase):
    def setUp(self):
        fd, self.cache_path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.cache = Cache(db_path=self.cache_path, default_ttl=60)
        self.session = MagicMock()
        self.payload = {
            "status": "ok",
            "articles": [{
                "title": "t", "url": "https://x/a",
                "publishedAt": "2026-05-14T08:30:00Z",
                "source": {"name": "src"},
            }],
        }
        self.session.get.return_value = _fake_response(self.payload)
        self.source = NewsAPISource(
            api_key="KEY", session=self.session, cache=self.cache,
        )

    def tearDown(self):
        try:
            os.remove(self.cache_path)
        except OSError:
            pass

    def test_second_call_served_from_cache(self):
        self.source.fetch(query="Trump", limit=5)
        self.source.fetch(query="Trump", limit=5)
        self.assertEqual(self.session.get.call_count, 1)

    def test_different_query_bypasses_cache(self):
        self.source.fetch(query="Trump")
        self.source.fetch(query="Biden")
        self.assertEqual(self.session.get.call_count, 2)

    def test_api_key_not_part_of_cache_key(self):
        # Two sources with different api keys but same cache should share entries.
        other_source = NewsAPISource(
            api_key="OTHER_KEY", session=self.session, cache=self.cache,
        )
        self.source.fetch(query="Trump", limit=3)
        other_source.fetch(query="Trump", limit=3)
        self.assertEqual(self.session.get.call_count, 1)


if __name__ == "__main__":
    unittest.main()
