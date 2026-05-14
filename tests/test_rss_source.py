from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from src.sources.rss_source import RSSSource


def _make_entry(title, link, summary="", author=None, published=None):
    d = {"title": title, "link": link, "summary": summary}
    if author:
        d["author"] = author
    if published:
        d["published_parsed"] = published
    return d


def _make_feed(entries, bozo=0):
    return SimpleNamespace(entries=entries, bozo=bozo, bozo_exception=None)


class TestRSSSource(unittest.TestCase):
    def test_requires_feed_url(self):
        with self.assertRaises(ValueError):
            RSSSource(feed_url="")

    def test_name_includes_derived_host(self):
        source = RSSSource(feed_url="https://www.bbc.co.uk/feed.xml")
        self.assertEqual(source.name, "rss:bbc")

    def test_explicit_name_used(self):
        source = RSSSource(feed_url="https://x.com/feed", feed_name="myfeed")
        self.assertEqual(source.name, "rss:myfeed")

    @patch("src.sources.rss_source.feedparser.parse")
    def test_keyword_filter(self, mock_parse):
        mock_parse.return_value = _make_feed([
            _make_entry("Trump arrives in Beijing", "https://a/1", "summary"),
            _make_entry("Weather forecast", "https://a/2", "rain"),
            _make_entry("Biden delivers speech", "https://a/3", "trump tariffs mentioned"),
        ])
        source = RSSSource(feed_url="https://x/feed", feed_name="test")
        articles = source.fetch(query="trump", limit=10)
        self.assertEqual(len(articles), 2)
        titles = [a.title for a in articles]
        self.assertIn("Trump arrives in Beijing", titles)
        self.assertIn("Biden delivers speech", titles)

    @patch("src.sources.rss_source.feedparser.parse")
    def test_limit_respected(self, mock_parse):
        mock_parse.return_value = _make_feed([
            _make_entry(f"Trump story {i}", f"https://a/{i}") for i in range(20)
        ])
        source = RSSSource(feed_url="https://x/feed", feed_name="test")
        articles = source.fetch(query="trump", limit=5)
        self.assertEqual(len(articles), 5)

    @patch("src.sources.rss_source.feedparser.parse")
    def test_published_parsed_converted(self, mock_parse):
        mock_parse.return_value = _make_feed([
            _make_entry(
                "Trump story", "https://a/1",
                published=(2026, 5, 14, 9, 30, 0, 0, 0, 0),
            )
        ])
        source = RSSSource(feed_url="https://x/feed", feed_name="test")
        articles = source.fetch(query="trump", limit=1)
        self.assertEqual(articles[0].published_at.year, 2026)
        self.assertEqual(articles[0].published_at.month, 5)

    @patch("src.sources.rss_source.feedparser.parse")
    def test_empty_query_returns_all(self, mock_parse):
        mock_parse.return_value = _make_feed([
            _make_entry("anything", "https://a/1"),
        ])
        source = RSSSource(feed_url="https://x/feed", feed_name="test")
        articles = source.fetch(query="", limit=5)
        self.assertEqual(len(articles), 1)


if __name__ == "__main__":
    unittest.main()
