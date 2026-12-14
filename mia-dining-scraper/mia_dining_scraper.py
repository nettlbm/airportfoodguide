"""
MIA Dining Scraper
==================
Parses restaurant data from the locally saved mia_raw.html
(fetched from https://www.shopmiamiairport.com/retailer-category/dine/?terminal=all).

Card structure inside div.directory__item:
    img.directory__item__image       → storefront photo
    .directory__item__title a        → restaurant name + detail URL
    .directory__item__location       → terminal / location text
    img.directory__item__logo        → logo URL

Output:
    mia_restaurants.json    — full structured data
    mia_restaurants.csv     — flat spreadsheet-friendly export
"""

import json
import csv
import re
from pathlib import Path
from bs4 import BeautifulSoup


# ── Config ────────────────────────────────────────────────────────────────────

INPUT_HTML   = "mia_raw.html"
OUTPUT_JSON  = "mia_restaurants.json"
OUTPUT_CSV   = "mia_restaurants.csv"

BASE_URL     = "https://www.shopmiamiairport.com"

CARD_SEL     = "article.directory__item"
NAME_SEL     = "h3 a"
LOCATION_SEL = "h4 a"
LOGO_SEL     = "img.directory__item__logo"


# ── Helpers ───────────────────────────────────────────────────────────────────

def clean(text: str | None) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text.strip())


def absolute_url(src: str | None) -> str:
    if not src:
        return ""
    if src.startswith("http"):
        return src
    return BASE_URL.rstrip("/") + "/" + src.lstrip("/")


# ── Parser ────────────────────────────────────────────────────────────────────

def parse(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")

    cards = soup.select(CARD_SEL)
    if not cards:
        raise RuntimeError(
            f"No cards found with selector '{CARD_SEL}'. "
            "Re-run mia_dump_html.py to refresh mia_raw.html, "
            "then inspect the HTML to confirm or update CARD_SEL."
        )

    print(f"[INFO] Found {len(cards)} restaurant cards")

    restaurants = []
    for i, card in enumerate(cards):
        name_el     = card.select_one(NAME_SEL)
        location_el = card.select_one(LOCATION_SEL)
        logo_el     = card.select_one(LOGO_SEL)

        name     = clean(name_el.get_text() if name_el else "")
        location = clean(location_el.get_text() if location_el else "")
        logo_url = absolute_url(
            logo_el.get("data-lazy-src") or logo_el.get("src") if logo_el else ""
        )

        if not name:
            print(f"[WARN] Card {i} has no name — skipping")
            continue

        restaurants.append({
            "name":     name,
            "location": location,
            "logo_url": logo_url,
        })

    return restaurants


# ── Save helpers ──────────────────────────────────────────────────────────────

def save_json(data: list[dict], path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"[OK] Saved JSON -> {path}  ({len(data)} records)")


def save_csv(data: list[dict], path: str) -> None:
    if not data:
        return
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["name", "location", "logo_url"])
        writer.writeheader()
        writer.writerows(data)
    print(f"[OK] Saved CSV  -> {path}  ({len(data)} records)")


# ── Entry point ───────────────────────────────────────────────────────────────

def main():
    html_path = Path(INPUT_HTML)
    if not html_path.exists():
        raise FileNotFoundError(
            f"{INPUT_HTML} not found. Run mia_dump_html.py first."
        )

    print(f"[INFO] Reading {html_path} ({html_path.stat().st_size:,} bytes)")
    html = html_path.read_text(encoding="utf-8")

    restaurants = parse(html)

    if not restaurants:
        print("[WARN] No restaurants extracted. Inspect card selectors.")
        return

    save_json(restaurants, OUTPUT_JSON)
    save_csv(restaurants, OUTPUT_CSV)

    print(f"\nSample records:")
    for r in restaurants[:3]:
        print(json.dumps(r, indent=2))

    missing_location = sum(1 for r in restaurants if not r["location"])
    missing_logo     = sum(1 for r in restaurants if not r["logo_url"])
    print(f"\nField coverage ({len(restaurants)} total):")
    print(f"  name:     {len(restaurants)}/{len(restaurants)}")
    print(f"  location: {len(restaurants) - missing_location}/{len(restaurants)}"
          + (f"  ← {missing_location} blank" if missing_location else ""))
    print(f"  logo_url: {len(restaurants) - missing_logo}/{len(restaurants)}"
          + (f"  ← {missing_logo} blank" if missing_logo else ""))


if __name__ == "__main__":
    main()
