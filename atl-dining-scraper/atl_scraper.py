import json
import os
from typing import Any, Dict, Iterable, List, Set, Tuple
import requests
import pandas as pd

# =========================
# SETTINGS
# =========================
URL = "https://cdn.wayfinder.acquiredigital.com/live/mapdata/api/97136e9f751b0bf4-445bd581177bcf56a505d0e6f4a5c2b0"

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_JSON = os.path.join(HERE, "atl_dine.json")
OUT_CSV = os.path.join(HERE, "atl_dine.csv")

# If you want to broaden/narrow what counts as "food-ish", edit this set.
FOOD_SIGNAL_TAGS = {
    "Burgers", "Sandwiches", "Pizza", "Tacos", "Wings", "Salads", "Breakfast",
    "Coffee", "Tea", "Beer", "Wine", "Cocktails",
    "Ice Cream", "Gelato",
    "Candy", "Chocolate", "Pralines", "Fudge", "Caramels", "Candy Apples",
    "Cakes", "Pastries", "Donuts", "Bagels", "Cookies",
    "Smoothies", "Juice",
    "Fries", "Nachos",
}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    )
}


# =========================
# HELPERS
# =========================
def norm(s: Any) -> str:
    return " ".join(str(s or "").split()).strip()


def fetch_payload(url: str) -> dict:
    r = requests.get(url, headers=HEADERS, timeout=60)
    r.raise_for_status()
    return r.json()


def looks_like_place_record(d: Dict[str, Any]) -> bool:
    """
    Heuristic: records representing a place/destination usually have these fields.
    """
    if not isinstance(d, dict):
        return False
    if "name" not in d or "categories" not in d:
        return False

    common = ("description", "location_description", "opening_txt", "opening_arr", "tags", "object")
    return any(k in d for k in common)


def walk_dicts(obj: Any) -> Iterable[Dict[str, Any]]:
    """
    Yields every dict found in a nested JSON structure.
    """
    if isinstance(obj, dict):
        yield obj
        for v in obj.values():
            yield from walk_dicts(v)
    elif isinstance(obj, list):
        for item in obj:
            yield from walk_dicts(item)


def normalize_categories(cat: Any) -> List[str]:
    """
    categories is often a dict like {"8363":"Dine", ...}
    Sometimes could be list/other. Return list of category names.
    """
    if isinstance(cat, dict):
        return [norm(v) for v in cat.values() if norm(v)]
    if isinstance(cat, list):
        return [norm(x) for x in cat if norm(x)]
    return []


def normalize_tags(tags: Any) -> List[str]:
    if isinstance(tags, list):
        return [norm(x) for x in tags if norm(x)]
    return []


def include_in_dine_like(item: Dict[str, Any]) -> bool:
    """
    Fix A logic:
      - include if category includes "Dine"
      - OR include if category includes "Counter Service" AND food-ish tags exist
        (captures things like Savannah's Candy Kitchen categorized as Shop + Counter Service)
    """
    cats = set(normalize_categories(item.get("categories") or {}))
    tags = set(normalize_tags(item.get("tags") or []))

    if "Dine" in cats:
        return True

    if "Counter Service" in cats and (tags & FOOD_SIGNAL_TAGS):
        return True

    return False


def extract_dine_like_records(payload: dict) -> List[Dict[str, Any]]:
    """
    Walk entire payload, find place records, apply include_in_dine_like(), dedupe,
    and return normalized rows.
    """
    seen: Set[Tuple[str, str]] = set()
    out: List[Dict[str, Any]] = []

    for d in walk_dicts(payload):
        if not looks_like_place_record(d):
            continue

        name = norm(d.get("name"))
        obj_id = norm(d.get("object"))
        if not name:
            continue

        if not include_in_dine_like(d):
            continue

        # Dedup by (name, object). This keeps multiple locations while removing true duplicates.
        dedup_key = (name, obj_id)
        if dedup_key in seen:
            continue
        seen.add(dedup_key)

        categories = normalize_categories(d.get("categories"))
        tags = normalize_tags(d.get("tags"))

        out.append({
            "name": name,
            "description": d.get("description"),
            "location": d.get("location_description"),
            "opening_hours_text": d.get("opening_txt"),
            "opening_hours_struct": json.dumps(d.get("opening_arr"), ensure_ascii=False),
            "categories": ", ".join(categories),
            "tags": ", ".join(tags),
            "floor_name": d.get("floor_name"),
            "node": d.get("node"),
            "object": obj_id,
            "logo": d.get("logo"),
            "map_logo": d.get("map_logo"),
            "destination_photo": d.get("destination_photo"),
            "website": d.get("website"),
            "phone_number": d.get("phone_number"),
        })

    out.sort(key=lambda x: (x["name"].lower(), norm(x.get("location")).lower()))
    return out


# =========================
# MAIN
# =========================
def main():
    payload = fetch_payload(URL)
    dine_like = extract_dine_like_records(payload)

    print(f"Total Dine-like records found: {len(dine_like)}")

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(dine_like, f, ensure_ascii=False, indent=2)

    pd.DataFrame(dine_like).to_csv(OUT_CSV, index=False, encoding="utf-8")

    print(f"✅ Wrote: {OUT_JSON}")
    print(f"✅ Wrote: {OUT_CSV}")


if __name__ == "__main__":
    main()
