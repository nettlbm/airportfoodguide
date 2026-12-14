"""MIA restaurants from the shopmiamiairport.com directory API (Servy platform).
Usage: python mia_scraper.py [OUTDIR]  (default: this folder)

Keeps only restaurant fields. The API also returns operator contact details (names, emails,
phone numbers of staff); those are deliberately never read or saved.
MIA's directory gives location only at terminal level (North / Central / South)."""
import csv, html, json, os, re, sys
import requests

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
API = ("https://gw.poweredbyservy.com/pax2/v2/api/products/displayCollection?collectionId=akjdka434qd3ersMIAdirectory"
       "&filterComponentId=filterComponentIdForDirectoryPageMIA&timezone=America%2FNew_York&page={page}&pageSize=100")
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131", "Content-Type": "application/json",
     "Origin": "https://www.shopmiamiairport.com", "Referer": "https://www.shopmiamiairport.com/"}
FOOD = {"Dine", "Sandwiches", "Coffee & Tea", "Breakfast", "Bakery / Desserts", "Salads", "Burgers", "Fast Food",
        "Vegetarian / Vegan", "Seafood", "Local Flavors", "Pizza", "Appetizers / Small Plates", "Soups", "Food Court",
        "American", "Shakes / Smoothies", "Mexican", "Grab Snacks"}
NOT_FOOD = {"Shop", "Duty Free", "News & Gifts", "Tech", "Relax/Spa"}
DAY_ORDER = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def t12(h, m):
    h = int(h) % 24
    return f"{(h % 12) or 12}:{int(m):02d} {'AM' if h < 12 else 'PM'}"


def hours_text(timings):
    parts = []
    for t in timings or []:
        days = sorted(t.get("dayOfWeek") or [], key=lambda d: DAY_ORDER.index(d) if d in DAY_ORDER else 9)
        if not days:
            continue
        span = "Mon-Sun" if len(days) == 7 else ", ".join(days)
        sh, sm, eh, em = t.get("startHour"), t.get("startMin") or "00", t.get("endHour"), t.get("endMin") or "00"
        if sh is None or eh is None:
            continue
        if (sh, sm) == ("00", "00") and (eh, em) in (("23", "59"), ("24", "00"), ("00", "00")):
            parts.append(f"{span} open 24 hours" if span != "Mon-Sun" else "Open 24 hours")
        else:
            parts.append(f"{span} {t12(sh, sm)} - {t12(eh, em)}")
    return "; ".join(parts)


def clean_desc(text):
    t = html.unescape(re.sub(r"<[^>]+>", " ", text or ""))
    t = re.split(r"(?i)hours of operation|mobile ordering", t)[0]
    return " ".join(t.split()).strip(" :-")


def main():
    items, page = [], 0
    while True:
        d = requests.get(API.format(page=page), headers=H, timeout=60).json()["data"]
        items += d["items"]
        page += 1
        if page >= d["pagination"]["totalPages"]:
            break
    rows = []
    for it in items:
        cats = {v["name"] for v in (it.get("shopCategory") or {}).get("values", [])}
        if not (cats & FOOD) or (cats & NOT_FOOD) or not it.get("active", True):
            continue
        rows.append({
            "name": html.unescape(it.get("storeDisplayName") or it["name"]).strip(),
            "terminal": (it.get("terminal") or {}).get("displayLabel") or it.get("location", ""),
            "pre_security": bool(it.get("isPresecurity")),
            "sector": (it.get("sector") or {}).get("value", ""),
            "hours": hours_text(it.get("shopTimings")),
            "categories": ", ".join(sorted(cats - {"Order MIA2Go", "MIA10Off", "Default", "Dine"})),
            "description": clean_desc(it.get("description")),
            "logo": it.get("shopBrandImageUrl") or "",
            "store_code": it.get("storeCode", ""),
        })
    rows.sort(key=lambda r: (r["name"].lower(), r["terminal"]))
    with open(f"{OUT}/mia_restaurants.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    json.dump(rows, open(f"{OUT}/mia_restaurants.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("done", len(rows), "locations,", len({r["name"] for r in rows}), "unique names,",
          sum(1 for r in rows if r["hours"]), "with hours")


if __name__ == "__main__":
    main()
