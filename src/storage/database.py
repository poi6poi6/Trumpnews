from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Iterable, List, Optional, Union

from src.models.article import Article


class ArticleStorage:
    SCHEMA = """
    CREATE TABLE IF NOT EXISTS articles (
        fingerprint  TEXT PRIMARY KEY,
        source       TEXT NOT NULL,
        title        TEXT NOT NULL,
        url          TEXT NOT NULL,
        description  TEXT,
        published_at TEXT,
        author       TEXT,
        content      TEXT,
        category     TEXT,
        inserted_at  TEXT NOT NULL
    );
    CREATE INDEX IF NOT EXISTS idx_source ON articles(source);
    CREATE INDEX IF NOT EXISTS idx_published ON articles(published_at);
    """

    def __init__(self, db_path: Union[str, Path] = "data.db") -> None:
        self._db_path = str(db_path)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(self.SCHEMA)

    def save(self, article: Article) -> bool:
        """Insert if new; returns True when a new row was inserted."""
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT OR IGNORE INTO articles
                    (fingerprint, source, title, url, description,
                     published_at, author, content, category, inserted_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    article.fingerprint(),
                    article.source,
                    article.title,
                    article.url,
                    article.description,
                    article.published_at.isoformat() if article.published_at else None,
                    article.author,
                    article.content,
                    article.category,
                    datetime.utcnow().isoformat(),
                ),
            )
            return cursor.rowcount > 0

    def save_many(self, articles: Iterable[Article]) -> int:
        return sum(1 for a in articles if self.save(a))

    def all(self) -> List[Article]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM articles ORDER BY published_at DESC"
            ).fetchall()
        return [self._row_to_article(r) for r in rows]

    def by_source(self, source: str) -> List[Article]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM articles WHERE source = ? ORDER BY published_at DESC",
                (source,),
            ).fetchall()
        return [self._row_to_article(r) for r in rows]

    def count(self) -> int:
        with self._connect() as conn:
            return conn.execute("SELECT COUNT(*) FROM articles").fetchone()[0]

    def clear(self) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM articles")

    @staticmethod
    def _row_to_article(row: sqlite3.Row) -> Article:
        published: Optional[datetime] = None
        if row["published_at"]:
            try:
                published = datetime.fromisoformat(row["published_at"])
            except ValueError:
                published = None
        return Article(
            source=row["source"],
            title=row["title"],
            url=row["url"],
            description=row["description"] or "",
            published_at=published,
            author=row["author"],
            content=row["content"],
            category=row["category"],
        )
