"""ORD (O'Hare) restaurants from the LocusLabs map feed that flychicago.com uses.
Usage: python ord_scraper.py [OUTDIR]  (default: this folder)"""
import csv, json, os, re, sys
import requests

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
ACCOUNT = "https://a.locuslabs.com/accounts/A1UY6J33FTHAJ8/v5.json"
LOGO_BASE = "https://img.locuslabs.com/resize/A1UY6J33FTHAJ8/png/transparent/160x160contain/poi"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131"}
CATS = {"eat": "Restaurant", "eat.coffee": "Coffee", "eat.bar": "Bar"}
DAYS = {"Mo": "Mon", "Tu": "Tue", "We": "Wed", "Th": "Thu", "Fr": "Fri", "Sa": "Sat", "Su": "Sun"}


def t12(hhmm):
    h, m = map(int, hhmm.split(":"))
    h %= 24
    return f"{(h % 12) or 12}:{m:02d} {'AM' if h < 12 else 'PM'}"


def hours_text(osm):
    """'Mo-Su 06:00-21:00; Sa 07:00-20:00' -> 'Mon-Sun 6:00 AM - 9:00 PM; Sat 7:00 AM - 8:00 PM'."""
    osm = (osm or "").strip()
    if not osm:
        return ""
    if osm in ("24/7", "Mo-Su 00:00-24:00", "Mo-Su 00:00-23:59"):
        return "Open 24 hours"
    parts = []
    for rule in osm.split(";"):
        rule = rule.strip()
        m = re.fullmatch(r"([A-Za-z,\- ]+?)\s+(\d{1,2}:\d{2})-(\d{1,2}:\d{2})", rule)
        if not m:
            parts.append(rule)
            continue
        days = re.sub(r"\b(Mo|Tu|We|Th|Fr|Sa|Su)\b", lambda d: DAYS[d.group(1)], m.group(1)).strip()
        if m.group(2) == "00:00" and m.group(3) in ("24:00", "23:59"):
            parts.append(f"{days} open 24 hours")
        else:
            parts.append(f"{days} {t12(m.group(2))} - {t12(m.group(3))}")
    return "; ".join(parts)


def main():
    files = requests.get(ACCOUNT, headers=UA, timeout=30).json()["ord"]["files"]
    pois = requests.get(files["pois"], headers=UA, timeout=60).json()
    rows = []
    for p in pois.values():
        cat = p.get("category", "")
        if cat not in CATS:
            continue
        floor = p["position"]["floorId"]
        m = re.match(r"ord-terminal(\d)-(.*)", floor)
        if not m:  # e.g. ord-hilton-upper: the airport hotel, not a terminal
            continue
        logo_id = (p.get("additionalAttributes") or {}).get("logoUrl", "")
        rows.append({
            "name": p["name"].strip(),
            "terminal": m.group(1),
            "location": p.get("nearbyLandmark", ""),
            "level": m.group(2),
            "after_security": p.get("isAfterSecurity"),
            "type": CATS[cat],
            "hours": hours_text(p.get("operationHours")),
            "hours_raw": p.get("operationHours", ""),
            "description": " ".join((p.get("description") or "").split()),
            "tags": ", ".join(k["name"] for k in p.get("keywords", []) if k.get("isDisplayed")),
            "logo": f"{LOGO_BASE}/{logo_id}" if logo_id else "",
            "poi_id": p["poiId"],
        })
    rows.sort(key=lambda r: (r["name"].lower(), r["terminal"], r["location"]))
    with open(f"{OUT}/ord_restaurants.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    json.dump(rows, open(f"{OUT}/ord_restaurants.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("done", len(rows), "locations,", len({r["name"] for r in rows}), "unique names,",
          sum(1 for r in rows if r["hours"]), "with hours")


if __name__ == "__main__":
    main()
