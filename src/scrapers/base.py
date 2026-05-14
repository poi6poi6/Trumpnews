from __future__ import annotations

from abc import ABC, abstractmethod

from src.models.article import Article


class ArticleScraper(ABC):
    @abstractmethod
    def enrich(self, article: Article) -> Article:
        ...
