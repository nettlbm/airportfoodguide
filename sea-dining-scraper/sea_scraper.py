"""SEA restaurants from exploresea.org (listing page + each detail page for hours). Usage: python sea_scraper.py [OUTDIR]  (default: this folder)"""
import csv, json, os, re, sys, time
import requests
from bs4 import BeautifulSoup

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36"}
BASE = "https://exploresea.org/dining/"


def txt(el):
    return " ".join(el.get_text(" ").split()) if el else ""


def main():
    soup = BeautifulSoup(requests.get(BASE, headers=UA, timeout=30).text, "html.parser")
    rows = []
    for tile in soup.select("div.single-tile[data-concept-name]"):
        a = tile.select_one(".concept-name a")
        classes = [c for c in tile.get("class", []) if c != "single-tile"]
        rows.append({
            "name": txt(a),
            "url": a["href"],
            "location": txt(tile.select_one(".concept-nearby")),
            "gate_area": ", ".join(c.replace("gate-", "").upper() for c in classes if c.startswith("gate-")),
            "categories": ", ".join(c for c in classes if not c.startswith("gate-")),
            "photo": (tile.select_one(".concept-initial-image img") or {}).get("src", ""),
        })

    for i, r in enumerate(rows, 1):
        d = BeautifulSoup(requests.get(r["url"], headers=UA, timeout=30).text, "html.parser")
        r["hours"] = " | ".join(
            f"{txt(tr.select_one('.row-days'))}: {txt(tr.select_one('.row-times'))}"
            for tr in d.select("table.hours-table tr")
        )
        r["description"] = txt(d.select_one(".content-single-concept-info .concept-description"))
        logo = d.select_one("img.concept-logo")
        r["logo"] = logo["src"] if logo else ""
        r["location"] = txt(d.select_one(".content-single-concept-info .concept-nearby")) or r["location"]
        print(f"{i}/{len(rows)} {r['name']}", flush=True)
        time.sleep(0.5)

    cols = ["name", "location", "gate_area", "hours", "categories", "description", "logo", "photo", "url"]
    with open(f"{OUT}/sea_restaurants.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    with open(f"{OUT}/sea_restaurants.json", "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)
    print("done", len(rows))


if __name__ == "__main__":
    main()
