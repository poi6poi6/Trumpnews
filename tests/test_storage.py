from __future__ import annotations

import os
import tempfile
import unittest
from datetime import datetime

from src.models.article import Article
from src.storage.database import ArticleStorage


class TestArticleStorage(unittest.TestCase):
    def setUp(self):
        fd, self.db_path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.storage = ArticleStorage(db_path=self.db_path)

    def tearDown(self):
        try:
            os.remove(self.db_path)
        except OSError:
            pass

    def _make_article(self, url="https://x.com/a", source="newsapi") -> Article:
        return Article(
            source=source,
            title="Trump article",
            url=url,
            description="desc",
            published_at=datetime(2026, 5, 14, 9, 0, 0),
            author="Author",
            content="full content",
            category="Politics",
        )

    def test_save_new_returns_true(self):
        self.assertTrue(self.storage.save(self._make_article()))

    def test_save_duplicate_returns_false(self):
        self.storage.save(self._make_article())
        self.assertFalse(self.storage.save(self._make_article()))

    def test_count_reflects_inserts(self):
        self.storage.save(self._make_article(url="https://x.com/a"))
        self.storage.save(self._make_article(url="https://x.com/b"))
        self.storage.save(self._make_article(url="https://x.com/a"))
        self.assertEqual(self.storage.count(), 2)

    def test_dedup_across_sources_same_url(self):
        self.storage.save(self._make_article(source="newsapi"))
        self.storage.save(self._make_article(source="rss:bbc"))
        self.assertEqual(self.storage.count(), 1)

    def test_all_returns_inserted_articles(self):
        original = self._make_article()
        self.storage.save(original)
        rows = self.storage.all()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].title, original.title)
        self.assertEqual(rows[0].author, "Author")
        self.assertEqual(rows[0].published_at, original.published_at)

    def test_by_source_filter(self):
        self.storage.save(self._make_article(url="https://x.com/a", source="newsapi"))
        self.storage.save(self._make_article(url="https://x.com/b", source="rss:bbc"))
        self.storage.save(self._make_article(url="https://x.com/c", source="rss:bbc"))
        self.assertEqual(len(self.storage.by_source("rss:bbc")), 2)
        self.assertEqual(len(self.storage.by_source("newsapi")), 1)

    def test_clear_empties_table(self):
        self.storage.save(self._make_article())
        self.storage.clear()
        self.assertEqual(self.storage.count(), 0)

    def test_save_many_counts_new_only(self):
        a = self._make_article(url="https://x.com/a")
        b = self._make_article(url="https://x.com/b")
        first = self.storage.save_many([a, b])
        second = self.storage.save_many([a, b])
        self.assertEqual(first, 2)
        self.assertEqual(second, 0)


if __name__ == "__main__":
    unittest.main()
