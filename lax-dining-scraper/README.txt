LAX Dining Scraper
==================
Scrapes restaurant names, locations, logos, and hours from
https://www.flylax.com/lax-dining-and-shopping
and outputs lax_restaurants.json and lax_restaurants.csv.


REQUIREMENTS
------------
- Python 3.10 or later  (https://www.python.org/downloads/)
- The following packages (install once, see below):
    beautifulsoup4    -- parses HTML
    crawl4ai          -- headless browser for the JS-rendered listing page

Install all at once by running:

    pip install beautifulsoup4 crawl4ai

After installing crawl4ai, run this one-time setup command to download
the browser it needs (Playwright/Chromium):

    crawl4ai-setup


SCRIPTS (run in this order)
----------------------------
All scripts must be run from inside this folder:

    cd path/to/lax-dining-scraper

1. lax_dump_html.py
   Fetches the live LAX dining page using a headless browser and saves
   the fully-rendered HTML to lax_raw.html (~570 KB).
   Run this first, or whenever you want fresh data from the site.

       python lax_dump_html.py

   Takes about 15-20 seconds. Requires an internet connection.

2. lax_dining_scraper.py
   Parses lax_raw.html and extracts name, location, and logo URL for
   every restaurant. Writes lax_restaurants.json and lax_restaurants.csv.
   Does NOT require an internet connection (reads the local HTML file).

       python lax_dining_scraper.py

3. lax_fetch_hours.py
   Fetches each restaurant's detail page to get its hours of operation,
   then adds a "hours" field to lax_restaurants.json and
   lax_restaurants.csv. Requires an internet connection.
   Run time: about 30-40 seconds (85 restaurants, polite rate limit).

       python lax_fetch_hours.py


FULL RUN (all three steps back to back)
----------------------------------------
    python lax_dump_html.py && python lax_dining_scraper.py && python lax_fetch_hours.py


OUTPUT FILES
------------
lax_raw.html          -- raw rendered HTML snapshot (intermediate file)
lax_restaurants.json  -- structured data, one object per restaurant
lax_restaurants.csv   -- same data in spreadsheet format


NOTES
-----
- lax_raw.html is a snapshot. Re-run lax_dump_html.py any time you want
  to pick up new restaurants or updated information from the live site.
- The site does not publish hours in its main listing, so lax_fetch_hours.py
  makes one HTTP request per restaurant detail page. If a restaurant's hours
  show as blank, the detail page may have been temporarily unavailable.
- Tested on Windows 11 and should work on macOS and Linux without changes.
