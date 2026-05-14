from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Optional, Dict, Any


@dataclass
class Article:
    source: str
    title: str
    url: str
    description: str = ""
    published_at: Optional[datetime] = None
    author: Optional[str] = None
    content: Optional[str] = None
    category: Optional[str] = None
    raw: Dict[str, Any] = field(default_factory=dict)

    def is_enriched(self) -> bool:
        return bool(self.content) and len(self.content) > 0

    def fingerprint(self) -> str:
        url = (self.url or "").split("?")[0].rstrip("/").lower()
        if url:
            return url
        return f"{self.source}::{(self.title or '').lower().strip()}"

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        if self.published_at is not None:
            data["published_at"] = self.published_at.isoformat()
        data.pop("raw", None)
        return data
