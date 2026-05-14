from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Any, Dict, Optional

import yaml

from src.processing.aggregator import NewsAggregator
from src.processing.cleaner import Cleaner
from src.scrapers.generic_scraper import GenericScraper
from src.sources.base import NewsSource
from src.sources.newsapi_source import NewsAPISource
from src.sources.rss_source import RSSSource
from src.storage.cache import Cache
from src.storage.database import ArticleStorage


def load_config(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def build_aggregator(config: Dict[str, Any]) -> NewsAggregator:
    newsapi_cfg = config.get("newsapi", {}) or {}
    scraper_cfg = config.get("scraper", {}) or {}
    storage_cfg = config.get("storage", {}) or {}
    cache_cfg = config.get("cache", {}) or {}

    cache: Optional[Cache] = None
    if cache_cfg.get("enabled"):
        cache = Cache(db_path=cache_cfg.get("db_path", "cache.db"))

    sources: list[NewsSource] = []

    api_key = newsapi_cfg.get("api_key", "")
    if api_key and api_key != "YOUR_NEWSAPI_KEY_HERE":
        sources.append(
            NewsAPISource(
                api_key=api_key,
                language=newsapi_cfg.get("language", "en"),
                timeout=scraper_cfg.get("timeout", 10),
                cache=cache,
                cache_ttl=int(cache_cfg.get("api_ttl", 600)),
            )
        )
    else:
        print("[warn] NewsAPI key not set in config.yaml; skipping NewsAPISource.")

    for feed in config.get("rss_feeds", []) or []:
        url = feed.get("url")
        if not url:
            continue
        sources.append(RSSSource(feed_url=url, feed_name=feed.get("name")))

    if not sources:
        raise SystemExit(
            "ERROR: no usable sources configured. "
            "Set newsapi.api_key or add rss_feeds in config.yaml."
        )

    scraper = GenericScraper(
        timeout=scraper_cfg.get("timeout", 10),
        user_agent=scraper_cfg.get("user_agent"),
        cache=cache,
        cache_ttl=int(cache_cfg.get("scrape_ttl", 86400)),
    )
    storage = ArticleStorage(db_path=storage_cfg.get("db_path", "data.db"))
    return NewsAggregator(
        sources=sources,
        scraper=scraper,
        storage=storage,
        cleaner=Cleaner(),
    )


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    config_path = Path(__file__).resolve().parent.parent / "config.yaml"
    config = load_config(config_path)

    aggregator = build_aggregator(config)
    query = config.get("query", "Trump")
    limit = int(config.get("limit_per_source", 5))

    print(f"\nFetching up to {limit} '{query}' articles per source ...\n")
    articles = aggregator.run(query=query, limit_per_source=limit, enrich=True)

    print(f"\nAggregated {len(articles)} article(s).\n")
    for i, article in enumerate(articles, start=1):
        print(f"[{i}] {article.title}")
        print(f"    source : {article.source}")
        print(f"    author : {article.author or '-'}")
        print(f"    date   : {article.published_at or '-'}")
        print(f"    url    : {article.url}")
        preview = (article.content or article.description or "")[:180]
        print(f"    preview: {preview}{'...' if preview else ''}\n")

    print(f"DB total rows: {aggregator._storage.count()}")


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    main()
