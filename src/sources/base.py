from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List, Optional

from src.models.article import Article


class NewsSource(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        ...

    @abstractmethod
    def fetch(
        self,
        query: str,
        limit: int = 20,
        category: Optional[str] = None,
    ) -> List[Article]:
        ...

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__} name={self.name!r}>"
