"""Build denver-airport-restaurants.html from den_restaurants.json.

    python den-dining-scraper/den_scraper.py       # refresh den_restaurants.json
    python den-dining-scraper/build_den_page.py    # regenerate the Denver page (--review lists cuisine guesses)

Edit DEN wording here, not in the HTML. Shared layout and helpers: page-builder/airport_page.py.
DEN publishes no logos, so cards show the cuisine icon.
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "page-builder"))
from airport_page import *  # noqa: E402,F403

AREAS = [("A", "Concourse A", "A"), ("B", "Concourse B", "B"), ("C", "Concourse C", "C"),
         ("J", "Jeppesen Terminal", "Jeppesen"), ("H", "Hotel & Transit Center", "Hotel"),
         ("L", "Cell Phone Lot", "Cell Lot")]
AREA_OF = {"A Gates": "A", "B Gates": "B", "C Gates": "C", "Jeppesen Terminal": "J", "Hotel & Transit Center": "H",
           "Cell Phone Lot": "L"}

# DEN appends the location to names of chains with several outlets ("Peet's Coffee – B Gates").
NAME_FIXES = {"Starbucks Coffee": "Starbucks", "Einstein Bros Bagels": "Einstein Bros. Bagels",
              "Fat Sully's Pizza NY Pizza": "Fat Sully's Pizza", "Olive & Finch – Bar Finch": "Olive & Finch",
              "Olive & Finch Grab & Go": "Olive & Finch", "Olive & Finch “On the Fly” Grab & Go": "Olive & Finch"}
EXCLUDE = {"Barista Bot Robotic Vending"}            # vending machine
SUFFIX = re.compile(r"\s+–\s+(?:[ABC] Gates.*|Gate [ABC]\d+|Jeppesen Terminal|Cell Phone Lot|B Mezzanine|"
                    r"REDUCED HOURS|Reduced Hours|Temporarily Closed.*)$")

CUISINE = {
    "Coffee & Bakery": ["Aviano Coffee", "Caribou Coffee", "Dazbog Coffee", "Einstein Bros. Bagels",
                        "Einstein Bros. Bagels / Mile High Spirits", "JAVAI Coffee", "Kabod Coffee", "Lavazza",
                        "Novo Coffee", "Peet's Coffee", "Starbucks", "Teatulia Tea & Coffee Bar",
                        "The Coffee Bean & Tea Leaf", "Woody Creek Bakery & Café", "Dunkin' Donuts", "The Bagel Deli"],
    "Bar & Grill": ["Aletitude", "Blue Sky Bar", "Breckenridge Brewery", "Coors Silver Bullet Bar", "Crú Wine Bar",
                    "Elway's Taproom and Grill", "Great Divide Brewing", "New Belgium Brewing", "Runway & Rye",
                    "Sky Lounge", "Sunset Loop Bar & Grill", "Tapas Sky Bar", "The Cruise Room", "Williams & Graham",
                    "The Bindery"],
    "American": ["Colorado Collective Marketplace", "Denver Central Market", "Elway's", "Grill & Vine", "Ingredients",
                 "Little Finch", "Marczyk Fine Foods", "Mercantile Dining & Provision", "Mile High Deli",
                 "Olive & Finch", "Root Down", "Salt & Grinder", "Snarf's Sandwiches", "Snooze An A.M. Eatery",
                 "Steve's Snappin' Dogs", "Sunset Loop Market", "Denver Street Eats", "The Magic Pan",
                 "Tocabe"],
    "Latin & Caribbean": ["Half Moon Empanadas", "Maria Empanada"],
    "Fast Food": ["Chick-fil-A", "KFC Express/Pizza Hut Express", "McDonald's", "Quiznos", "Schlotzsky's",
                  "Shake Shack", "SMASHBURGER & Bar", "Wendy's"],
    "Mexican": ["E Hijole Tacos", "El Chingon", "La Casita", "Mr. Oso by Senor Bear", "Qdoba Mexican Eats",
                "Que Bueno! Suerte", "Santo", "Taco Bell Cantina", "Tacos Tequila Whiskey",
                "Tia's Authentic New Mexican Eats"],
    "Asian": ["Big Bowl", "ChoLon Modern Asian", "City Pho", "City Wok", "Mizu Sushi Izakaya", "Uncle"],
    "Italian": ["Bar Dough", "Fat Sully's Pizza", "Osteria Marco", "Villa Pizza"],
    "Healthy": ["Freshëns Fresh Food Studio", "Garbanzo Fresh Mediterranean", "Jamba Juice", "Modern Market",
                "Superfruit Republic"],
    "BBQ": ["Aviator's Sports Bar & Bar-B-Que", "Brothers BBQ"],
    "Bakery & Desserts": ["Auntie Anne's Pretzels", "Ben & Jerry's Ice Cream", "D Bar", "Little Man Ice Cream",
                          "Rocky Mountain Chocolate Factory", "Voodoo Doughnut"],
}
CUISINE_OF = {x: c for c, names in CUISINE.items() for x in names}

# Denver and Colorado restaurants called out in the text (only those present are mentioned).
LOCAL = ["Root Down", "Elway's", "Snooze An A.M. Eatery", "Denver Central Market", "Great Divide Brewing",
         "New Belgium Brewing", "Breckenridge Brewery", "Little Man Ice Cream", "Williams & Graham", "Tocabe",
         "Osteria Marco", "Mercantile Dining & Provision", "Marczyk Fine Foods", "Snarf's Sandwiches", "Bar Dough",
         "ChoLon Modern Asian", "Olive & Finch", "The Cruise Room", "Tacos Tequila Whiskey", "Dazbog Coffee",
         "Novo Coffee", "Teatulia Tea & Coffee Bar", "Steve's Snappin' Dogs", "Woody Creek Bakery & Café",
         "Coors Silver Bullet Bar", "Uncle", "Santo", "Rocky Mountain Chocolate Factory"]
FEATURE_LABEL = {"grab-go": "Grab & Go", "full-bar": "Full Bar", "wine-beer": "Wine & Beer", "table-service": "Table Service",
                 "quick-serve": "Quick Serve", "family-friendly": "Family Friendly", "open-24-hours": "Open 24 Hours",
                 "gluten-free": "Gluten-Free Options", "vegetarian": "Vegetarian Options", "breakfast": "Breakfast"}


def clean_name(raw):
    name = raw.replace("’", "'")
    name = NAME_FIXES.get(name, name)
    name = SUFFIX.sub("", name)
    name = SUFFIX.sub("", name)   # "Chick-fil-A – C Gates – C Gates"
    return NAME_FIXES.get(name, name)


def main():
    stdout_utf8()
    data = json.load(open(os.path.join(HERE, "den_restaurants.json"), encoding="utf-8"))
    rows = []
    for r in data:
        if "Temporarily Closed" in r["name"]:
            continue
        name = clean_name(r["name"])
        if name in EXCLUDE:
            continue
        key = AREA_OF[r["concourse"]]
        label = dict((k, lab) for k, lab, _ in AREAS)[key]
        gate = re.sub(r"^" + re.escape(r["concourse"]) + r",\s*", "", r["location"]).strip()
        gate = "" if gate == r["concourse"] or gate == "Cell Phone Lot" else gate
        cuisine = CUISINE_OF.get(name) or guess_cuisine(name, r["type"], r["description"])
        feats = ", ".join(dict.fromkeys(FEATURE_LABEL[f] for f in (r["features"] + " " + r["type"]).split()
                                        if f in FEATURE_LABEL))
        rows.append({"name": name, "concourse": key, "gate": gate or label, "hours": norm_hours(r["hours"]),
                     "cuisine": cuisine, "desc": first_sentence(r["description"], fallback_desc(cuisine, f"DEN {label}")),
                     "features": feats})
    rows.sort(key=lambda r: (r["name"].lower(), r["concourse"], r["gate"]))
    S = Stats(rows, AREAS)
    if "--review" in sys.argv:
        for x in S.names:
            print(f"{x} -> {S.cuisine[x]}{'' if x in CUISINE_OF else '  (GUESS)'}")
        return
    local = S.present(LOCAL)
    t = lambda k: S.label[k]
    brew = S.present(["Great Divide Brewing", "New Belgium Brewing", "Breckenridge Brewery", "Coors Silver Bullet Bar"])

    intro = [
        "Denver International Airport (DEN) is one of the busiest airports in the United States, and its restaurants make a strong "
        f"case for eating at the airport. Denver airport restaurants add up to {S.total} dining locations &mdash; {S.unique} different "
        "restaurants, cafes, and bars &mdash; spread across Concourses A, B, and C (which DEN signs as the A, B, and C Gates), the "
        "Jeppesen Terminal, and the Hotel &amp; Transit Center. Whether you have a few minutes or a long connection, good food is close to your gate.",
        f"Food at DEN Airport is unusually local. You can eat at Denver favorites like {name_list(local[:7])}, and drink Colorado beer from "
        f"{name_list(brew)} &mdash; alongside national names like Starbucks, Chick-fil-A, and Shake Shack. The most common types of food "
        f"at DEN are {plain_list(cuisine_label(c) for c in S.top_cuisines(4))}.",
        f"Finding food in Denver Airport is easiest when you know your concourse. {t(S.biggest)} has the most choice with "
        f"{len(S.per[S.biggest])} restaurants, followed by {t(S.ranked[1])} with {len(S.per[S.ranked[1]])}. Each concourse has a "
        "Center Core with the biggest cluster of restaurants, plus more spread out toward the gates. The sections below list every "
        "restaurant by concourse with its nearest gate and hours, so you can plan your meal before you fly.",
    ]
    where = (f"At DEN, most restaurants are past security on the concourses. Concourses A, B, and C are connected to the Jeppesen "
             "Terminal and to each other by the underground train, so you can only eat at another concourse if you have time to ride "
             f"over. Use the concourse buttons above to jump to your section, or browse all {S.total} Denver airport restaurants with "
             "the search and cuisine filters below. If you are picking someone up, the Cell Phone Lot has fast food too.")
    sections = [
        ("Local Denver &amp; Colorado Restaurants at DEN",
         "DEN is one of the best airports in the country for local food. Colorado favorites here include "
         + "; ".join(f"{n(x)} ({S.where(x)})" for x in local) + "."),
        ("Colorado Breweries at Denver Airport",
         "Colorado is famous for craft beer, and DEN pours it close to the gates: " +
         "; ".join(f"{n(x)} ({S.where(x)})" for x in brew) + ". Many other DEN restaurants also have a full bar."),
        ("DEN Restaurant Hours", hours_paragraph(S, "Denver", "DEN")),
    ]
    faq = [
        ("What restaurants are in Denver Airport?",
         f"Denver International Airport (DEN) has {S.total} restaurant, cafe, and bar locations ({S.unique} different restaurants) "
         f"across Concourses A, B, and C, the Jeppesen Terminal, and the Hotel & Transit Center, including {', '.join(local[:6])}."),
        ("Which Denver Airport concourse has the best food?",
         f"{t(S.biggest)} has the most dining options at DEN, with {len(S.per[S.biggest])} different restaurants. "
         + " ".join(f"{t(k)} has {len(S.per[k])}." for k in S.ranked[1:3])),
        ("Does Denver Airport have local Colorado restaurants?",
         f"Yes. DEN has many Denver and Colorado restaurants, including {', '.join(local[:10])}."),
        ("Can I eat before security at Denver Airport?",
         f"Yes, a few places are before security: in the Jeppesen Terminal ({', '.join(S.per['J'])}) and the "
         f"Hotel & Transit Center ({', '.join(S.per['H'])}). Most DEN restaurants are on the concourses after security."),
    ] + hours_faq(S, "Denver", "DEN")
    descs = {k: area_desc(S, k, local) for k in S.keys}
    descs["J"] += " These are before security in the main terminal."
    descs["H"] += " The Hotel &amp; Transit Center connects the Westin hotel and the A Line train to downtown Denver."
    descs["L"] += " These are at the Cell Phone Waiting Lot on Pe&ntilde;a Boulevard, outside the terminal."
    build({
        "code": "DEN", "city": "Denver", "page": "denver-airport-restaurants.html",
        "airport": "Denver International Airport", "place": "Denver, CO", "area_word": "Concourse",
        "hero_areas": "3 Concourses", "areas": AREAS, "rows": rows, "stats": S, "hours_published": True,
        "meta_desc": f"Browse all {S.total} restaurants at Denver Airport (DEN). Find food by concourse, cuisine, and hours, from Root Down to Snooze and Elway's.",
        "intro": intro, "where": where, "sections": sections, "faq": faq, "area_desc": descs,
        "map": {"lat": 39.8561, "lon": -104.6737, "bbox": "-104.7200%2C39.8300%2C-104.6300%2C39.8850",
                "text": "DEN&rsquo;s Jeppesen Terminal, with its white peaked roof, sits south of the three parallel concourses, which are linked to it by an underground train. The map below shows the full airport layout."},
    })
    report_guesses(rows, CUISINE_OF)


if __name__ == "__main__":
    main()
