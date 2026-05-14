# Trump News Aggregator

A Python information aggregator that collects news articles about Donald Trump from
multiple sources, enriches them via web scraping, persists them to SQLite, and presents
the result through a Tkinter GUI with matplotlib visualizations.

Built for the *Information Aggregator with Web API and Scraping* assignment.

## Features

- **NewsAPI integration** — keyword search (`Trump`) with optional category filter.
- **Article enrichment via scraping** — BeautifulSoup pulls full article body, author and
  publication date from each article URL when these fields are missing from the API
  response.
- **Multiple RSS sources** — BBC, NYT Politics, Guardian US. Easily extensible via
  `config.yaml`.
- **Deduplication** — URL-fingerprint based, so the same story appearing in NewsAPI and
  an RSS feed is stored once.
- **SQLite persistence** with a `(fingerprint PRIMARY KEY)` schema; doubles as a cache.
- **Three matplotlib visualizations** — source distribution (pie), articles-per-day
  timeline, and top-author bar chart.
- **Tkinter GUI** — three-pane layout (controls / article list / chart notebook), with
  background fetching so the UI never freezes, double-click an article to open it in a
  browser.
- **TTL caching** — `Cache` class (SQLite-backed) wraps both NewsAPI requests and
  scraped HTML so re-running the same search within the TTL window costs zero network
  traffic and zero API quota.
- **Unit tests** — 76 tests using `unittest` with `unittest.mock` for all network calls.

## Requirements

- Windows / macOS / Linux
- Python 3.10+
- A free [NewsAPI.org](https://newsapi.org/register) key (developer tier, 100 req/day)

## Setup

```powershell
# 1. Create a virtual environment in the project root
python -m venv .venv
.venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Copy the template and paste your NewsAPI key into it
copy config.example.yaml config.yaml
notepad config.yaml
```

`config.yaml` is in `.gitignore` so the API key never reaches version control. Commit
only `config.example.yaml`.

## Running

### GUI (recommended)

```powershell
.venv\Scripts\python.exe -m src.gui
```

The window has three columns:

| Column        | Contents                                                              |
|---------------|-----------------------------------------------------------------------|
| Left          | Query, category, articles-per-source, enrich toggle, source checkboxes, Fetch / Load-from-DB buttons |
| Middle        | Article list (title / source / date) and a preview pane               |
| Right         | Notebook with Sources pie, Timeline line chart, Top-authors bar chart |

Double-click an article to open it in your default browser.

### CLI

```powershell
.venv\Scripts\python.exe -m src.main
```

Aggregates `config.yaml`-defined sources for the configured query and prints the result
to stdout. Useful for headless testing and verifying credentials.

### Tests

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

All 61 tests run offline — every external call is mocked.

## Project layout

```
src/
  models/article.py        Article dataclass (single shared data model)
  sources/                 NewsSource abstract base + concrete implementations
    base.py
    newsapi_source.py      API: NewsAPI.org
    rss_source.py          API: any RSS / Atom feed
  scrapers/                ArticleScraper abstract base + impl
    base.py
    generic_scraper.py     BS4 + meta-tag heuristics for full content / author / date
  storage/database.py      SQLite layer with fingerprint dedup
  processing/
    cleaner.py             whitespace, URL-based dedup
    aggregator.py          orchestrates sources -> dedup -> scrape -> store
  visualization/charts.py  Returns matplotlib.figure.Figure objects
  gui/app.py               Tkinter window (FigureCanvasTkAgg for embedded charts)
  main.py                  CLI entry
tests/                     unittest suite (61 tests, all offline)
config.yaml                API key, RSS feed list, scraper settings
```

## Configuration (`config.yaml`)

```yaml
newsapi:
  api_key: YOUR_NEWSAPI_KEY_HERE     # required for the NewsAPI source
  language: en

query: Trump                          # default keyword
limit_per_source: 10

rss_feeds:
  - name: bbc
    url: http://feeds.bbci.co.uk/news/world/us_and_canada/rss.xml
  - name: nyt_politics
    url: https://rss.nytimes.com/services/xml/rss/nyt/Politics.xml
  - name: guardian_us
    url: https://www.theguardian.com/us-news/rss

storage:
  db_path: data.db

scraper:
  timeout: 10
  user_agent: "Mozilla/5.0 (Educational News Aggregator for university coursework)"

cache:
  enabled: true
  db_path: cache.db
  api_ttl: 600        # NewsAPI responses cached for 10 minutes
  scrape_ttl: 86400   # Scraped HTML cached for 24 hours
```

If `newsapi.api_key` is not set, the program still runs using only the RSS sources.
To flush the cache, delete `cache.db`. To flush the article archive, delete `data.db`.

## Adding a new source

Subclass `NewsSource` (in `src/sources/base.py`) and implement `name` + `fetch`:

```python
from src.models.article import Article
from src.sources.base import NewsSource

class GNewsSource(NewsSource):
    @property
    def name(self): return "gnews"
    def fetch(self, query, limit=20, category=None):
        # ... call the API or scrape, return list[Article]
        return []
```

Then add it to the `sources` list in `src/main.py` (`build_aggregator`). The aggregator,
cleaner, storage and visualizer will accept it without modification — this is the
polymorphism contract the codebase is built around.

## Ethical scraping

- A descriptive `User-Agent` identifies the program as an educational aggregator.
- Only article URLs that NewsAPI / RSS publishers already advertise publicly are scraped.
- A `timeout` is enforced; failed scrapes degrade gracefully (the article is still kept
  with whatever metadata the source provided).
- No login walls are bypassed; no rate limits are violated; no robots.txt is ignored.

## License

Educational use, university coursework. No warranty.
