"""
DEN Restaurant Hours Fetcher
=============================
Reads den_restaurants.json, attempts to find and fetch each restaurant's
detail page, extracts hours, and writes results back into
den_restaurants.json and den_restaurants.csv.

Run after den_dining_scraper.py has produced den_restaurants.json.

NOTE: Update collect_detail_urls() below once you know the detail page
URL pattern from inspecting den_raw.html.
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

INPUT_HTML   = "den_raw.html"
INPUT_JSON   = "den_restaurants.json"
OUTPUT_JSON  = "den_restaurants.json"
OUTPUT_CSV   = "den_restaurants.csv"

BASE_URL     = "https://www.flydenver.com"

# TODO: Update after inspecting den_raw.html for the detail page URL pattern.
DETAIL_URL_PATTERN = None

REQUEST_DELAY = 0.5

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}

TIME_RE = re.compile(
    r"\d{1,2}(?::\d{2})?\s*(?:am|pm)[\s\S]{0,15}\d{1,2}(?::\d{2})?\s*(?:am|pm)",
    re.I,
)


# ── Collect detail URLs from den_raw.html ─────────────────────────────────────

def collect_detail_urls(html: str) -> dict[str, str]:
    soup = BeautifulSoup(html, "html.parser")
    mapping: dict[str, str] = {}

    for a in soup.find_all("a", href=True):
        href = a["href"]
        # Adjust to match DEN's detail page URL pattern after inspecting the HTML
        if re.search(r"/(dine|dining|restaurant|venue)/.+", href, re.I):
            name_text = re.sub(r"\s+", " ", a.get_text().strip())
            if name_text and len(name_text) < 80:
                url = href if href.startswith("http") else BASE_URL + href
                mapping[name_text] = url

    return mapping


# ── Fetch hours from a detail page ────────────────────────────────────────────

def fetch_hours(url: str) -> str:
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            html = resp.read().decode("utf-8", errors="replace")
    except urllib.error.URLError as exc:
        print(f"  [WARN] fetch failed ({exc}): {url}")
        return ""

    soup = BeautifulSoup(html, "html.parser")

    for el in soup.find_all(class_=re.compile("hour", re.I)):
        text = re.sub(r"\s+", " ", el.get_text().strip())
        if text:
            return text

    for label in soup.find_all(["dt", "th", "strong", "b", "p"]):
        if "hour" in label.get_text().lower():
            sibling = label.find_next_sibling()
            if sibling:
                return re.sub(r"\s+", " ", sibling.get_text().strip())

    page_text = soup.get_text(" ")
    m = TIME_RE.search(page_text)
    if m:
        start = max(0, m.start() - 20)
        end   = min(len(page_text), m.end() + 20)
        return re.sub(r"\s+", " ", page_text[start:end].strip())

    return ""


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    json_path = Path(INPUT_JSON)
    if not json_path.exists():
        raise FileNotFoundError(
            f"{INPUT_JSON} not found. Run den_dining_scraper.py first."
        )
    restaurants: list[dict] = json.loads(json_path.read_text(encoding="utf-8"))
    print(f"[INFO] Loaded {len(restaurants)} restaurants from {INPUT_JSON}")

    if DETAIL_URL_PATTERN is None:
        print(
            "[WARN] DETAIL_URL_PATTERN is not set.\n"
            "       Inspect den_raw.html to find the restaurant detail page URL\n"
            "       pattern, then update collect_detail_urls() in this file.\n"
            "       Saving JSON/CSV without hours for now."
        )
        for r in restaurants:
            r.setdefault("hours", "")
    else:
        html_path = Path(INPUT_HTML)
        if not html_path.exists():
            raise FileNotFoundError(f"{INPUT_HTML} not found.")
        listing_html = html_path.read_text(encoding="utf-8")
        detail_urls  = collect_detail_urls(listing_html)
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

        print(f"\nField coverage:")
        print(f"  hours: {found}/{total}"
              + (f"  ← {total - found} blank" if total - found else ""))

    json_path.write_text(
        json.dumps(restaurants, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"\n[OK] Saved JSON -> {OUTPUT_JSON}  ({len(restaurants)} records)")

    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["name", "location", "logo_url", "hours"])
        writer.writeheader()
        writer.writerows(restaurants)
    print(f"[OK] Saved CSV  -> {OUTPUT_CSV}  ({len(restaurants)} records)")


if __name__ == "__main__":
    main()
