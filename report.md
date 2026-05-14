# Brief Report — Trump News Aggregator

## 1. Topic choice

The aggregator targets news about Donald Trump. The topic was chosen because (a) it
generates a steady stream of articles across many outlets every day, giving the
visualization layer real signal to plot, and (b) NewsAPI's keyword search returns
plenty of English-language results for the query `Trump`, making both the API path
and the scraping path easy to exercise during development.

## 2. Design decisions

### 2.1 Unified `Article` data model

Every source — NewsAPI JSON, an RSS feed, a future Twitter scraper — produces the same
`Article` dataclass (`src/models/article.py`). All downstream code (cleaner, scraper,
storage, visualizer, GUI) is written against `Article`. This eliminates the per-source
conditional branches that would otherwise spread across the codebase and is what makes
adding a new source cheap (one new file, no edits elsewhere).

### 2.2 Object-oriented hierarchy

- `NewsSource` (ABC) → `NewsAPISource`, `RSSSource`
- `ArticleScraper` (ABC) → `GenericScraper`

`NewsAggregator` iterates over `list[NewsSource]` and calls `scraper.enrich(article)`
without inspecting concrete classes. Adding a Twitter source means writing
`TwitterSource(NewsSource)`; the aggregator does not change. This is the polymorphism
the assignment asks for.

Encapsulation: each source hides its API key, session, and URL building logic behind
the public `fetch()` method. Storage hides the SQL behind `save / all / count`.

### 2.3 API + scraping as collaborators, not alternatives

The assignment's pattern is explicit: the API returns titles + URLs + summaries; the
scraper fills in *additional* information not in the API response (full content, author,
publication date). `GenericScraper.enrich()` therefore only writes fields that are
currently empty — it never overwrites what the API already supplied. This makes the
behaviour predictable when a field is present in some responses but not others.

### 2.4 Deduplication strategy

`Article.fingerprint()` returns the article URL lowercased, with query string and
trailing slash stripped. Two reasons:

1. The same Trump story often appears in NewsAPI *and* a partner RSS feed pointing at
   the same canonical URL — dedup must work across sources.
2. URL is more reliable than title (titles drift slightly between feeds due to A/B
   testing and timezone-dependent edits).

