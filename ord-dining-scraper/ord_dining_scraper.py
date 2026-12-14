"""
ORD Dining Scraper
==================
Parses restaurant data from the locally saved ord_raw.html
(fetched from https://www.flychicago.com/ohare/eatshopmore/eat/Pages/default.aspx).

NOTE: Run ord_dump_html.py first, then inspect ord_raw.html to confirm
or update the selectors in the Config section below.

Output:
    ord_restaurants.json    — full structured data
    ord_restaurants.csv     — flat spreadsheet-friendly export
"""

import json
import csv
import re
from pathlib import Path
from bs4 import BeautifulSoup


# ── Config ────────────────────────────────────────────────────────────────────
# TODO: Run ord_dump_html.py, inspect ord_raw.html, then update these selectors.

INPUT_HTML   = "ord_raw.html"
OUTPUT_JSON  = "ord_restaurants.json"
OUTPUT_CSV   = "ord_restaurants.csv"

BASE_URL     = "https://www.flychicago.com"

# Candidate selector sets tried in order; first that returns ≥3 results wins.
CARD_SELECTORS = [
    "article",
    "[class*='card']",
    "[class*='listing']",
    "[class*='item']",
    "[class*='venue']",
    "[class*='restaurant']",
    "[class*='ms-rtestate']",   # SharePoint rich-text elements
    "li",
    "tr",
]

NAME_SELECTORS     = ["h2", "h3", "h4", "[class*='name']", "[class*='title']",
                      "strong", "b"]
LOCATION_SELECTORS = ["[class*='terminal']", "[class*='location']",
                      "[class*='concourse']", "[class*='gate']", "p", "td"]
LOGO_SELECTORS     = ["img[class*='logo']", "img"]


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


def select_first(tag, selectors: list[str]):
    for sel in selectors:
        el = tag.select_one(sel)
        if el:
            return el
    return None


# ── Parser ────────────────────────────────────────────────────────────────────

def find_cards(soup: BeautifulSoup):
    for sel in CARD_SELECTORS:
        cards = soup.select(sel)
        if len(cards) >= 3:
            print(f"[INFO] Card selector used: '{sel}'  ({len(cards)} cards)")
            return cards
    return []


def parse(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")

    cards = find_cards(soup)
    if not cards:
        raise RuntimeError(
            "Could not auto-detect restaurant cards in ord_raw.html.\n"
            "Steps to fix:\n"
            "  1. Run ord_dump_html.py to refresh/inspect the HTML.\n"
            "  2. Open ord_raw.html and find a repeated structure wrapping\n"
            "     each restaurant entry.\n"
            "  3. Update CARD_SELECTORS (and NAME/LOCATION/LOGO_SELECTORS)\n"
            "     in this file to match."
        )

    restaurants = []
    seen_names: set[str] = set()

    for i, card in enumerate(cards):
        name_el     = select_first(card, NAME_SELECTORS)
        location_el = select_first(card, LOCATION_SELECTORS)
        logo_el     = select_first(card, LOGO_SELECTORS)

        name     = clean(name_el.get_text() if name_el else "")
        location = clean(location_el.get_text() if location_el else "")
        logo_url = absolute_url(logo_el.get("src") if logo_el else "")

        if not name or name in seen_names:
            continue
        seen_names.add(name)

        skip_words = {"dining", "shopping", "services", "filter", "eat",
                      "shop", "more", "menu", "navigation"}
        if len(name) > 80 or name.lower() in skip_words:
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
            f"{INPUT_HTML} not found. Run ord_dump_html.py first."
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
