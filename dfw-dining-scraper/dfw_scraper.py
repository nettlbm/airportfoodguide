"""DFW restaurants from the LocusLabs map feed the DFW site uses. Usage: python dfw_scraper.py [OUTDIR]  (default: this folder)
DFW's site publishes no hours (only a live open/closed flag), so hours are not available."""
import csv, json, os, re, sys
import requests

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
ACCOUNT = "https://a.locuslabs.com/accounts/A1GKNNFXZEQW1J/v5.json"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131"}
CATS = {"eat": "Restaurant", "eat.coffee": "Coffee", "eat.bar": "Bar"}
LOGO_BASE = "https://img.locuslabs.com/resize/A1GKNNFXZEQW1J/png/transparent/160x160contain/poi"


def main():
    files = requests.get(ACCOUNT, headers=UA, timeout=30).json()["dfw"]["files"]
    pois = requests.get(files["pois"], headers=UA, timeout=60).json()
    rows = []
    for p in pois.values():
        cat = p.get("category", "")
        if cat not in CATS:
            continue
        floor = p["position"]["floorId"]
        if "aaclub" in floor:  # inside the Admirals Club lounge; not on DFW's public dining list
            continue
        m = re.match(r"dfw-terminal([a-e])-(.*)", floor)
        menu = next((l["url"] for l in p.get("links", []) if l.get("type") == "menu"), "")
        web = next((l["url"] for l in p.get("links", []) if l.get("type") != "menu"), "")
        logo_id = (p.get("additionalAttributes") or {}).get("logoUrl", "")
        tags = [k["name"] for k in p.get("keywords", []) if k.get("isDisplayed")]
        rows.append({
            "name": p["name"].strip(),
            "terminal": m.group(1).upper() if m else "",
            "location": p.get("nearbyLandmark", ""),
            "level": m.group(2) if m else floor,
            "after_security": p.get("isAfterSecurity"),
            "type": CATS[cat],
            "hours": "",
            "description": " ".join((p.get("description") or "").split()),
            "tags": ", ".join(tags),
            "phone": p.get("phone", ""),
            "menu_url": menu,
            "website": web,
            "logo": f"{LOGO_BASE}/{logo_id}" if logo_id else "",
            "poi_id": p["poiId"],
        })
    rows.sort(key=lambda r: (r["name"].lower(), r["terminal"], r["location"]))
    cols = list(rows[0].keys())
    with open(f"{OUT}/dfw_restaurants.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    json.dump(rows, open(f"{OUT}/dfw_restaurants.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("done", len(rows), "locations,", len({r["name"] for r in rows}), "unique names")


if __name__ == "__main__":
    main()
