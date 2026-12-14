"""
LAX Restaurant Hours Fetcher
=============================
Reads lax_raw.html to collect detail-page URLs, fetches each one
(static HTML — no JS needed), extracts the Hours row from
.sidebar-table, then writes the result back into lax_restaurants.json
and lax_restaurants.csv.

Run after lax_dining_scraper.py has produced lax_restaurants.json.
"""

import json
import csv
import re
import time
import urllib.request
import urllib.error
from pathlib import Path
from bs4 import BeautifulSoup

# ── Config ────────────────────────────────────────────────────────────────────

INPUT_HTML   = "lax_raw.html"
INPUT_JSON   = "lax_restaurants.json"
OUTPUT_JSON  = "lax_restaurants.json"
OUTPUT_CSV   = "lax_restaurants.csv"

BASE_URL     = "https://www.flylax.com"
DETAIL_PATH  = "/lax-dining-and-shopping-details?id="

# Polite delay between requests (seconds)
REQUEST_DELAY = 0.3

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}


# ── Step 1: collect name -> detail URL mapping from lax_raw.html ──────────────

def collect_detail_urls(html: str) -> dict[str, str]:
    """
    Returns {restaurant_name: full_detail_url} by parsing the cards in
    div.shop-dine-block.  The name comes from .tenant-name a and the URL
    from the <a> href in .img-or-name.
    """
    soup = BeautifulSoup(html, "html.parser")
    wrapper = soup.select_one("div.shop-dine-block")
    if not wrapper:
        raise RuntimeError("div.shop-dine-block not found in lax_raw.html")

    mapping: dict[str, str] = {}
    for card in wrapper.find_all("div", recursive=False):
        name_el = card.select_one(".tenant-name a")
        link_el = card.select_one(".img-or-name a")
        if not name_el or not link_el:
            continue
        name = re.sub(r"\s+", " ", name_el.get_text().strip())
        href = link_el.get("href", "")
        if href:
            url = BASE_URL + href if href.startswith("/") else href
            mapping[name] = url
    return mapping


# ── Step 2: fetch one detail page and extract hours ───────────────────────────

def fetch_hours(url: str) -> str:
    """Fetch the detail page and return the Hours value, or '' on failure."""
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            html = resp.read().decode("utf-8", errors="replace")
    except urllib.error.URLError as exc:
        print(f"  [WARN] fetch failed ({exc}): {url}")
        return ""

    soup = BeautifulSoup(html, "html.parser")
    table = soup.select_one("table.sidebar-table")
    if not table:
        return ""

    for row in table.select("tr"):
        cells = row.find_all("td")
        if len(cells) == 2 and "hours" in cells[0].get_text().lower():
            return re.sub(r"\s+", " ", cells[1].get_text().strip())
    return ""


# ── Step 3: main ──────────────────────────────────────────────────────────────

def main():
    # Load the listing HTML
    html_path = Path(INPUT_HTML)
    if not html_path.exists():
        raise FileNotFoundError(f"{INPUT_HTML} not found.")
    listing_html = html_path.read_text(encoding="utf-8")

    # Load existing restaurant records
    json_path = Path(INPUT_JSON)
    if not json_path.exists():
        raise FileNotFoundError(f"{INPUT_JSON} not found. Run lax_dining_scraper.py first.")
    restaurants: list[dict] = json.loads(json_path.read_text(encoding="utf-8"))
    print(f"[INFO] Loaded {len(restaurants)} restaurants from {INPUT_JSON}")

    # Build name -> detail URL map
    detail_urls = collect_detail_urls(listing_html)
    print(f"[INFO] Collected {len(detail_urls)} detail URLs from {INPUT_HTML}")

    # Fetch hours for each restaurant
    total = len(restaurants)
    found = 0
    for i, record in enumerate(restaurants, 1):
        name = record["name"]
        url  = detail_urls.get(name)
        if not url:
            # Try a cleaned version of the name (trailing spaces etc.)
            url = next(
                (v for k, v in detail_urls.items() if k.strip() == name.strip()),
                None,
            )
        if not url:
            print(f"  [{i}/{total}] No detail URL for: {name!r}")
            record["hours"] = ""
            continue

        hours = fetch_hours(url)
        record["hours"] = hours
        status = hours if hours else "(none)"
        print(f"  [{i}/{total}] {name[:40]:<40}  {status}")
        if hours:
            found += 1
        time.sleep(REQUEST_DELAY)

    # Save results
    json_path.write_text(
        json.dumps(restaurants, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )
    print(f"\n[OK] Saved JSON -> {OUTPUT_JSON}  ({len(restaurants)} records)")

    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["name", "location", "logo_url", "hours"])
        writer.writeheader()
        writer.writerows(restaurants)
    print(f"[OK] Saved CSV  -> {OUTPUT_CSV}  ({len(restaurants)} records)")

    print(f"\nField coverage:")
    print(f"  hours: {found}/{total}"
          + (f"  <- {total - found} blank" if total - found else ""))


if __name__ == "__main__":
    main()
