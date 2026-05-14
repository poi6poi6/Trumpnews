from __future__ import annotations

import logging
from typing import Callable, List, Optional

from src.models.article import Article
from src.processing.cleaner import Cleaner
from src.scrapers.base import ArticleScraper
from src.sources.base import NewsSource
from src.storage.database import ArticleStorage

logger = logging.getLogger(__name__)

ProgressCallback = Callable[[str, int, int], None]


class NewsAggregator:
    def __init__(
        self,
        sources: List[NewsSource],
        scraper: ArticleScraper,
        storage: ArticleStorage,
        cleaner: Optional[Cleaner] = None,
    ) -> None:
        if not sources:
            raise ValueError("at least one NewsSource is required")
        self._sources = sources
        self._scraper = scraper
        self._storage = storage
        self._cleaner = cleaner or Cleaner()

    @property
    def sources(self) -> List[NewsSource]:
        return list(self._sources)

    @property
    def storage(self) -> ArticleStorage:
        return self._storage

    def run(
        self,
        query: str,
        limit_per_source: int = 20,
        category: Optional[str] = None,
        enrich: bool = True,
        on_progress: Optional[ProgressCallback] = None,
        sources: Optional[List[NewsSource]] = None,
    ) -> List[Article]:
        active_sources = sources if sources is not None else self._sources
        collected: List[Article] = []
        for source in active_sources:
            try:
                fetched = source.fetch(
                    query=query, limit=limit_per_source, category=category
                )
                logger.info("source %s returned %d articles", source.name, len(fetched))
                collected.extend(fetched)
            except Exception as exc:
                logger.warning("source %s failed: %s", source.name, exc)

        collected = self._cleaner.dedupe(collected)
        total = len(collected)

        if enrich:
            enriched: List[Article] = []
            for idx, article in enumerate(collected, start=1):
                if on_progress:
                    on_progress(article.url, idx, total)
                enriched.append(self._scraper.enrich(article))
            collected = enriched

        collected = [self._cleaner.normalize(a) for a in collected]

        for article in collected:
            self._storage.save(article)

        return collected
