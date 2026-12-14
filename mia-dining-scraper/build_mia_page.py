"""Build miami-airport-restaurants.html from mia_restaurants.json.

    python mia-dining-scraper/mia_scraper.py       # refresh mia_restaurants.json
    python mia-dining-scraper/build_mia_page.py    # regenerate the Miami page (--review lists cuisine guesses)

Edit MIA wording here, not in the HTML. Shared layout and helpers: page-builder/airport_page.py.
MIA's directory gives location only by terminal (North / Central / South) and before/after security,
plus a gate when the description names one.
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "page-builder"))
from airport_page import *  # noqa: E402,F403

AREAS = [("N", "North Terminal (Concourse D)", "North"), ("C", "Central Terminal (Concourses E–G)", "Central"),
         ("S", "South Terminal (Concourses H–J)", "South")]
AREA_OF = {"North Terminal": "N", "Central Terminal": "C", "South Terminal": "S"}
NAME_FIXES = {"FARM2AIR MARKET": "Farm2Air Market", "Misha’s Cupcakes": "Misha's Cupcakes",
              "Dunkin' (Open 24 Hours)": "Dunkin'", "Subway (Open 24 Hours)": "Subway", "Sergio's Cuban": "Sergio's",
              "Sergio’s GO": "Sergio's", "Pizza Hut Express": "Pizza Hut", "Corona Beach House D23": "Corona Beach House",
              "Gilbert's Food Bar (Post-Security)": "Gilbert's Food Bar", "Café La Carreta": "La Carreta",
              "Villa Pizza": "Villa Italian Kitchen", "Chick-Fil-A": "Chick-fil-A"}
# Vending machines, and the smoking patio that belongs to TGI Friday's (listed separately).
EXCLUDE = {"Carlo's Bake Shop Express", "Carlo's Bake Shop Express (Vending Machine)", "TGI Friday's Smoking Lounge"}

CUISINE = {
    "Coffee & Bakery": ["Au Bon Pain", "Dunkin'", "Einstein Bros. Bagels", "Esspresamente Illy", "Farmair's Café",
                        "Guava & Java", "Juan Valdez Café", "La Colombe & The Great Bagel", "La Pausa", "Peet's Coffee",
                        "Starbucks"],
    "Latin & Caribbean": ["Café Versailles", "Chef Creole", "Chefs of the Caribbean", "Estefan Kitchen Express",
                          "Gilbert's Food Bar", "Half Moon Empanadas", "Island Chicken Grill", "Ku-Va Restaurant & Bar",
                          "La Carreta", "Sergio's"],
    "Bar & Grill": ["Air Margaritaville", "Bacardi Mojito Bar", "Bud Light Lounge", "Budweiser Brewhouse", "Clubhouse One",
                    "Corona Beach House", "Heineken Bar", "Islander Bar & Grill", "Samuel Adams", "Shula's Bar & Grill",
                    "Stella Bar", "TGI Friday's", "The Bar", "The Clover Irish Pub", "Wynwood Bar"],
    "American": ["Earl of Sandwich", "Farm2Air Market", "Ice Box Café", "The Counter", "Viena"],
    "Southern": ["Jackson Soul Food", "Spring Chicken"],
    "Fast Food": ["Burger King", "Chick-fil-A", "Nathan's Famous", "Subway"],
    "Italian": ["305 Pizza", "Famous Famiglia", "Maestro Della Pizza", "Pizza Hut", "Villa Italian Kitchen"],
    "Asian": ["Manchu Wok", "Sushi Maki"],
    "Healthy": ["Fig & Fennel"],
    "Bakery & Desserts": ["Misha's Cupcakes"],
}
CUISINE_OF = {x: c for c, names in CUISINE.items() for x in names}

# Miami restaurants called out in the text (only those present are mentioned).
LOCAL = ["Café Versailles", "La Carreta", "Sergio's", "Estefan Kitchen Express", "Jackson Soul Food", "Chef Creole",
         "Shula's Bar & Grill", "Misha's Cupcakes", "Sushi Maki", "Half Moon Empanadas"]
CUBAN = ["Café Versailles", "La Carreta", "Sergio's", "Estefan Kitchen Express", "Ku-Va Restaurant & Bar", "Gilbert's Food Bar"]
SKIP = {"grab snacks", "food court", "appetizers / small plates"}


def main():
    stdout_utf8()
    data = json.load(open(os.path.join(HERE, "mia_restaurants.json"), encoding="utf-8"))
    rows, seen = [], set()
    for r in data:
        name = NAME_FIXES.get(r["name"], r["name"].replace("’", "'"))
        name = NAME_FIXES.get(name, name)
        if name in EXCLUDE:
            continue
        key = AREA_OF[r["terminal"]]
        pre = str(r["pre_security"]) == "True"
        dup = (name, key, pre, r["hours"])
        if dup in seen:            # the directory lists some outlets twice
            continue
        seen.add(dup)
        m = re.search(r"(?i)\bgate\s*([D-J])-?\s?(\d+)", r["description"]) or re.search(r"\b([D-J])(\d{1,2})$", r["name"])
        gate = f"Gate {m.group(1).upper()}{m.group(2)}, " if m else ""
        gate += "before security" if pre else "after security"
        gate = gate[0].upper() + gate[1:]
        cuisine = CUISINE_OF.get(name) or guess_cuisine(name, r["categories"], r["description"])
        label = dict((k, lab) for k, lab, _ in AREAS)[key].split(" (")[0]
        rows.append({"name": name, "concourse": key, "gate": gate, "hours": norm_hours(r["hours"]), "cuisine": cuisine,
                     "desc": first_sentence(r["description"], fallback_desc(cuisine, f"the MIA {label}")),
                     "features": features_from(r["categories"], SKIP), "logo": r["logo"]})
    rows.sort(key=lambda r: (r["name"].lower(), r["concourse"], r["gate"]))
    S = Stats(rows, AREAS)
    if "--review" in sys.argv:
        for x in S.names:
            print(f"{x} -> {S.cuisine[x]}{'' if x in CUISINE_OF else '  (GUESS)'}")
        return
    local = S.present(LOCAL)
    cuban = S.present(CUBAN)
    t = lambda k: S.label[k].split(" (")[0]
    pre = sorted({r["name"] for r in rows if r["gate"].endswith("before security")}, key=str.lower)

    intro = [
        "Miami International Airport (MIA) is the main gateway between the United States and Latin America, and its restaurants taste "
        f"like Miami. Miami airport restaurants add up to {S.total} dining locations &mdash; {S.unique} different restaurants, cafes, and "
        "bars &mdash; across the North Terminal (Concourse D), the Central Terminal (Concourses E, F, and G), and the South Terminal "
        "(Concourses H and J). Whether you want a Cuban coffee before an early flight or a full meal on a long connection, there is a "
        "good choice close to your gate.",
        f"Food at MIA Airport is famously Cuban. You can get a cafecito, a Cuban sandwich, or croquetas at {name_list(cuban[:5])}, and "
        f"try other Miami favorites like {name_list([x for x in local if x not in cuban][:4])}. The most common types of food at MIA are "
        f"{plain_list(cuisine_label(c) for c in S.top_cuisines(4))}.",
        f"Finding food in Miami Airport is easiest when you know your terminal. The {t(S.biggest)} has the most choice with "
        f"{len(S.per[S.biggest])} different restaurants, followed by the {t(S.ranked[1])} with {len(S.per[S.ranked[1]])}. The sections "
        "below list every restaurant by terminal, whether it is before or after security, and its hours, so you can plan your meal "
        "before you get to the airport.",
    ]
    where = ("MIA is one long, horseshoe-shaped building with three terminals. Concourse D in the North Terminal is long and served "
             "by the Skytrain; the Central Terminal holds Concourses E, F, and G; and the South Terminal holds Concourses H and J. Use the "
             f"terminal buttons above to jump to your section, or browse all {S.total} Miami airport restaurants with the search and "
             "cuisine filters below.")
    sections = [
        ("Local Miami Restaurants at MIA",
         "MIA gives you a real taste of Miami before you fly: "
         + "; ".join(f"{n(x)} ({plain_list(t(k) for k in S.keys if x in S.per[k])})" for x in local) + "."),
        ("Cuban Food at Miami Airport",
         "Cuban coffee and food are easy to find at MIA. " + "; ".join(f"{n(x)} is in the {plain_list(t(k) for k in S.keys if x in S.per[k])}"
                                                                       for x in cuban) + ". Order a cortadito or a colada for the classic Miami coffee break."),
        ("MIA Restaurant Hours", hours_paragraph(S, "Miami", "MIA")),
    ]
    faq = [
        ("What restaurants are in Miami Airport?",
         f"Miami International Airport (MIA) has {S.total} restaurant, cafe, and bar locations ({S.unique} different restaurants) "
         f"across the North, Central, and South Terminals, including {', '.join(local[:6])}."),
        ("Where can I get Cuban food at Miami Airport?",
         "Cuban food and coffee at MIA are served at " + ", ".join(cuban) + ". Café Versailles and La Carreta have locations in more than one terminal."),
        ("Which Miami Airport terminal has the most restaurants?",
         f"The {t(S.biggest)} has the most dining options at MIA, with {len(S.per[S.biggest])} different restaurants. "
         + " ".join(f"The {t(k)} has {len(S.per[k])}." for k in S.ranked[1:])),
        ("Can I eat before security at Miami Airport?",
         f"Yes. Restaurants before security at MIA include {', '.join(pre[:8])}. Most others are after security near the gates."),
    ] + hours_faq(S, "Miami", "MIA")
    descs = {k: area_desc(S, k, local) for k in S.keys}
    build({
        "code": "MIA", "city": "Miami", "page": "miami-airport-restaurants.html",
        "airport": "Miami International Airport", "place": "Miami, FL", "area_word": "Terminal",
        "areas": AREAS, "rows": rows, "stats": S, "hours_published": True,
        "logo_cache": os.path.join(HERE, "logos_cache.json"),
        "meta_desc": f"Browse all {S.total} restaurants at Miami Airport (MIA). Find food by terminal, cuisine, and hours, from Café Versailles to La Carreta.",
        "intro": intro, "where": where, "sections": sections, "faq": faq, "area_desc": descs,
        "map": {"lat": 25.7959, "lon": -80.2870, "bbox": "-80.3200%2C25.7800%2C-80.2600%2C25.8150",
                "text": "MIA&rsquo;s terminal is a single horseshoe-shaped building with the concourses reaching out from it, and the MIA Mover train linking it to the Miami Intermodal Center. The map below shows the full airport layout."},
    })
    report_guesses(rows, CUISINE_OF)


if __name__ == "__main__":
    main()
