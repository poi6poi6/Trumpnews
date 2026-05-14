from __future__ import annotations

import re
from typing import Iterable, List, Optional

from src.models.article import Article

_WHITESPACE = re.compile(r"\s+")


class Cleaner:
    def dedupe(self, articles: Iterable[Article]) -> List[Article]:
        seen = set()
        unique: List[Article] = []
        for article in articles:
            fp = article.fingerprint()
            if fp in seen:
                continue
            seen.add(fp)
            unique.append(article)
        return unique

    def clean_text(self, text: Optional[str]) -> str:
        if not text:
            return ""
        return _WHITESPACE.sub(" ", text).strip()

    def normalize(self, article: Article) -> Article:
        article.title = self.clean_text(article.title)
        article.description = self.clean_text(article.description)
        if article.content:
            article.content = self.clean_text(article.content)
        if article.author:
            article.author = self.clean_text(article.author)
        return article
