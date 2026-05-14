from __future__ import annotations

import unittest
from datetime import datetime

from src.models.article import Article
from src.processing.cleaner import Cleaner


class TestCleanerDedupe(unittest.TestCase):
    def setUp(self):
        self.cleaner = Cleaner()

    def test_removes_exact_url_duplicates(self):
        a = Article(source="newsapi", title="x", url="https://a/1")
        b = Article(source="rss:bbc", title="x", url="https://a/1")
        c = Article(source="rss:nyt", title="y", url="https://a/2")
        result = self.cleaner.dedupe([a, b, c])
        self.assertEqual(len(result), 2)

    def test_normalises_trailing_slash_and_case(self):
        a = Article(source="s", title="t", url="https://X.com/Path/")
        b = Article(source="s", title="t", url="HTTPS://x.com/path")
        result = self.cleaner.dedupe([a, b])
        self.assertEqual(len(result), 1)

    def test_preserves_order(self):
        articles = [
            Article(source="s", title="First", url="https://a/1"),
            Article(source="s", title="Second", url="https://a/2"),
            Article(source="s", title="Third", url="https://a/1"),
        ]
        result = self.cleaner.dedupe(articles)
        self.assertEqual([a.title for a in result], ["First", "Second"])


class TestCleanerNormalize(unittest.TestCase):
    def setUp(self):
        self.cleaner = Cleaner()

    def test_collapses_whitespace(self):
        self.assertEqual(self.cleaner.clean_text("hello   world\n\nfoo"), "hello world foo")

    def test_none_becomes_empty(self):
        self.assertEqual(self.cleaner.clean_text(None), "")

    def test_normalize_article_fields(self):
        article = Article(
            source="s",
            title="  Trump   arrives  ",
            url="u",
            description="A\n  long\tdesc.",
            content="line one\n   line   two",
            author="  Jane   ",
        )
        result = self.cleaner.normalize(article)
        self.assertEqual(result.title, "Trump arrives")
        self.assertEqual(result.description, "A long desc.")
        self.assertEqual(result.content, "line one line two")
        self.assertEqual(result.author, "Jane")


if __name__ == "__main__":
    unittest.main()
