"""Build seattle-airport-restaurants.html from sea_restaurants.json.

    python sea-dining-scraper/sea_scraper.py       # refresh sea_restaurants.json
    python sea-dining-scraper/build_sea_page.py    # regenerate the Seattle page (--review lists cuisine guesses)

Edit SEA wording here, not in the HTML. Shared layout and helpers: page-builder/airport_page.py.
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "page-builder"))
from airport_page import *  # noqa: E402,F403

AREAS = [("Central", "Central Terminal", "Central"), ("A", "Concourse A", "A"), ("B", "Concourse B", "B"),
         ("C", "Concourse C", "C"), ("D", "Concourse D", "D"), ("N", "North Satellite (N Gates)", "N"),
         ("S", "South Satellite (S Gates)", "S"), ("Ticketing", "Ticketing (before security)", "Ticketing"),
         ("Baggage", "Baggage Claim", "Baggage Claim")]
AREA_OF = {"CENTRAL": "Central", "TICKETING": "Ticketing", "BAGGAGE": "Baggage"}
NAME_FIXES = {"Caffe D'arte": "Caffé D'arte", "Starbucks Evenings (Central Terminal)": "Starbucks Evenings"}
EXCLUDE = {"Sky Gamerz"}   # gaming lounge
SUFFIX = re.compile(r"\s*\((?:[ABCDNS] Gates|Baggage Claim|Central Terminal)\)$")

CUISINE = {
    "Coffee & Bakery": ["Caffé D'arte", "Caffe Vita", "Costa Coffee", "Dilettante Mocha Café", "Neighborhood Bubble Tea & Coffee",
                        "Neighborhood Cafe", "Olympia Coffee", "Peet's Coffee", "Starbucks", "Starbucks Evenings"],
    "Bar & Grill": ["Ballard Brew Hall", "BrewTop Social", "Buffalo Wild Wings", "Chili's", "EMBARQUE Whiskey Grill",
                    "Le Grand Comptoir", "Ninth & Pike", "Open Space Tap Room", "Seattle Beer Union", "Seattle Dawg House",
                    "Smith Cove", "Village Pub", "Vyne Washington Tasting Room", "Wanderlust"],
    "American": ["Bad Egg Breakfast Bar", "Beecher's Handmade Cheese", "Camden Food Co.", "Capitol Hill Food Hall",
                 "Great State Burger", "Greedy Cow Burger", "Lil Woody's", "LouLou Market and Bar", "Port of Subs",
                 "Rel'Lish Burger Lounge", "Skillet", "Sourced Market"],
    "Fast Food": ["McDonald's", "Wendy's"],
    "Healthy": ["Dish D'Lish", "Evergreens", "Floret by Café Flora"],
    "Asian": ["Bambuza Vietnam Kitchen & Bar", "Hachi-ko", "Koi Shi Sushi Bento", "Moe's Indian Kitchen", "P.F. Chang's",
              "Pei Wei Asian Kitchen", "Poke to the Max"],
    "Mexican": ["Mi Casa Cantina", "QDOBA Mexican Eats", "Taco Street"],
    "Italian": ["Pallino"],
    "Seafood": ["Lucky Louie Fish Shack", "Salty's at the SEA"],
    "BBQ": ["Nanny's Northwest BBQ Joint"],
}
CUISINE_OF = {x: c for c, names in CUISINE.items() for x in names}

# Seattle and Pacific Northwest restaurants called out in the text (only those present are mentioned).
LOCAL = ["Beecher's Handmade Cheese", "Salty's at the SEA", "Skillet", "Lil Woody's", "Great State Burger", "Caffé D'arte",
         "Caffe Vita", "Dilettante Mocha Café", "Floret by Café Flora", "Dish D'Lish", "Bambuza Vietnam Kitchen & Bar",
         "Evergreens", "Olympia Coffee", "Pallino", "Capitol Hill Food Hall", "Seattle Beer Union", "Ballard Brew Hall"]
COFFEE = ["Caffé D'arte", "Caffe Vita", "Dilettante Mocha Café", "Olympia Coffee", "Starbucks"]


def main():
    stdout_utf8()
    data = json.load(open(os.path.join(HERE, "sea_restaurants.json"), encoding="utf-8"))
    rows = []
    for r in data:
        name = SUFFIX.sub("", r["name"].replace("’", "'"))
        name = NAME_FIXES.get(r["name"], NAME_FIXES.get(name, name))
        if name in EXCLUDE:
            continue
        area = r["gate_area"].split(",")[0].strip()
        key = AREA_OF.get(area, area)
        label = dict((k, lab) for k, lab, _ in AREAS)[key]
        gate = r["location"].strip()
        gate = label if not gate or gate == label else gate
        cuisine = CUISINE_OF.get(name) or guess_cuisine(name, r["categories"], r["description"])
        feats = ", ".join({"beer-cocktails-wine": "Beer, Wine & Cocktails", "quick-service": "Quick Service",
                           "restaurants-sit-down": "Sit-Down", "coffee-shops": "Coffee"}.get(c.strip(), "")
                          for c in r["categories"].split(",")).strip(", ").replace(", ,", ",")
        rows.append({"name": name, "concourse": key, "gate": gate, "hours": norm_hours(r["hours"]), "cuisine": cuisine,
                     "desc": first_sentence(r["description"], fallback_desc(cuisine, f"SEA {label}")),
                     "features": feats, "logo": r["logo"]})
    rows.sort(key=lambda r: (r["name"].lower(), r["concourse"], r["gate"]))
    used = {r["concourse"] for r in rows}
    areas = [a for a in AREAS if a[0] in used]
    S = Stats(rows, areas)
    if "--review" in sys.argv:
        for x in S.names:
            print(f"{x} -> {S.cuisine[x]}{'' if x in CUISINE_OF else '  (GUESS)'}")
        return
    local = S.present(LOCAL)
    coffee = S.present(COFFEE)
    t = lambda k: S.label[k]
    gates = [k for k in S.keys if k in ("A", "B", "C", "D", "N", "S")]
    big = max(gates, key=lambda k: len(S.per[k]))
    ranked = sorted(gates, key=lambda k: -len(S.per[k]))

    intro = [
        "Seattle-Tacoma International Airport (SEA) is the Pacific Northwest&rsquo;s largest airport, and it is known for putting local "
        f"restaurants ahead of national chains. Seattle airport restaurants add up to {S.total} dining locations &mdash; {S.unique} "
        "different restaurants, cafes, and bars &mdash; across the Central Terminal, Concourses A through D, and the North and South "
        "Satellites. Whether you need a quick coffee or a full meal before a long flight, there is a good choice close to your gate.",
        f"Food at Sea-Tac Airport is a showcase of Seattle. You can eat at {name_list(local[:7])}, and drink coffee from Seattle roasters "
        f"like {name_list([x for x in coffee if x != 'Starbucks'])} &mdash; plus Starbucks, which started in Seattle. The most common types "
        f"of food at SEA are {plain_list(cuisine_label(c) for c in S.top_cuisines(4))}.",
        f"Finding food in Seattle Airport is easiest when you know your concourse. The {t('Central')} food court has {len(S.per['Central'])} "
        f"restaurants, and {t(big)} has the most of any gate area with {len(S.per[big])}, followed by {t(ranked[1])} with "
        f"{len(S.per[ranked[1]])}. The sections below list every restaurant by concourse with its nearest gate and hours, so you can "
        "plan your meal before you get to the airport.",
    ]
    where = ("At SEA, Concourses A, B, C, and D and the Central Terminal are connected behind security, so you can walk between them. "
             "The North Satellite (N gates) and South Satellite (S gates) are reached by the SEA Underground train, so eat "
             f"there only if you fly from those gates or have time to ride over. Use the buttons above to jump to your section, or browse "
             f"all {S.total} Seattle airport restaurants with the search and cuisine filters below.")
    sections = [
        ("Local Seattle Restaurants at Sea-Tac",
         "Sea-Tac gives you a real taste of Seattle without leaving the airport: " + "; ".join(f"{n(x)} ({S.where(x)})" for x in local) + "."),
        ("Seattle Coffee at SEA Airport",
         "Seattle is a coffee city, and Sea-Tac reflects it. Local roasters here include "
         + "; ".join(f"{n(x)} ({S.where(x)})" for x in coffee if x != "Starbucks") + f", and there are {sum(1 for r in rows if r['name'] in ('Starbucks', 'Starbucks Evenings'))} Starbucks locations."),
        ("SEA Restaurant Hours", hours_paragraph(S, "Seattle", "SEA")),
    ]
    faq = [
        ("What restaurants are in Seattle Airport?",
         f"Seattle-Tacoma International Airport (SEA) has {S.total} restaurant, cafe, and bar locations ({S.unique} different restaurants) "
         f"across the Central Terminal, Concourses A-D, and the North and South Satellites, including {', '.join(local[:6])}."),
        ("Which Sea-Tac concourse has the best food?",
         f"The Central Terminal food court has {len(S.per['Central'])} restaurants. {t(big)} has the most of any gate area at SEA, "
         f"with {len(S.per[big])} different restaurants. " + " ".join(f"{t(k)} has {len(S.per[k])}." for k in ranked[1:])),
        ("Does Seattle Airport have local restaurants?",
         f"Yes. Sea-Tac is known for local food, including {', '.join(local[:10])}."),
        ("Where can I get coffee at Seattle Airport?",
         f"Seattle coffee at SEA includes {', '.join(x for x in coffee if x != 'Starbucks')}, plus several Starbucks locations."),
    ] + hours_faq(S, "Seattle", "SEA")
    descs = {k: area_desc(S, k, local) for k in S.keys}
    if "Central" in descs:
        descs["Central"] += " The Central Terminal is behind security, between Concourses A&ndash;B and C&ndash;D."
    build({
        "code": "SEA", "city": "Seattle", "page": "seattle-airport-restaurants.html",
        "airport": "Seattle-Tacoma International Airport", "place": "SeaTac, WA", "area_word": "Concourse",
        "hero_areas": "6 Gate Areas", "areas": areas, "rows": rows, "stats": S, "hours_published": True,
        "logo_cache": os.path.join(HERE, "logos_cache.json"),
        "meta_desc": f"Browse all {S.total} restaurants at Seattle-Tacoma Airport (SEA). Find food by concourse, cuisine, and hours, from Beecher's to Salty's.",
        "intro": intro, "where": where, "sections": sections, "faq": faq, "area_desc": descs,
        "map": {"lat": 47.4502, "lon": -122.3088, "gmaps": "Seattle-Tacoma+International+Airport",
                "text": "Sea-Tac&rsquo;s main terminal sits east of the runways, with Concourses A&ndash;D branching off it and the North and South Satellites reached by underground train. The map below shows the full airport layout."},
    })
    report_guesses(rows, CUISINE_OF)


if __name__ == "__main__":
    main()
