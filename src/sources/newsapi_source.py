from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

import requests

from src.models.article import Article
from src.sources.base import NewsSource
from src.storage.cache import Cache


class NewsAPISource(NewsSource):
    EVERYTHING_URL = "https://newsapi.org/v2/everything"
    TOP_HEADLINES_URL = "https://newsapi.org/v2/top-headlines"
    VALID_CATEGORIES = {
        "business", "entertainment", "general",
        "health", "science", "sports", "technology",
    }

    def __init__(
        self,
        api_key: str,
        language: str = "en",
        timeout: int = 10,
        session: Optional[requests.Session] = None,
        cache: Optional[Cache] = None,
        cache_ttl: int = 600,
    ) -> None:
        if not api_key:
            raise ValueError("NewsAPI api_key is required")
        self._api_key = api_key
        self._language = language
        self._timeout = timeout
        self._session = session or requests.Session()
        self._cache = cache
        self._cache_ttl = int(cache_ttl)

    @property
    def name(self) -> str:
        return "newsapi"

    def fetch(
        self,
        query: str,
        limit: int = 20,
        category: Optional[str] = None,
    ) -> List[Article]:
        endpoint, params = self._build_request(query, limit, category)

        cache_key = None
        if self._cache is not None:
            cache_params = {k: v for k, v in params.items() if k != "apiKey"}
            cache_key = Cache.make_key("newsapi", endpoint, cache_params)
            cached = self._cache.get(cache_key)
            if cached is not None:
                return [self._to_article(a) for a in cached]

        resp = self._session.get(endpoint, params=params, timeout=self._timeout)
        resp.raise_for_status()
        data = resp.json()
        if data.get("status") != "ok":
            raise RuntimeError(f"NewsAPI error: {data.get('message', 'unknown')}")
        articles_payload = data.get("articles", [])
        if self._cache is not None and cache_key is not None:
            self._cache.set(cache_key, articles_payload, ttl=self._cache_ttl)
        return [self._to_article(a) for a in articles_payload]

    def _build_request(
        self,
        query: str,
        limit: int,
        category: Optional[str],
    ) -> tuple[str, Dict[str, Any]]:
        page_size = max(1, min(limit, 100))
        if category and category.lower() in self.VALID_CATEGORIES:
            params: Dict[str, Any] = {
                "q": query,
                "pageSize": page_size,
                "category": category.lower(),
                "language": self._language,
                "apiKey": self._api_key,
            }
            return self.TOP_HEADLINES_URL, params

        params = {
            "q": query,
            "pageSize": page_size,
            "language": self._language,
            "sortBy": "publishedAt",
            "apiKey": self._api_key,
        }
        return self.EVERYTHING_URL, params

    def _to_article(self, payload: Dict[str, Any]) -> Article:
        published = self._parse_iso(payload.get("publishedAt"))
        source_obj = payload.get("source") or {}
        return Article(
            source=self.name,
            title=payload.get("title") or "",
            url=payload.get("url") or "",
            description=payload.get("description") or "",
            published_at=published,
            author=payload.get("author"),
            content=None,
            category=source_obj.get("name"),
            raw=payload,
        )

    @staticmethod
    def _parse_iso(value: Optional[str]) -> Optional[datetime]:
        if not value:
            return None
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
