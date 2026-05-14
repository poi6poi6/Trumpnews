from __future__ import annotations

import logging
from datetime import datetime
from typing import List, Optional

import feedparser

from src.models.article import Article
from src.sources.base import NewsSource

logger = logging.getLogger(__name__)


class RSSSource(NewsSource):
    """Fetches articles from an RSS/Atom feed.

    Filters by case-insensitive substring match against title/summary.
    Multiple instances can be combined to aggregate from many feeds.
    """

    def __init__(self, feed_url: str, feed_name: Optional[str] = None) -> None:
        if not feed_url:
            raise ValueError("feed_url is required")
        self._feed_url = feed_url
        self._feed_name = feed_name or self._derive_name(feed_url)

    @property
    def name(self) -> str:
        return f"rss:{self._feed_name}"

    def fetch(
        self,
        query: str,
        limit: int = 20,
        category: Optional[str] = None,
    ) -> List[Article]:
        parsed = feedparser.parse(self._feed_url)
        if parsed.bozo and not parsed.entries:
            logger.warning("RSS parse failed for %s: %s", self._feed_url, parsed.bozo_exception)
            return []

        needle = (query or "").strip().lower()
        articles: List[Article] = []
        for entry in parsed.entries:
            if needle and not self._matches(entry, needle):
                continue
            articles.append(self._to_article(entry))
            if len(articles) >= limit:
                break
        return articles

    @staticmethod
    def _matches(entry: dict, needle: str) -> bool:
        haystack_parts = [
            entry.get("title", ""),
            entry.get("summary", ""),
            entry.get("description", ""),
        ]
        haystack = " ".join(haystack_parts).lower()
        return needle in haystack

    def _to_article(self, entry: dict) -> Article:
        published = self._extract_published(entry)
        return Article(
            source=self.name,
            title=entry.get("title", ""),
            url=entry.get("link", ""),
            description=entry.get("summary", "") or entry.get("description", ""),
            published_at=published,
            author=entry.get("author"),
            content=None,
            category=self._feed_name,
            raw=dict(entry) if hasattr(entry, "keys") else {},
        )

    @staticmethod
    def _extract_published(entry: dict) -> Optional[datetime]:
        for field in ("published_parsed", "updated_parsed"):
            value = entry.get(field)
            if value:
                try:
                    return datetime(*value[:6])
                except (TypeError, ValueError):
                    continue
        return None

    @staticmethod
    def _derive_name(url: str) -> str:
        from urllib.parse import urlparse
        host = urlparse(url).hostname or "feed"
        return host.replace("www.", "").split(".")[0]
