# DEN Dining Scraper

Scrapes restaurant/dining listings from Denver International Airport's website.

## Source
**URL:** https://www.flydenver.com/dine-shop-relax/dine/

## Run Order
```bash
python den_dump_html.py       # renders page with crawl4ai → saves den_raw.html (~20s)
python den_dining_scraper.py  # parses den_raw.html → produces den_restaurants.json + den_restaurants.csv
python den_fetch_hours.py     # fetches each detail page → adds "hours" field to json/csv
```

## HTML Structure (needs confirmation)
The site returned 403 Forbidden on static fetch, so it requires crawl4ai to render.
Run `den_dump_html.py` first — it prints keyword hints showing what class names appear
in the rendered HTML.

The scraper tries these card selectors in order, using the first that returns ≥3 results:
```
article, [class*='card'], [class*='listing'], [class*='item'], [class*='venue'],
[class*='restaurant'], [class*='post'], li
```

**TODO:** After running the dump, update `CARD_SELECTORS` (and `NAME/LOCATION/LOGO_SELECTORS`)
in `den_dining_scraper.py` with the correct class names from the rendered HTML.

## Output Fields
| Field | Source |
|-------|--------|
| name | first h2/h3/h4 or `[class*='name']` inside card |
| location | `[class*='terminal']` / `[class*='concourse']` / `[class*='gate']` inside card |
| logo_url | first img inside card |
| hours | fetched from detail page (added by fetch_hours.py — requires DETAIL_URL_PATTERN to be set) |

## Dependencies
- `crawl4ai` — headless browser rendering (dump script)
- `beautifulsoup4` — HTML parsing (scraper + fetch_hours)

## Context
Part of a multi-airport dining scraper project. Sibling scrapers exist for:
MIA, DFW, ORD, JFK, SEA — all in `c:\PycharmProjects\` following the same 3-script pattern.
The LAX scraper in `c:\PycharmProjects\lax-dining-scraper\` is the reference implementation.
MIA (`c:\PycharmProjects\mia-dining-scraper\`) is the most complete working example —
its confirmed selectors are `article.directory__item`, `h3 a`, `h4 a`, `img.directory__item__logo`.
