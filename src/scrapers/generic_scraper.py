from __future__ import annotations

import logging
from datetime import datetime
from typing import Optional

import requests
from bs4 import BeautifulSoup

from src.models.article import Article
from src.scrapers.base import ArticleScraper
from src.storage.cache import Cache

logger = logging.getLogger(__name__)


class GenericScraper(ArticleScraper):
    DEFAULT_USER_AGENT = (
        "Mozilla/5.0 (Educational News Aggregator for university coursework)"
    )

    AUTHOR_META = [
        ("name", "author"),
        ("property", "article:author"),
        ("name", "byl"),
        ("name", "sailthru.author"),
    ]

    DATE_META = [
        ("property", "article:published_time"),
        ("name", "article:published_time"),
        ("name", "pubdate"),
        ("name", "publishdate"),
        ("property", "og:article:published_time"),
        ("name", "date"),
        ("name", "dc.date"),
    ]

    def __init__(
        self,
        timeout: int = 10,
        user_agent: Optional[str] = None,
        session: Optional[requests.Session] = None,
        cache: Optional[Cache] = None,
        cache_ttl: int = 86400,
    ) -> None:
        self._timeout = timeout
        self._headers = {"User-Agent": user_agent or self.DEFAULT_USER_AGENT}
        self._session = session or requests.Session()
        self._cache = cache
        self._cache_ttl = int(cache_ttl)

    def enrich(self, article: Article) -> Article:
        if not article.url:
            return article
        try:
            html = self._fetch(article.url)
        except requests.RequestException as exc:
            logger.warning("scrape failed for %s: %s", article.url, exc)
            return article

        soup = BeautifulSoup(html, "html.parser")
        if not article.content:
            article.content = self.extract_content(soup)
        if not article.author:
            article.author = self.extract_author(soup)
        if not article.published_at:
            article.published_at = self.extract_date(soup)
        return article

    def _fetch(self, url: str) -> str:
        if self._cache is not None:
            cache_key = Cache.make_key("html", url)
            cached = self._cache.get(cache_key)
            if cached is not None:
                return cached
        resp = self._session.get(url, headers=self._headers, timeout=self._timeout)
        resp.raise_for_status()
        html = resp.text
        if self._cache is not None:
            self._cache.set(Cache.make_key("html", url), html, ttl=self._cache_ttl)
        return html

    @staticmethod
    def extract_content(soup: BeautifulSoup) -> Optional[str]:
        article_tag = soup.find("article")
        paragraphs = article_tag.find_all("p") if article_tag else soup.find_all("p")
        chunks = [p.get_text(strip=True) for p in paragraphs]
        chunks = [c for c in chunks if c and len(c) > 20]
        text = "\n".join(chunks)
        return text or None

    def extract_author(self, soup: BeautifulSoup) -> Optional[str]:
        for attr, value in self.AUTHOR_META:
            meta = soup.find("meta", attrs={attr: value})
            if meta and meta.get("content"):
                return meta["content"].strip()
        for tag in soup.find_all(["span", "div", "a", "p"]):
            classes = tag.get("class") or []
            joined = " ".join(classes).lower()
            if "byline" in joined or "author" in joined:
                text = tag.get_text(strip=True)
                if text and 1 < len(text) < 120:
                    return text
        return None

    def extract_date(self, soup: BeautifulSoup) -> Optional[datetime]:
        for attr, value in self.DATE_META:
            meta = soup.find("meta", attrs={attr: value})
            if meta and meta.get("content"):
                parsed = self._parse_iso(meta["content"])
                if parsed:
                    return parsed
        time_tag = soup.find("time")
        if time_tag and time_tag.get("datetime"):
            parsed = self._parse_iso(time_tag["datetime"])
            if parsed:
                return parsed
        return None

    @staticmethod
    def _parse_iso(value: str) -> Optional[datetime]:
        if not value:
            return None
        try:
            return datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
