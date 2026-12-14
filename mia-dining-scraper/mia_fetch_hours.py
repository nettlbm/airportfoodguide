"""
MIA Restaurant Hours Fetcher
=============================
Reads mia_raw.html to collect detail-page URLs, fetches each one,
extracts hours, then writes the result into mia_restaurants.json
and mia_restaurants.csv.

Run after mia_dining_scraper.py has produced mia_restaurants.json.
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

INPUT_HTML   = "mia_raw.html"
INPUT_JSON   = "mia_restaurants.json"
OUTPUT_JSON  = "mia_restaurants.json"
OUTPUT_CSV   = "mia_restaurants.csv"

BASE_URL     = "https://www.shopmiamiairport.com"

REQUEST_DELAY = 0.5

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}

# Regex to match time ranges like "10:00 am - 9:00 pm" or "6:00 AM–11:00 PM"
TIME_RE = re.compile(
    r"\d{1,2}(?::\d{2})?\s*(?:am|pm)[\s\S]{0,10}\d{1,2}(?::\d{2})?\s*(?:am|pm)",
    re.I,
)


# ── Step 1: collect name → detail URL from mia_raw.html ──────────────────────

def collect_detail_urls(html: str) -> dict[str, str]:
    soup = BeautifulSoup(html, "html.parser")
    mapping: dict[str, str] = {}

    for card in soup.select("article.directory__item"):
        name_el = card.select_one("h3 a")
        if not name_el:
            continue
        name = re.sub(r"\s+", " ", name_el.get_text().strip())
        href = name_el.get("href", "")
        if href:
            url = href if href.startswith("http") else BASE_URL + href
            mapping[name] = url

    return mapping


# ── Step 2: fetch one detail page and extract hours ───────────────────────────

def fetch_hours(url: str) -> str:
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            html = resp.read().decode("utf-8", errors="replace")
    except urllib.error.URLError as exc:
        print(f"  [WARN] fetch failed ({exc}): {url}")
        return ""

    soup = BeautifulSoup(html, "html.parser")

    # Strategy 1: look for an element with "hours" in its class or a sibling label
    for el in soup.find_all(class_=re.compile("hour", re.I)):
        text = re.sub(r"\s+", " ", el.get_text().strip())
        if text:
            return text

    # Strategy 2: look for a <dt>/<th> labelled "Hours" and grab sibling <dd>/<td>
    for label in soup.find_all(["dt", "th", "td", "li", "p", "strong", "b"]):
        if "hour" in label.get_text().lower():
            sibling = label.find_next_sibling(["dd", "td", "p"])
            if sibling:
                return re.sub(r"\s+", " ", sibling.get_text().strip())

    # Strategy 3: regex match for time ranges anywhere in the page
    page_text = soup.get_text(" ")
    m = TIME_RE.search(page_text)
    if m:
        # Return a slightly wider context around the match
        start = max(0, m.start() - 20)
        end   = min(len(page_text), m.end() + 20)
        return re.sub(r"\s+", " ", page_text[start:end].strip())

    return ""


# ── Step 3: main ──────────────────────────────────────────────────────────────

def main():
    html_path = Path(INPUT_HTML)
    if not html_path.exists():
        raise FileNotFoundError(f"{INPUT_HTML} not found.")
    listing_html = html_path.read_text(encoding="utf-8")

    json_path = Path(INPUT_JSON)
    if not json_path.exists():
        raise FileNotFoundError(
            f"{INPUT_JSON} not found. Run mia_dining_scraper.py first."
        )
    restaurants: list[dict] = json.loads(json_path.read_text(encoding="utf-8"))
    print(f"[INFO] Loaded {len(restaurants)} restaurants from {INPUT_JSON}")

    detail_urls = collect_detail_urls(listing_html)
    print(f"[INFO] Collected {len(detail_urls)} detail URLs from {INPUT_HTML}")

    total = len(restaurants)
    found = 0
    for i, record in enumerate(restaurants, 1):
        name = record["name"]
        url  = detail_urls.get(name) or next(
            (v for k, v in detail_urls.items() if k.strip() == name.strip()), None
        )
        if not url:
            print(f"  [{i}/{total}] No detail URL for: {name!r}")
            record["hours"] = ""
            continue

        hours = fetch_hours(url)
        record["hours"] = hours
        print(f"  [{i}/{total}] {name[:40]:<40}  {hours or '(none)'}")
        if hours:
            found += 1
        time.sleep(REQUEST_DELAY)

    json_path.write_text(
        json.dumps(restaurants, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"\n[OK] Saved JSON -> {OUTPUT_JSON}  ({len(restaurants)} records)")

    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["name", "location", "logo_url", "hours"])
        writer.writeheader()
        writer.writerows(restaurants)
    print(f"[OK] Saved CSV  -> {OUTPUT_CSV}  ({len(restaurants)} records)")

    print(f"\nField coverage:")
    print(f"  hours: {found}/{total}"
          + (f"  ← {total - found} blank" if total - found else ""))


if __name__ == "__main__":
    main()
