"""Build los-angeles-airport-restaurants.html from lax_restaurants.json.

    python lax-dining-scraper/lax_scraper.py       # refresh lax_restaurants.json
    python lax-dining-scraper/build_lax_page.py    # regenerate the Los Angeles page (--review lists cuisine guesses)

Edit LAX wording here, not in the HTML. Shared layout and helpers: page-builder/airport_page.py.
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "page-builder"))
from airport_page import *  # noqa: E402,F403

AREAS = [("1", "Terminal 1", "T1"), ("2", "Terminal 2", "T2"), ("3", "Terminal 3", "T3"), ("4", "Terminal 4", "T4"),
         ("5", "Terminal 5", "T5"), ("6", "Terminal 6", "T6"), ("7", "Terminal 7", "T7"), ("8", "Terminal 8", "T8"),
         ("B", "Tom Bradley International (TBIT)", "TBIT")]

CUISINE = {
    "Coffee & Bakery": ["Alfred", "Dunkin' Donuts", "Einstein Bros. Bagels", "Klatch Coffee", "LAMILL Coffee",
                        "Peet's Coffee", "Starbucks", "Starbucks (Arrivals)", "Starbucks Evenings",
                        "The Coffee Bean & Tea Leaf", "Urth Caffe & Bar", "Homeboy Café", "Playa Cafe",
                        "Randy's Donuts and Hilltop Coffee + Kitchen", "Pret A Manger", "Beecher’s Handmade Cheese"],
    "Bar & Grill": ["Barney's Beanery", "Club 42 Tequila Bar & Bites", "Engine Co. No. 28", "Reilly's Irish Pub",
                    "Rock & Brews Concert Bar and Grill", "Rolling Stone Bar & Grill", "Santa Monica Brew Works",
                    "SeaLegs Wine Bar", "Stella Artois Bar", "The Wine Bar by Wolfgang Puck", "Point the Way Cafe",
                    "Ashland Hill", "B Grill By BOA Steakhouse", "Crowns LAX", "Navarre"],
    "American": ["BLD", "BUILT (Custom Burgers)", "Double Smash", "Harvest Market", "ink.sack", "Jersey Mike's",
                 "LA Life Market", "Marathon Burger", "The Counter Custom Built Burgers", "The Habit Burger Grill",
                 "The Kitchen by Wolfgang Puck", "Umami Burger", "Wolfgang Puck Express", "Fat Sal's", "NATIVE",
                 "Natural Break"],
    "Fast Food": ["Burger King", "Carl's Jr.", "Chick-Fil-A", "Chicken Guy", "Kentucky Fried Chicken", "Chicken + Beer"],
    "Mexican": ["Border Grill", "Loteria!! Grill", "Wahoo's Fish Taco"],
    "Asian": ["Chaya Sushi", "Kogi BBQ", "P.F. Chang's", "Panda Express", "Pick Up Stix", "Santouka Ramen"],
    "Italian": ["800 Degrees Pizza", "California Pizza Kitchen", "Fresh Brothers Pizza & Sandwiches", "Pizza Please",
                "Sammy's Woodfired Pizza", "WPizza", "WPizza by Wolfgang Puck"],
    "Seafood": ["SLAPFISH Modern Seafood Shack"],
    "Healthy": ["CAVA", "Earthbar", "Jamba", "Wetzels / Qwench"],
    "Bakery & Desserts": ["Vanilla Bake Shop"],
}
CUISINE_OF = {x: c for c, names in CUISINE.items() for x in names}

# Los Angeles-born restaurants called out in the text (only those present are mentioned).
LOCAL = ["Randy's Donuts and Hilltop Coffee + Kitchen", "Kogi BBQ", "Urth Caffe & Bar", "Loteria!! Grill", "Border Grill",
         "Barney's Beanery", "Homeboy Café", "Umami Burger", "Chaya Sushi", "ink.sack", "BLD", "LAMILL Coffee",
         "Alfred", "Earthbar", "Fat Sal's", "800 Degrees Pizza", "Vanilla Bake Shop", "Santa Monica Brew Works",
         "Point the Way Cafe", "Ashland Hill", "The Counter Custom Built Burgers"]


def gate_of(r):
    loc = r["location"] or "Terminal"
    loc = loc.replace(" - ", ", ")
    return loc + (" (before security)" if r["after_security"] == "no" else "")


def raw_logos():
    p = os.path.join(HERE, "lax_logos_raw.json")
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}


def main():
    stdout_utf8()
    data = json.load(open(os.path.join(HERE, "lax_restaurants.json"), encoding="utf-8"))
    rows = []
    for r in data:
        key = r["terminal"].replace("Terminal ", "").strip()
        cuisine = CUISINE_OF.get(r["name"]) or guess_cuisine(r["name"], r["tags"], r["description"])
        rows.append({"name": r["name"], "concourse": key, "gate": gate_of(r), "hours": norm_hours(r["hours"]),
                     "cuisine": cuisine, "desc": first_sentence(r["description"], fallback_desc(cuisine, f"LAX {r['terminal'].replace('Terminal B', 'Tom Bradley International')}")),
                     "features": features_from(r["tags"]), "logo": r["logo"]})
    rows.sort(key=lambda r: (r["name"].lower(), r["concourse"]))
    used = {r["concourse"] for r in rows}
    areas = [a for a in AREAS if a[0] in used]
    S = Stats(rows, areas)
    if "--review" in sys.argv:
        for x in S.names:
            print(f"{x} -> {S.cuisine[x]}{'' if x in CUISINE_OF else '  (GUESS)'}")
        return
    local = S.present(LOCAL)
    t = lambda k: S.label[k]

    intro = [
        f"Los Angeles International Airport (LAX) is one of the busiest airports in the world, and its food reflects the city around it. "
        f"Los Angeles airport restaurants add up to {S.total} dining locations &mdash; {S.unique} different restaurants, cafes, and bars &mdash; "
        "spread across Terminals 1 through 8 and the Tom Bradley International Terminal (TBIT). "
        "Whether you need a quick coffee before an early flight or a sit-down meal on a long layover, there is a good option near your gate.",
        f"Food at LAX leans heavily on Los Angeles favorites. Look for {name_list(local[:8])} alongside national names like "
        f"Starbucks, Chick-fil-A, and Panda Express. The most common types of food at LAX are "
        f"{plain_list(cuisine_label(c) for c in S.top_cuisines(4))}.",
        f"Getting food in Los Angeles Airport is easiest when you know your terminal. {t(S.biggest)} has the most choice with "
        f"{len(S.per[S.biggest])} restaurants, followed by {t(S.ranked[1])} with {len(S.per[S.ranked[1]])}. "
        "Most restaurants are past security on the departure level, so eat after you clear the checkpoint. "
        "The sections below list every restaurant by terminal with its location and hours, so you can plan your meal before you get to the airport.",
    ]
    where = (f"LAX is a horseshoe of nine terminals around a central loop road. Use the terminal buttons above to jump to the "
             f"section for your departure terminal, or browse all {S.total} Los Angeles airport restaurants with the search and cuisine "
             "filters below. Some terminals are connected behind security, but walks between them can be long, "
             "so the closest choice is usually in your own terminal.")
    sections = [
        ("Local Los Angeles Restaurants at LAX",
         "LAX gives you a real taste of Los Angeles without leaving the terminal: "
         + "; ".join(f"{n(x)} ({S.where(x)})" for x in local)
         + ". These are worth seeking out over the chains you can find in any airport."),
        ("LAX Restaurant Hours", hours_paragraph(S, "Los Angeles", "LAX")),
    ]
    faq = [
        ("What restaurants are in Los Angeles Airport?",
         f"Los Angeles International Airport (LAX) has {S.total} restaurant, cafe, and bar locations ({S.unique} different restaurants) "
         f"across Terminals 1 through 8 and the Tom Bradley International Terminal, including {', '.join(local[:6])}."),
        ("Which LAX terminal has the best food?",
         f"{t(S.biggest)} has the most dining options at LAX, with {len(S.per[S.biggest])} different restaurants. "
         + " ".join(f"{t(k)} has {len(S.per[k])}." for k in S.ranked[1:])),
        ("Does LAX have local Los Angeles restaurants?",
         f"Yes. LAX has many Los Angeles favorites, including {', '.join(local[:10])}."),
        ("Can I get food before security at LAX?",
         "Most LAX restaurants are after security on the departure level. A few are before security, including "
         + ", ".join(sorted({f"{r['name']} ({t(r['concourse'])})" for r in rows if "before security" in r["gate"]})) + "."),
    ] + hours_faq(S, "Los Angeles", "LAX")
    build({
        "code": "LAX", "city": "Los Angeles", "page": "los-angeles-airport-restaurants.html",
        "airport": "Los Angeles International Airport", "place": "Los Angeles, CA", "area_word": "Terminal",
        "hero_areas": "Terminals 1\u20138 + TBIT", "areas": areas, "rows": rows, "stats": S, "hours_published": True,
        "logo_cache": os.path.join(HERE, "logos_cache.json"), "logo_raw": raw_logos(),
        "meta_desc": f"Browse all {S.total} restaurants at Los Angeles Airport (LAX). Find food by terminal, cuisine, and hours, from Randy's Donuts to Kogi BBQ.",
        "intro": intro, "where": where, "sections": sections, "faq": faq,
        "area_desc": {k: area_desc(S, k, local) for k in S.keys},
        "map": {"lat": 33.9416, "lon": -118.4085,
                "text": "LAX&rsquo;s terminals ring a one-way loop road (World Way) in a U shape, with the Tom Bradley International Terminal at the far end. The map below shows the full airport layout."},
    })
    report_guesses(rows, CUISINE_OF)


if __name__ == "__main__":
    main()
