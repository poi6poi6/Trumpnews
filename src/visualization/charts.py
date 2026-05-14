from __future__ import annotations

from collections import Counter
from datetime import date, datetime, timedelta
from typing import Dict, List, Optional

from matplotlib.figure import Figure

from src.models.article import Article


class Visualizer:
    """Render matplotlib Figures from a list of Articles.

    Methods return :class:`matplotlib.figure.Figure` objects so they can be
    saved to disk or embedded in a Tkinter window via FigureCanvasTkAgg.
    """

    DEFAULT_FIGSIZE = (5.5, 3.6)

    def source_distribution(self, articles: List[Article]) -> Figure:
        fig = Figure(figsize=self.DEFAULT_FIGSIZE, tight_layout=True)
        ax = fig.add_subplot(111)
        counts = Counter(a.source for a in articles if a.source)
        if not counts:
            self._empty(ax, "No articles to plot")
            return fig
        labels, values = zip(*counts.most_common())
        ax.pie(values, labels=labels, autopct="%1.0f%%", startangle=90)
        ax.set_title("Articles by source")
        ax.axis("equal")
        return fig

    def timeline(self, articles: List[Article], days: int = 14) -> Figure:
        fig = Figure(figsize=self.DEFAULT_FIGSIZE, tight_layout=True)
        ax = fig.add_subplot(111)
        counts = self._daily_counts(articles, days)
        if not counts:
            self._empty(ax, "No dated articles to plot")
            return fig
        dates = sorted(counts.keys())
        values = [counts[d] for d in dates]
        ax.plot(dates, values, marker="o", linewidth=2)
        ax.fill_between(dates, values, alpha=0.15)
        ax.set_title(f"Articles per day (last {days} days)")
        ax.set_xlabel("Date")
        ax.set_ylabel("Count")
        ax.grid(True, alpha=0.3)
        for label in ax.get_xticklabels():
            label.set_rotation(30)
            label.set_horizontalalignment("right")
        return fig

    def top_authors(self, articles: List[Article], top_n: int = 8) -> Figure:
        fig = Figure(figsize=self.DEFAULT_FIGSIZE, tight_layout=True)
        ax = fig.add_subplot(111)
        counts = Counter(
            (a.author or "Unknown").strip() for a in articles
        )
        most = counts.most_common(top_n)
        if not most:
            self._empty(ax, "No author data to plot")
            return fig
        labels = [m[0][:30] for m in most]
        values = [m[1] for m in most]
        bars = ax.barh(labels, values)
        ax.set_title(f"Top {len(most)} authors")
        ax.set_xlabel("Articles")
        ax.invert_yaxis()
        for bar, value in zip(bars, values):
            ax.text(value, bar.get_y() + bar.get_height() / 2,
                    f" {value}", va="center", fontsize=8)
        return fig

    @staticmethod
    def _daily_counts(articles: List[Article], days: int) -> Dict[date, int]:
        if days <= 0:
            return {}
        today = datetime.utcnow().date()
        cutoff = today - timedelta(days=days - 1)
        bucket: Dict[date, int] = {cutoff + timedelta(days=i): 0 for i in range(days)}
        for article in articles:
            if not article.published_at:
                continue
            d = article.published_at.date() if isinstance(article.published_at, datetime) else article.published_at
            if d in bucket:
                bucket[d] += 1
        if all(v == 0 for v in bucket.values()):
            return {}
        return bucket

    @staticmethod
    def _empty(ax, message: str) -> None:
        ax.text(0.5, 0.5, message, ha="center", va="center",
                transform=ax.transAxes, fontsize=11, color="#888")
        ax.set_xticks([])
        ax.set_yticks([])
        for spine in ax.spines.values():
            spine.set_visible(False)
