"""Build new-york-airport-restaurants.html (JFK) from jfk_restaurants.json.

    python jfk-dining-scraper/jfk_scraper.py       # refresh jfk_restaurants.json
    python jfk-dining-scraper/build_jfk_page.py    # regenerate the New York (JFK) page (--review lists cuisine guesses)

Edit JFK wording here, not in the HTML. Shared layout and helpers: page-builder/airport_page.py.
JFK's API has no logo images, so cards show the cuisine icon.
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "page-builder"))
from airport_page import *  # noqa: E402,F403

AREAS = [("1", "Terminal 1", "T1"), ("4", "Terminal 4", "T4"), ("5", "Terminal 5", "T5"), ("6", "Terminal 6", "T6"),
         ("7", "Terminal 7", "T7"), ("8", "Terminal 8", "T8"), ("TWA", "TWA Hotel", "TWA Hotel"),
         ("JAM", "AirTrain Jamaica Station", "Jamaica Station")]
AREA_OF = {"TWA Hotel": "TWA", "Jamaica Station (AirTrain)": "JAM"}
NAME_FIXES = {"Dunkin' Express": "Dunkin'", "Dos Toros": "Dos Toros Taqueria", "Hunt & Fish club": "Hunt & Fish Club",
              "Five Borough Food hall Dromos Greek": "Five Borough Food Hall Dromos Greek", "Tim Horton's": "Tim Hortons",
              "JFK Life Market T5": "JFK Life Market", "Aunt Butchie's Bakery Café - CEGM": "Aunt Butchie's Bakery Café",
              "Gameway": "GameWay"}
# Not restaurants: food-hall containers (their outlets are listed separately), a pool, gaming lounges.
EXCLUDE = {"Food Hall", "Pool Bar", "GameWay"}

CUISINE = {
    "Coffee & Bakery": ["Aunt Butchie's Bakery Café", "Bagel Boss", "Black Star Bakery & Cafe", "Brooklyn Tea & Market",
                        "Dunkin'", "Euro Cafe", "Five Borough Food Hall For Five Coffee", "Flatiron Coffee",
                        "Fly-By Bagels", "For Five Coffee", "ily", "Joe Coffee", "Leon's Bagels", "Pret A Manger",
                        "Starbucks", "Tim Hortons", "Zaro's Family Bakery", "Eat & Go Istanbul", "NY Deli / Gateway Bake Shop"],
    "Bar & Grill": ["Air Bar", "Beacon Bar & Kitchen", "Blinded Tiger", "Brooklyn Brewery", "Cobblestones Biergarten & Bar",
                    "Connie Cocktail Lounge", "Dos Toros Tequila Bar", "Eataly Wine Bar", "Five Borough Food Hall Apothecary Bar",
                    "Gotham Speakeasy", "Midtown Bistro", "Mister Paradise", "Neir's Tavern", "Nolita Wine Bar", "Nom Wah Bar",
                    "PJ Clarke's", "Pizza Vino Bar", "Re:Vive Bar", "Soho Bites", "Taste of NY", "The Bar by Black Tap",
                    "The Local @ JFK", "The Sunken Lounge", "Uptown Bar", "Van Wyck Bar & Grill"],
    "American": ["Alidoro", "Arrivals Eatery", "Boulton & Watt", "Bowery Meat Company", "Brooklyn Deli", "Downtown Market",
                 "Eastward Long Island Kitchen", "Five Borough Food Hall", "Five Borough Food Hall Deli",
                 "Gotham Burger/Threes Brewing", "Guy Fieri's Flavortown Marketplace", "Jacob's Pickles", "JFK Life Market",
                 "Jimmy John's", "Melt Shop", "NY Fresh Subs", "Park Ave Emporium", "Petit Gourmet", "The Brooklyn Counter",
                 "TWA Corner Store", "Uptown Market", "Wurst Sausages", "Feltman's of Coney Island"],
    "Fast Food": ["McDonald's", "Shake Shack", "Tender Crush", "fuku"],
    "Mexican": ["Dos Toros Taqueria", "Five Borough Food Hall Mango Taco Truck", "Flying Tacos", "Mi Casa Cantina"],
    "Asian": ["Bento Sushi & Fresko Fridge", "Bessou", "Field Trip", "Madhuban Modern Indian", "Mito", "Nom Wah Restaurant",
              "Peach Palace by Momofuku", "Shin Ramyun", "Soy & Sake"],
    "Italian": ["Di Fara Pizza", "Eataly", "Eataly Restaurant", "Five Borough Food Hall Pizza", "MozzLab",
                "Paris Café & Lisbon Lounge by Jean-Georges", "Pizza Pub", "Pizza Vino", "PZA", "Serafina", "Villa Russo",
                "VINNY'S Panini"],
    "Seafood": ["Hunt & Fish Club", "The Palm"],
    "Healthy": ["BKLYN Blend", "CHOPT", "Five Borough Food Hall Dromos Greek", "Jamba Juice", "Jamba Juice/CIBO Express",
                "NAYA", "The Halal Guys"],
    "Latin & Caribbean": ["Golden Krust"],
    "Bakery & Desserts": ["Crêpes Your Way", "Mister Softee"],
}
CUISINE_OF = {x: c for c, names in CUISINE.items() for x in names}

# New York restaurants called out in the text (only those present are mentioned).
LOCAL = ["Di Fara Pizza", "Nom Wah Restaurant", "Bowery Meat Company", "Brooklyn Brewery", "Neir's Tavern",
         "Jacob's Pickles", "Zaro's Family Bakery", "Feltman's of Coney Island", "Mister Softee", "Golden Krust",
         "Joe Coffee", "PJ Clarke's", "The Halal Guys", "Shake Shack", "Melt Shop", "Dos Toros Taqueria", "CHOPT", "fuku",
         "Peach Palace by Momofuku", "The Palm", "Alidoro", "Serafina", "The Bar by Black Tap", "Bagel Boss",
         "Gotham Burger/Threes Brewing", "Five Borough Food Hall"]
SKIP = {"eat", "grab & go", "food", "drinks", "lunch", "dinner", "breakfast", "snacks", "chips", "bottled water", "local",
        "relax", "we value you", "fresh", "sit-down", "restaurant", "cafe", "café", "bar"}


def main():
    stdout_utf8()
    data = json.load(open(os.path.join(HERE, "jfk_restaurants.json"), encoding="utf-8"))
    rows = []
    for r in data:
        name = NAME_FIXES.get(r["name"], r["name"])
        if name in EXCLUDE:
            continue
        key = AREA_OF.get(r["terminal"]) or r["terminal"].replace("Terminal ", "")
        label = dict((k, lab) for k, lab, _ in AREAS)[key]
        gate = r["location"].strip() or label
        cuisine = CUISINE_OF.get(name) or guess_cuisine(name, r["tags"], r["description"])
        where = f"JFK {label}" if key not in ("TWA", "JAM") else f"the {label} at JFK"
        rows.append({"name": name, "concourse": key, "gate": gate, "hours": norm_hours(r["hours"]), "cuisine": cuisine,
                     "desc": first_sentence(r["description"], fallback_desc(cuisine, where)),
                     "features": features_from(r["tags"], SKIP)})
    rows.sort(key=lambda r: (r["name"].lower(), r["concourse"], r["gate"]))
    used = {r["concourse"] for r in rows}
    areas = [a for a in AREAS if a[0] in used]
    S = Stats(rows, areas)
    if "--review" in sys.argv:
        for x in S.names:
            print(f"{x} -> {S.cuisine[x]}{'' if x in CUISINE_OF else '  (GUESS)'}")
        return
    local = S.present(LOCAL)
    t = lambda k: S.label[k]
    terms = [k for k in S.keys if k.isdigit()]
    term_txt = "Terminals " + plain_list(terms)

    intro = [
        "John F. Kennedy International Airport (JFK) is New York City&rsquo;s largest airport and the busiest international gateway in "
        f"North America. New York airport restaurants at JFK add up to {S.total} dining locations &mdash; {S.unique} different restaurants, "
        f"cafes, and bars &mdash; across {term_txt}, plus the TWA Hotel and the AirTrain station at Jamaica. Whether you are grabbing "
        "a bagel before a morning flight or settling in before an overnight to Europe, there is a good place to eat near your gate.",
        f"Food at JFK is a tour of New York City. You can eat at {name_list(local[:8])}, alongside national names like Starbucks and "
        f"Dunkin&rsquo;. The most common types of food at JFK are {plain_list(cuisine_label(c) for c in S.top_cuisines(4))}.",
        f"Finding food in JFK Airport is easiest when you know your terminal, because JFK&rsquo;s terminals are not connected behind "
        f"security. {t(S.biggest)} has the most choice with {len(S.per[S.biggest])} different restaurants, followed by "
        f"{t(S.ranked[1])} with {len(S.per[S.ranked[1]])}. The sections below list every restaurant by terminal with its level, nearest "
        "gate, and hours, so you can plan your meal before you get to the airport.",
    ]
    where = ("Each JFK terminal has its own security checkpoint, and most terminals are not connected airside, so plan to eat in "
             "the terminal you fly from. The AirTrain links all terminals before security, along with the TWA Hotel (at Terminal 5) and "
             f"Jamaica Station. Use the terminal buttons above to jump to your section, or browse all {S.total} JFK airport restaurants "
             "with the search and cuisine filters below.")
    sections = [
        ("Local New York Restaurants at JFK",
         "JFK is full of New York institutions. Look for " + "; ".join(f"{n(x)} ({S.where(x)})" for x in local) + "."),
        ("Eating at the TWA Hotel",
         f"The TWA Hotel, in Eero Saarinen&rsquo;s landmark 1962 terminal next to Terminal 5, is open to everyone before security. "
         f"Its food hall and bars include {name_list(S.per.get('TWA', []))}, making it a good stop on a long layover or "
         "while you wait for arriving passengers."),
        ("JFK Restaurant Hours", hours_paragraph(S, "JFK", "JFK")),
    ]
    faq = [
        ("What restaurants are at JFK Airport?",
         f"John F. Kennedy International Airport (JFK) has {S.total} restaurant, cafe, and bar locations ({S.unique} different "
         f"restaurants) across {term_txt}, the TWA Hotel, and Jamaica Station, including {', '.join(local[:6])}."),
        ("Which JFK terminal has the best food?",
         f"{t(S.biggest)} has the most dining options at JFK, with {len(S.per[S.biggest])} different restaurants. "
         + " ".join(f"{t(k)} has {len(S.per[k])}." for k in S.ranked[1:] if k.isdigit())),
        ("Can I walk between terminals at JFK to eat?",
         "Most JFK terminals are not connected behind security, so you would have to leave and clear security again. Plan to eat "
         "in the terminal you are flying from; the AirTrain connects all terminals before security."),
        ("Does JFK have local New York restaurants?",
         f"Yes. JFK has many New York restaurants, including {', '.join(local[:10])}."),
        ("Can I eat at the TWA Hotel at JFK?",
         f"Yes. The TWA Hotel next to Terminal 5 is open to the public before security, with places like {', '.join(S.per.get('TWA', [])[:5])}."),
    ] + hours_faq(S, "JFK", "JFK")
    descs = {k: area_desc(S, k, local) for k in S.keys}
    if "TWA" in descs:
        descs["TWA"] += " The TWA Hotel is before security, connected to Terminal 5."
    if "JAM" in descs:
        descs["JAM"] += " Jamaica Station is where the AirTrain meets the LIRR and subway, before you reach the airport."
    build({
        "code": "JFK", "city": "New York", "page": "new-york-airport-restaurants.html",
        "airport": "John F. Kennedy International Airport", "place": "Queens, New York, NY", "area_word": "Terminal",
        "hero_areas": f"{len(terms)} Terminals", "areas": areas, "rows": rows, "stats": S, "hours_published": True,
        "meta_desc": f"Browse all {S.total} restaurants at New York JFK Airport. Find food by terminal, cuisine, and hours, from Shake Shack to Di Fara Pizza.",
        "intro": intro, "where": where, "sections": sections, "faq": faq, "area_desc": descs,
        "map": {"lat": 40.6413, "lon": -73.7781, "bbox": "-73.8200%2C40.6200%2C-73.7400%2C40.6650",
                "gmaps": "John+F.+Kennedy+International+Airport",
                "text": "JFK&rsquo;s terminals form a ring around the Central Terminal Area, linked by the AirTrain, which also runs to Jamaica and Howard Beach stations. The map below shows the full airport layout."},
    })
    report_guesses(rows, CUISINE_OF)


if __name__ == "__main__":
    main()
