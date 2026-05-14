from __future__ import annotations

import unittest
from datetime import datetime, timedelta

from src.models.article import Article
from src.visualization.charts import Visualizer


def _article(source="newsapi", author="A", days_ago=0):
    return Article(
        source=source, title="t", url="https://x/" + str(id(object())),
        author=author,
        published_at=datetime.utcnow() - timedelta(days=days_ago),
    )


class TestVisualizer(unittest.TestCase):
    def setUp(self):
        self.viz = Visualizer()

    def test_source_distribution_handles_empty(self):
        fig = self.viz.source_distribution([])
        self.assertEqual(len(fig.axes), 1)

    def test_source_distribution_counts_sources(self):
        articles = [_article(source="newsapi"), _article(source="newsapi"),
                    _article(source="rss:bbc")]
        fig = self.viz.source_distribution(articles)
        self.assertEqual(len(fig.axes), 1)

    def test_timeline_handles_no_dates(self):
        articles = [Article(source="s", title="t", url="https://x/1")]
        fig = self.viz.timeline(articles)
        self.assertEqual(len(fig.axes), 1)

    def test_timeline_uses_days_window(self):
        articles = [_article(days_ago=0), _article(days_ago=1), _article(days_ago=20)]
        fig = self.viz.timeline(articles, days=7)
        ax = fig.axes[0]
        self.assertIn("7 days", ax.get_title())

    def test_top_authors_handles_empty(self):
        fig = self.viz.top_authors([])
        self.assertEqual(len(fig.axes), 1)

    def test_top_authors_limited_by_n(self):
        articles = [_article(author=f"A{i}") for i in range(20)]
        fig = self.viz.top_authors(articles, top_n=5)
        ax = fig.axes[0]
        self.assertIn("Top 5", ax.get_title())


if __name__ == "__main__":
    unittest.main()
