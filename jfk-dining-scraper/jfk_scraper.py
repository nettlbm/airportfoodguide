"""JFK restaurants via the jfkairport.com GraphQL API (bodies are lz-string encoded).
Usage: python jfk_scraper.py [OUTDIR]  (default: this folder)"""
import csv, json, os, sys, time
import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lzs import compress, decompress

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
API = "https://www.jfkairport.com/api/graphql"
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131", "Content-Type": "application/json",
     "Origin": "https://www.jfkairport.com", "Referer": "https://www.jfkairport.com/dine-shop-relax/food"}
KEEP = {"eat": "Restaurant", "eat.bar": "Bar", "eat.coffee": "Coffee"}  # drops shop + eat.vending

LIST_Q = """query GetDinePOIs($airportCode: String!, $options: EnhancedFilterOptions) {
  getDinePOIs(airportCode: $airportCode, options: $options) { results { id name category } pagination { totalResults } } }"""
DETAIL_Q = """query GetPOIDetails($airportCode: String!, $poiId: String!) {
  getPOI(airportCode: $airportCode, id: $poiId) { id name images description category
    formattedHours { days hours } formattedPhone links { type url }
    structureName isAfterSecurity floorName nearbyLandmark displayKeywords mapUrl } }"""


def gql(op, query, variables):
    body = json.dumps(compress(json.dumps({"operationName": op, "variables": variables, "query": query})))
    r = requests.post(API, data=body, headers=H, timeout=60)
    r.raise_for_status()
    j = r.json()
    if isinstance(j, str):
        j = json.loads(decompress(j))
    if j.get("errors"):
        raise RuntimeError(j["errors"][0]["message"])
    return j["data"]


def main():
    results, offset, total = [], 1, None
    while total is None or len(results) < total:  # API caps pageSize at 500
        page = gql("GetDinePOIs", LIST_Q, {"airportCode": "JFK", "options": {"offset": offset, "pageSize": 500}})["getDinePOIs"]
        total = page["pagination"]["totalResults"]
        if not page["results"]:
            break
        results += page["results"]
        offset += 1
    todo = [p for p in results if p["category"] in KEEP]
    print(f"{total} listed, {len(todo)} food/drink (excl. shops & vending)")
    rows = []
    for i, p in enumerate(todo, 1):
        d = gql("GetPOIDetails", DETAIL_Q, {"airportCode": "JFK", "poiId": p["id"]})["getPOI"]
        links = d.get("links") or []
        rows.append({
            "name": d["name"].strip(),
            "terminal": d.get("structureName", ""),
            "location": " ".join(x for x in [d.get("floorName"), d.get("nearbyLandmark")] if x),
            "after_security": d.get("isAfterSecurity"),
            "type": KEEP[d["category"]],
            "hours": " | ".join(f"{h['days']}: {h['hours']}" if (h.get("hours") or "").strip() else h["days"] for h in d.get("formattedHours") or []),
            "description": " ".join((d.get("description") or "").split()),
            "tags": ", ".join(d.get("displayKeywords") or []),
            "phone": d.get("formattedPhone") or "",
            "website": next((l["url"] for l in links if l.get("url")), ""),
            "image": (d.get("images") or [""])[0],
            "poi_id": d["id"],
        })
        if i % 20 == 0:
            print(f"{i}/{len(todo)}", flush=True)
        time.sleep(0.3)
    rows.sort(key=lambda r: (r["name"].lower(), r["terminal"]))
    with open(f"{OUT}/jfk_restaurants.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    json.dump(rows, open(f"{OUT}/jfk_restaurants.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("done", len(rows), "locations,", len({r["name"] for r in rows}), "unique names")


if __name__ == "__main__":
    main()