The dedup happens in two places: `Cleaner.dedupe()` collapses duplicates within the
batch before scraping (so we don't scrape the same URL twice), and `ArticleStorage`
uses `fingerprint` as a `PRIMARY KEY` so duplicates across runs are silently ignored.

### 2.5 GUI threading

NewsAPI + a dozen scraped pages can take 10–20 seconds. Tkinter would freeze for that
time if the work ran on the main thread, so the fetch runs on a daemon thread. The
thread posts events to a `queue.Queue`; the main thread drains the queue every 150 ms
via `root.after(...)` and updates widgets safely. The progress callback hooked into
`NewsAggregator.run()` powers a live "Scraping 3/10 ..." status bar.

### 2.6 Embedded matplotlib

`Visualizer` returns `matplotlib.figure.Figure` objects, never calling `pyplot`. This
keeps the visualization layer pure — no global state, no display backend assumptions —
and lets the GUI wrap the figures with `FigureCanvasTkAgg` without surprises.

## 3. Challenges

### 3.1 Reuters RSS feed disappeared

`feeds.reuters.com/Reuters/PoliticsNews` was advertised in early drafts of the config
but Reuters shut down its free RSS feeds in 2020. The smoke test surfaced this
immediately (`No such file or directory` from feedparser). Replaced with NYT Politics
and Guardian US, which are both stable and free.

### 3.2 NewsAPI category vs query confusion

NewsAPI exposes `category` only on `/v2/top-headlines` (and the categories are
`business, entertainment, general, health, science, sports, technology` — `politics`
is *not* one of them). `/v2/everything` supports the keyword search needed for "Trump"
but takes no `category`. `NewsAPISource._build_request` therefore routes between the
two endpoints based on whether a valid category was supplied, so the GUI's category
dropdown works correctly without the user having to learn the API's quirks.

### 3.3 Author / date extraction across heterogeneous HTML

No two news sites lay out their bylines identically. The scraper walks a prioritized
list of selectors:

1. `<meta name="author">`, `<meta property="article:author">`, etc.
2. `<meta property="article:published_time">` (and several siblings).
3. Fallback: any element whose CSS class contains `byline` or `author`.
4. Fallback: any `<time datetime="...">` tag.

This is good-enough heuristic extraction. It will not work for every site, but it works
for the major outlets in `config.yaml`, and the `Article` simply keeps the
already-known values if extraction fails.

### 3.4 Trump on Twitter / Truth Social

The original idea was to include Trump's own posts. After investigation:

- Truth Social has no public API and is protected by Cloudflare.
- X (Twitter) charges $100/mo for read access; community scrapers (`snscrape`,
  `twscrape`) require a cookie pool of X accounts.
- Trump posts on X very rarely now; the data would be very sparse.

Decision: leave a `TwitterSource(NewsSource)` slot open in the codebase but ship
without it. The pipeline already demonstrates polymorphism with `NewsAPISource` and
`RSSSource`, and the assignment specifically talks about *news articles*, not social
posts. Adding it later is a one-file change.

## 4. Additional features beyond the brief

- **TTL caching layer** (`src/storage/cache.py`) — a SQLite-backed key/value store with
  per-entry expiration. Injected into both `NewsAPISource` (10-minute TTL for API
  responses) and `GenericScraper` (24-hour TTL for scraped HTML), it eliminates
  redundant network calls when the same query or article URL is requested again. The
  API key is deliberately excluded from the cache key so multiple keys can share the
  cache.
- **Source toggling in the GUI** — each `NewsSource` instance becomes a checkbox; you
  can fetch from only the sources you care about.
- **"Load from cache" button** — every fetch writes to SQLite, so subsequent launches
  can preview locally stored articles without spending NewsAPI quota.
- **Article double-click → browser** — opens the article URL via `webbrowser.open`.
- **Live progress callback** — the aggregator emits `(url, idx, total)` events that
  drive a status bar so the user knows scraping is in progress, not stuck.
- **Graceful source failure** — a single broken source (timeout, parse error) is
  logged and skipped; the rest of the pipeline still produces results.

## 5. Test coverage

76 unit tests organized into eight test modules (`tests/test_*.py`). All run offline
via `unittest.mock`:

| Module                  | Focus                                                 |
|-------------------------|-------------------------------------------------------|
| `test_article`          | fingerprint, enrichment flag, dict serialization      |
| `test_newsapi_source`   | endpoint routing, page-size clamp, error handling, cache hits and key isolation |
| `test_rss_source`       | keyword filter, limit, date conversion, name derivation |
| `test_generic_scraper`  | content/author/date extraction across two HTML fixtures, network failure handling, cache reuse for same URL |
| `test_storage`          | insert, dedup, by-source filter, clear                |
| `test_cache`            | get/set/delete/clear, TTL expiration, key stability under dict reordering, expired-only purge |
| `test_cleaner`          | whitespace collapse, normalize, dedup ordering        |
| `test_aggregator`       | multi-source combine, dedup, scraper invocation, failing-source isolation, sources override, progress callback |
| `test_visualizer`       | empty-data fallbacks, day-window labels, top-N limits |

Run:

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## 6. Future work

- Replace the heuristic author/date extraction with `readability-lxml` or `newspaper3k`
  for cleaner article parsing.
- Add `WordCloud` over titles as a fourth Notebook tab.
- Add sentiment scoring (`vaderSentiment`) to colour the timeline by tone.
- Re-attempt a `TwitterSource` if/when X re-opens free read access, or via the public
  Trump Twitter Archive (`thetrumparchive.com`) JSON dump for historical analysis.
