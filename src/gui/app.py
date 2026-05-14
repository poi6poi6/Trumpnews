from __future__ import annotations

import logging
import queue
import threading
import tkinter as tk
import webbrowser
from datetime import datetime
from tkinter import ttk, messagebox
from typing import Dict, List, Optional

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

from src.models.article import Article
from src.processing.aggregator import NewsAggregator
from src.sources.base import NewsSource
from src.visualization.charts import Visualizer

logger = logging.getLogger(__name__)

CATEGORY_CHOICES = [
    "all",
    "business",
    "entertainment",
    "general",
    "health",
    "science",
    "sports",
    "technology",
]


class AggregatorApp:
    """Tkinter front-end for the news aggregator pipeline."""

    def __init__(
        self,
        aggregator: NewsAggregator,
        visualizer: Optional[Visualizer] = None,
        default_query: str = "Trump",
        default_limit: int = 10,
    ) -> None:
        self._aggregator = aggregator
        self._visualizer = visualizer or Visualizer()
        self._default_query = default_query
        self._default_limit = default_limit
        self._articles: List[Article] = []
        self._events: "queue.Queue[tuple[str, object]]" = queue.Queue()
        self._worker: Optional[threading.Thread] = None
        self._source_vars: Dict[str, tk.BooleanVar] = {}
        self._chart_canvases: Dict[str, FigureCanvasTkAgg] = {}

        self.root = tk.Tk()
        self.root.title("Trump News Aggregator")
        self.root.geometry("1200x720")
        self.root.minsize(960, 600)
        self._build_layout()
        self._refresh_charts()
        self.root.after(150, self._drain_events)

    def run(self) -> None:
        self.root.mainloop()

    def _build_layout(self) -> None:
        self.root.columnconfigure(0, weight=0, minsize=220)
        self.root.columnconfigure(1, weight=2, minsize=380)
        self.root.columnconfigure(2, weight=3, minsize=420)
        self.root.rowconfigure(0, weight=1)

        self._build_controls(self.root)
        self._build_article_list(self.root)
        self._build_chart_area(self.root)

        self._status_var = tk.StringVar(value="Ready.")
        status_bar = ttk.Label(
            self.root, textvariable=self._status_var,
            anchor="w", relief="sunken", padding=(8, 4),
        )
        status_bar.grid(row=1, column=0, columnspan=3, sticky="we")

    def _build_controls(self, parent: tk.Misc) -> None:
        frame = ttk.LabelFrame(parent, text="Search", padding=10)
        frame.grid(row=0, column=0, sticky="nsew", padx=8, pady=8)
        frame.columnconfigure(0, weight=1)

        ttk.Label(frame, text="Query keyword").grid(row=0, column=0, sticky="w")
        self._query_var = tk.StringVar(value=self._default_query)
        ttk.Entry(frame, textvariable=self._query_var).grid(
            row=1, column=0, sticky="we", pady=(2, 10)
        )

        ttk.Label(frame, text="Category").grid(row=2, column=0, sticky="w")
        self._category_var = tk.StringVar(value="all")
        ttk.Combobox(
            frame, textvariable=self._category_var,
            values=CATEGORY_CHOICES, state="readonly",
        ).grid(row=3, column=0, sticky="we", pady=(2, 10))

        ttk.Label(frame, text="Articles per source").grid(row=4, column=0, sticky="w")
        self._limit_var = tk.IntVar(value=self._default_limit)
        ttk.Spinbox(
            frame, from_=1, to=50, textvariable=self._limit_var,
        ).grid(row=5, column=0, sticky="we", pady=(2, 10))

        self._enrich_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            frame, text="Scrape article pages for full content",
            variable=self._enrich_var,
        ).grid(row=6, column=0, sticky="w", pady=(0, 10))

        ttk.Label(frame, text="Sources").grid(row=7, column=0, sticky="w")
        sources_frame = ttk.Frame(frame)
        sources_frame.grid(row=8, column=0, sticky="we", pady=(2, 10))
        for src in self._aggregator.sources:
            var = tk.BooleanVar(value=True)
            self._source_vars[src.name] = var
            ttk.Checkbutton(
                sources_frame, text=src.name, variable=var,
            ).pack(anchor="w")

        self._fetch_btn = ttk.Button(
            frame, text="Fetch news", command=self._on_fetch,
        )
        self._fetch_btn.grid(row=9, column=0, sticky="we", pady=(8, 4))

        ttk.Button(
            frame, text="Load from cache (DB)",
            command=self._on_load_cache,
        ).grid(row=10, column=0, sticky="we", pady=(0, 4))

    def _build_article_list(self, parent: tk.Misc) -> None:
        frame = ttk.LabelFrame(parent, text="Articles", padding=6)
        frame.grid(row=0, column=1, sticky="nsew", padx=8, pady=8)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)

        columns = ("title", "source", "date")
        tree = ttk.Treeview(frame, columns=columns, show="headings")
        tree.heading("title", text="Title")
        tree.heading("source", text="Source")
        tree.heading("date", text="Date")
        tree.column("title", width=320, anchor="w")
        tree.column("source", width=100, anchor="w")
        tree.column("date", width=110, anchor="w")
        tree.grid(row=0, column=0, sticky="nsew")

        vsb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        vsb.grid(row=0, column=1, sticky="ns")
        tree.configure(yscrollcommand=vsb.set)

        tree.bind("<Double-1>", self._on_article_double_click)
        tree.bind("<<TreeviewSelect>>", self._on_article_select)

        preview = tk.Text(frame, height=6, wrap="word", state="disabled")
        preview.grid(row=1, column=0, columnspan=2, sticky="we", pady=(6, 0))

        self._tree = tree
        self._preview = preview

    def _build_chart_area(self, parent: tk.Misc) -> None:
        frame = ttk.LabelFrame(parent, text="Visualizations", padding=6)
        frame.grid(row=0, column=2, sticky="nsew", padx=8, pady=8)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)

        notebook = ttk.Notebook(frame)
        notebook.grid(row=0, column=0, sticky="nsew")

        for tab_name in ("Sources", "Timeline", "Authors"):
            tab = ttk.Frame(notebook)
            notebook.add(tab, text=tab_name)
            tab.columnconfigure(0, weight=1)
            tab.rowconfigure(0, weight=1)

        self._notebook = notebook

    def _on_fetch(self) -> None:
        if self._worker and self._worker.is_alive():
            messagebox.showinfo("Busy", "A fetch is already running.")
            return

        query = self._query_var.get().strip() or self._default_query
        limit = max(1, self._limit_var.get())
        category = self._category_var.get()
        enabled = {n for n, v in self._source_vars.items() if v.get()}
        if not enabled:
            messagebox.showwarning("No sources", "Select at least one source.")
            return
        enrich = self._enrich_var.get()

        self._set_busy(True)
        self._set_status(f"Fetching '{query}' from {len(enabled)} source(s) ...")

        active_sources = [s for s in self._aggregator.sources if s.name in enabled]

        def worker() -> None:
            try:
                articles = self._aggregator.run(
                    query=query,
                    limit_per_source=limit,
                    category=None if category == "all" else category,
                    enrich=enrich,
                    on_progress=self._on_scrape_progress,
                    sources=active_sources,
                )
                self._events.put(("done", articles))
            except Exception as exc:
                logger.exception("fetch failed")
                self._events.put(("error", str(exc)))

        self._worker = threading.Thread(target=worker, daemon=True)
        self._worker.start()

    def _on_load_cache(self) -> None:
        articles = self._aggregator.storage.all()
        self._articles = articles
        self._populate_tree(articles)
        self._refresh_charts()
        self._set_status(f"Loaded {len(articles)} article(s) from local database.")

    def _on_scrape_progress(self, url: str, idx: int, total: int) -> None:
        self._events.put(("progress", f"Scraping {idx}/{total} ..."))

    def _on_article_double_click(self, _event) -> None:
        article = self._selected_article()
        if article and article.url:
            webbrowser.open(article.url)

    def _on_article_select(self, _event) -> None:
        article = self._selected_article()
        if not article:
            return
        text = (article.content or article.description or "(no preview)")
        self._preview.configure(state="normal")
        self._preview.delete("1.0", "end")
        self._preview.insert("1.0", text[:2000])
        self._preview.configure(state="disabled")

    def _selected_article(self) -> Optional[Article]:
        selection = self._tree.selection()
        if not selection:
            return None
        idx = self._tree.index(selection[0])
        if 0 <= idx < len(self._articles):
            return self._articles[idx]
        return None

    def _drain_events(self) -> None:
        try:
            while True:
                kind, payload = self._events.get_nowait()
                if kind == "progress":
                    self._set_status(str(payload))
                elif kind == "done":
                    self._articles = list(payload)
                    self._populate_tree(self._articles)
                    self._refresh_charts()
                    self._set_status(f"Fetched {len(self._articles)} article(s).")
                    self._set_busy(False)
                elif kind == "error":
                    self._set_status(f"Error: {payload}")
                    self._set_busy(False)
                    messagebox.showerror("Fetch failed", str(payload))
        except queue.Empty:
            pass
        self.root.after(150, self._drain_events)

    def _populate_tree(self, articles: List[Article]) -> None:
        self._tree.delete(*self._tree.get_children())
        for article in articles:
            date_str = ""
            if article.published_at:
                date_str = article.published_at.strftime("%Y-%m-%d")
            title = article.title or "(untitled)"
            self._tree.insert(
                "", "end",
                values=(title[:120], article.source, date_str),
            )

    def _refresh_charts(self) -> None:
        figures = {
            "Sources": self._visualizer.source_distribution(self._articles),
            "Timeline": self._visualizer.timeline(self._articles),
            "Authors": self._visualizer.top_authors(self._articles),
        }
        for tab_id, name in zip(self._notebook.tabs(), figures.keys()):
            tab = self._notebook.nametowidget(tab_id)
            old = self._chart_canvases.pop(name, None)
            if old is not None:
                old.get_tk_widget().destroy()
            canvas = FigureCanvasTkAgg(figures[name], master=tab)
            canvas.get_tk_widget().grid(row=0, column=0, sticky="nsew")
            canvas.draw()
            self._chart_canvases[name] = canvas

    def _set_status(self, text: str) -> None:
        self._status_var.set(text)

    def _set_busy(self, busy: bool) -> None:
        state = "disabled" if busy else "normal"
        self._fetch_btn.configure(state=state)
