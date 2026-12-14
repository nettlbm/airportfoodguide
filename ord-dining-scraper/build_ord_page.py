"""Build chicago-airport-restaurants.html from ord_restaurants.json.

    python ord-dining-scraper/ord_scraper.py       # refresh ord_restaurants.json
    python ord-dining-scraper/build_ord_page.py    # regenerate the Chicago page (--review lists cuisine guesses)

Edit ORD wording here, not in the HTML. Shared layout and helpers: page-builder/airport_page.py.
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "page-builder"))
from airport_page import *  # noqa: E402,F403

AREAS = [("1", "Terminal 1", "T1"), ("2", "Terminal 2", "T2"), ("3", "Terminal 3", "T3"), ("5", "Terminal 5", "T5")]
CONCOURSES = {"1": "B and C", "2": "E and F", "3": "G, H, K, and L", "5": "M"}
NAME_FIXES = {"Dunkin' Express": "Dunkin'", "Protein Bar & Kitchen Kiosk": "Protein Bar and Kitchen"}
BAD_HOURS = {"Mon-Sun 12:00 PM - 12:00 PM"}   # feed error; shown as not listed

CUISINE = {
    "Coffee & Bakery": ["Baskin Robbins & Dunkin'", "Brioche Dorée", "Cafe Zoot!", "Café Descartes", "Dunkin'",
                        "Fulton Street Cafe", "Great American Bagel Company", "Metropolis Coffee Company",
                        "Publican Quality Bread", "Starbucks", "Veteran Roasters/Brown Sugar Bakery", "Soli on the Fly"],
    "Bar & Grill": ["Bar Siena", "Beaudevin Wine Bar", "Billy Goat Tavern and Grill", "Bubbles Wine Bar",
                    "Chicago Cubs Bar & Grill", "Chili's", "Connect Bar", "Facades Bar", "Galileo Bar & Grill",
                    "Goose Island Beer Company", "Hub 51", "ICE Dishes & Drinks", "Jazz Bar", "O'Briens Restaurant & Bar",
                    "Publican Tavern", "Rush Street Bar", "Skybridge Bar & Grill", "Skyscrapers Bar", "Sports Edition Bar",
                    "Stanley's Blackhawks Kitchen & Tap", "The Bronze Tap", "The Dearborn", "The Hampton Social"],
    "American": ["America's Dog", "BJ's Gourmet Market", "Berghoff Cafe", "Burger Federation", "Butcher & The Burger",
                 "CHI Life Market", "Carry Out/Carry On", "Chicago Neighborhood Market & Goods", "Ciao Gourmet Market",
                 "Eli's Cheesecake - Home Run Inn Pizza - Vienna Beef", "Farmers Market", "Fresh Market on the Go",
                 "Gold Coast Dogs", "Green Market", "R.J. Grunts Burgers & Fries", "Summer House Santa Monica",
                 "The Goddess and Grocer"],
    "Fast Food": ["Burger King", "Chick-fil-A", "McDonald's", "Subway"],
    "Mexican": ["Burrito Beach", "Tortas Frontera by Rick Bayless"],
    "Latin & Caribbean": ["Half Moon Empanadas"],
    "Asian": ["Big Bowl", "Manchu Wok", "Wicker Park Market", "Wicker Park Sushi Bar", "Wow Bao"],
    "Italian": ["Home Run Inn Pizza", "Macaroni Grill", "Pronto Sandwiches", "Reggio's Chicago Style Pizza",
                "The Bronze Pizza", "Tocco", "Tuscany Café", "Wolfgang Puck Express"],
    "Healthy": ["B-Smooth, Smoothies & Salads", "Jamba Juice", "La Tapenade Mediterranean Café", "Protein Bar and Kitchen",
                "Salad Works", "Smoothie King", "Urban Olive"],
    "Bakery & Desserts": ["Auntie Anne's", "Garrett Popcorn Shops", "Nuts on Clark", "Rocky Mountain Chocolate Factory"],
}
CUISINE_OF = {x: c for c, names in CUISINE.items() for x in names}

# Chicago restaurants called out in the text (only those present are mentioned).
LOCAL = ["Billy Goat Tavern and Grill", "Tortas Frontera by Rick Bayless", "Garrett Popcorn Shops", "Goose Island Beer Company",
         "Berghoff Cafe", "Home Run Inn Pizza", "Reggio's Chicago Style Pizza", "Gold Coast Dogs",
         "Eli's Cheesecake - Home Run Inn Pizza - Vienna Beef", "Publican Tavern", "Publican Quality Bread",
         "Metropolis Coffee Company", "Nuts on Clark", "Big Bowl", "Wow Bao", "Hub 51", "R.J. Grunts Burgers & Fries",
         "The Hampton Social", "The Goddess and Grocer", "Veteran Roasters/Brown Sugar Bakery", "Chicago Cubs Bar & Grill",
         "Stanley's Blackhawks Kitchen & Tap", "Protein Bar and Kitchen", "Burrito Beach"]
SKIP = {"grab and go", "grab & go", "snacks", "comfort food", "american", "restaurant", "bottled water", "local", "tv",
        "chicago food", "gifts", "chicago souvenirs", "chicago cubs apparel", "sandwiched"}


def main():
    stdout_utf8()
    data = json.load(open(os.path.join(HERE, "ord_restaurants.json"), encoding="utf-8"))
    rows = []
    for r in data:
        name = NAME_FIXES.get(r["name"], r["name"])
        key = r["terminal"]
        label = f"Terminal {key}"
        gate = r["location"].strip() or label
        if str(r["after_security"]) in ("False", "false"):
            gate += " (before security)"
        hours = "" if r["hours"] in BAD_HOURS else norm_hours(r["hours"])
        cuisine = CUISINE_OF.get(name) or guess_cuisine(name, r["tags"])
        rows.append({"name": name, "concourse": key, "gate": gate, "hours": hours, "cuisine": cuisine,
                     "desc": first_sentence(r["description"], fallback_desc(cuisine, f"O'Hare {label}")),
                     "features": features_from(r["tags"], SKIP), "logo": r["logo"]})
    rows.sort(key=lambda r: (r["name"].lower(), r["concourse"], r["gate"]))
    S = Stats(rows, AREAS)
    if "--review" in sys.argv:
        for x in S.names:
            print(f"{x} -> {S.cuisine[x]}{'' if x in CUISINE_OF else '  (GUESS)'}")
        return
    local = S.present(LOCAL)
    t = lambda k: S.label[k]
    hotdogs = S.present(["Gold Coast Dogs", "America's Dog", "Eli's Cheesecake - Home Run Inn Pizza - Vienna Beef"])
    pizza = S.present(["Home Run Inn Pizza", "Reggio's Chicago Style Pizza", "Eli's Cheesecake - Home Run Inn Pizza - Vienna Beef"])

    intro = [
        "O&rsquo;Hare International Airport (ORD) is Chicago&rsquo;s main airport and one of the busiest in the world, and it has a food "
        f"scene to match. Chicago airport restaurants at O&rsquo;Hare add up to {S.total} dining locations &mdash; {S.unique} different "
        "restaurants, cafes, and bars &mdash; spread across Terminals 1, 2, 3, and 5. Whether you have a quick connection or a long "
        "layover, there is a good place to eat close to your gate.",
        f"Food at O&rsquo;Hare is proudly Chicago. You can grab deep-dish and tavern-style pizza from {name_list(pizza[:2])}, a Chicago-style hot dog "
        f"from {name_list(hotdogs[:2])}, Garrett Popcorn, and Mexican tortas from Rick Bayless, alongside national names like Starbucks and "
        f"McDonald&rsquo;s. The most common types of food at ORD are {plain_list(cuisine_label(c) for c in S.top_cuisines(4))}.",
        f"Finding food in Chicago O&rsquo;Hare Airport is easiest when you know your terminal. {t(S.biggest)} has the most choice with "
        f"{len(S.per[S.biggest])} different restaurants, followed by {t(S.ranked[1])} with {len(S.per[S.ranked[1]])}. The sections below list "
        "every restaurant by terminal with its nearest gate and hours, so you can plan your meal before you get to the airport.",
    ]
    where = ("O&rsquo;Hare&rsquo;s domestic Terminals 1, 2, and 3 are connected behind security, so you can walk between their concourses "
             "(B and C in Terminal 1, E and F in Terminal 2, and G, H, K, and L in Terminal 3). Terminal 5, the international terminal with "
             f"the M gates, is reached by the airport train. Use the terminal buttons above to jump to your section, or browse all {S.total} "
             "Chicago airport restaurants with the search and cuisine filters below.")
    sections = [
        ("Local Chicago Restaurants at O&rsquo;Hare",
         "O&rsquo;Hare is one of the best airports for a taste of the city. Chicago favorites here include "
         + "; ".join(f"{n(x)} ({S.where(x)})" for x in local) + "."),
        ("Chicago Pizza and Hot Dogs at ORD",
         f"For Chicago pizza, try {'; '.join(f'{n(x)} ({S.where(x)})' for x in pizza)}. For a hot dog, head to "
         f"{'; '.join(f'{n(x)} ({S.where(x)})' for x in hotdogs)}."),
        ("O&rsquo;Hare Restaurant Hours", hours_paragraph(S, "Chicago O’Hare", "ORD")),
    ]
    faq = [
        ("What restaurants are in Chicago O'Hare Airport?",
         f"Chicago O'Hare International Airport (ORD) has {S.total} restaurant, cafe, and bar locations ({S.unique} different "
         f"restaurants) across Terminals 1, 2, 3, and 5, including {', '.join(local[:6])}."),
        ("Which O'Hare terminal has the best food?",
         f"{t(S.biggest)} has the most dining options at ORD, with {len(S.per[S.biggest])} different restaurants. "
         + " ".join(f"{t(k)} has {len(S.per[k])}." for k in S.ranked[1:])),
        ("Where can I get Chicago-style pizza at O'Hare?",
         "Chicago pizza at O'Hare is available at " + ", ".join(f"{x} ({S.where(x)})" for x in pizza) + "."),
        ("Where can I get a Chicago hot dog at O'Hare?",
         "Chicago-style hot dogs at O'Hare are served at " + ", ".join(f"{x} ({S.where(x)})" for x in hotdogs) + "."),
        ("Does O'Hare have local Chicago restaurants?",
         f"Yes. O'Hare has many Chicago restaurants, including {', '.join(local[:10])}."),
    ] + hours_faq(S, "Chicago O'Hare", "ORD")
    descs = {k: area_desc(S, k, local, f"Its gates are on Concourse{'s' if len(CONCOURSES[k]) > 1 else ''} {CONCOURSES[k]}.")
             for k in S.keys}
    build({
        "code": "ORD", "city": "Chicago", "page": "chicago-airport-restaurants.html",
        "airport": "Chicago O'Hare International Airport", "place": "Chicago, IL", "area_word": "Terminal",
        "areas": AREAS, "rows": rows, "stats": S, "hours_published": True,
        "logo_cache": os.path.join(HERE, "logos_cache.json"),
        "meta_desc": f"Browse all {S.total} restaurants at Chicago O'Hare Airport (ORD). Find food by terminal, cuisine, and hours, from Tortas Frontera to Billy Goat.",
        "intro": intro, "where": where, "sections": sections, "faq": faq, "area_desc": descs,
        "map": {"lat": 41.9786, "lon": -87.9048, "gmaps": "O'Hare+International+Airport",
                "text": "O&rsquo;Hare&rsquo;s terminals sit in the middle of the airfield, with Terminals 1, 2, and 3 in a row and Terminal 5 to the east. The map below shows the full airport layout."},
    })
    report_guesses(rows, CUISINE_OF)


if __name__ == "__main__":
    main()
