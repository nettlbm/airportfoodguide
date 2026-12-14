# MIA Dining Scraper

Scrapes restaurant/dining listings from Miami International Airport's website.

## Source
**URL:** https://www.shopmiamiairport.com/retailer-category/dine/?terminal=all

## Run Order
```bash
python mia_dump_html.py       # renders page with crawl4ai → saves mia_raw.html (~15s)
python mia_dining_scraper.py  # parses mia_raw.html → produces mia_restaurants.json + mia_restaurants.csv
python mia_fetch_hours.py     # fetches each detail page → adds "hours" field to json/csv
```

## HTML Structure (confirmed via WebFetch)
The listing page uses a WordPress-based directory plugin. Each restaurant card:

```
div.directory__item
  img.directory__item__image       ← storefront photo
  h3.directory__item__title > a    ← restaurant name + href to detail page
  h4.directory__item__location     ← terminal / location text
  img.directory__item__logo        ← logo image
```

Detail page URL pattern: `https://www.shopmiamiairport.com/directory/[restaurant-slug]/`

## Output Fields
| Field | Source |
|-------|--------|
| name | `.directory__item__title a` text |
| location | `.directory__item__location` text |
| logo_url | `img.directory__item__logo` src |
| hours | fetched from detail page (added by fetch_hours.py) |

## Dependencies
- `crawl4ai` — headless browser rendering (dump script)
- `beautifulsoup4` — HTML parsing (scraper + fetch_hours)

## Context
Part of a multi-airport dining scraper project. Sibling scrapers exist for:
DFW, DEN, ORD, JFK, SEA — all in `c:\PycharmProjects\` following the same 3-script pattern.
The LAX scraper in `c:\PycharmProjects\lax-dining-scraper\` is the reference implementation.
