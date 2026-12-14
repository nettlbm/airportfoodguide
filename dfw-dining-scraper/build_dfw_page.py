"""Build dallas-airport-restaurants.html from dfw_restaurants.json.

    python dfw-dining-scraper/dfw_scraper.py       # refresh dfw_restaurants.json
    python dfw-dining-scraper/build_dfw_page.py    # regenerate the Dallas page

Re-running regenerates the whole page, so edit DFW wording here, not in the HTML.
- Cuisine comes from CUISINE (hand-assigned per restaurant); unknown new restaurants fall back
  to a keyword guess and are printed so you can add them to CUISINE.
- DFW publishes no opening hours, so cards show the location instead of hours.
- Logos are downloaded once and cached in logos_cache.json (white background, 80x80 PNG).
Shared layout and helpers: page-builder/airport_page.py.
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "page-builder"))
from airport_page import *  # noqa: E402,F403

DATA = os.path.join(HERE, "dfw_restaurants.json")
LOGO_CACHE = os.path.join(HERE, "logos_cache.json")
TERMINALS = ["A", "B", "C", "D", "E"]

NAME_FIXES = {"Hickory": "Hickory by Kent Rathbun"}
EXCLUDE = {"Ciao & Go"}  # convenience store; not on DFW's dining list

CUISINE = {
    "Mexican": ["2.0 Taco & Tequila Bar", "Cantina Laredo", "Mesero", "Pappasito's Cantina", "TX/MX",
                "Lorena Garcia Tapas y Cocina"],
    "Coffee & Bakery": ["Ampersand Coffee House", "Brewed", "Caribou Coffee", "Coffee Bean & Tea Leaf + Bakery",
                        "Dunkin'", "Einstein Bros. Bagels", "La Crème Coffee & Tea", "La La Land", "La Madeleine",
                        "Lavazza Coffee", "Starbucks", "Whisk & Bowl"],
    "Bar & Grill": ["AV8 Bar & Cafe", "Applebee's", "Bar Louie", "Buffalo Wild Wings", "CRÚ Food & Wine Bar",
                    "Chili's", "Dallas Cowboys Club", "Decanted", "Deep Ellum Bar + Kitchen", "Drew Pearson's Sports 88",
                    "Flying Saucer Draught Emporium", "Nowitzki", "Plum Market Bar", "TGI Fridays", "Texas Life Bar",
                    "The Rodeo Bar", "Trinity Groves Kitchen & Bar"],
    "Asian": ["Banh Shop", "Panda Express and Bar"],
    "Bakery & Desserts": ["Auntie Anne's", "Baskin-Robbins", "Cake Bar", "Peach Cobbler Factory", "Pinkberry"],
    "American": ["Artisan Market", "Boar's Head Deli", "IHOP", "Jimmy John's", "Love Shack", "McAlister's Deli",
                 "Panera Bread", "Plum Market", "Portillo's", "Subway", "Subway Marketplace", "TGI Fridays On the Fly",
                 "Trinity Groves Food Lockers", "Twisted Root"],
    "Fast Food": ["Chick-fil-A", "McDonald's", "Raising Cane's Chicken Fingers", "Smashburger", "Wendy's",
                  "Whataburger", "Wingstop"],
    "Italian": ["Bugatti Bar & Taverna", "California Pizza Kitchen", "Maggiano's", "Piada", "Pizza Hut",
                "The Italian Kitchen by Wolfgang Puck", "Uno Due Go"],
    "Seafood": ["Pappadeaux Seafood Kitchen"],
    "Southern": ["Cousin's Back Porch"],
    "BBQ": ["Cousin's Bar-B-Q", "Dickey's Barbecue Pit", "Hickory by Kent Rathbun", "Sonny Bryan's Smokehouse"],
    "Healthy": ["Freshëns Yogurt & Smoothies", "Jamba", "Mad Greens", "Néktər Juice Bar", "Smoothie King"],
}
CUISINE_OF = {n: c for c, names in CUISINE.items() for n in names}

# Features override where the feed's keywords are wrong (Maggiano's carries Chick-fil-A's keywords).
FEATURES = {"Maggiano's": "Italian, Pasta, Grab & Go"}

# Texas / Dallas-Fort Worth concepts called out in the page text (only those present are mentioned).
LOCAL = ["Whataburger", "Pappasito's Cantina", "Pappadeaux Seafood Kitchen", "Cousin's Bar-B-Q", "Sonny Bryan's Smokehouse",
         "Hickory by Kent Rathbun", "Twisted Root", "Deep Ellum Bar + Kitchen", "Trinity Groves Kitchen & Bar",
         "Dallas Cowboys Club", "Nowitzki", "Drew Pearson's Sports 88", "Ampersand Coffee House", "Love Shack",
         "Cantina Laredo", "Dickey's Barbecue Pit"]
SKIP_TAGS = {"grab & go", "lunch", "dinner", "eat", "tv", "tvs", "beverages", "snacks", "fresh", "kids meal", "local",
             "fwieat", "made to order", "full service", "soft drinks", "bottled water", "drinks"}


def guess_dfw(tags):
    t = tags.lower()
    for words, c in [(("tex mex", "mexican", "tacos"), "Mexican"), (("bbq",), "BBQ"), (("coffee", "espresso"), "Coffee & Bakery"),
                     (("bar",), "Bar & Grill"), (("pizza", "italian", "pasta"), "Italian"), (("seafood",), "Seafood"),
                     (("asian", "chinese", "sushi"), "Asian"), (("smoothies", "healthy"), "Healthy"),
                     (("desserts", "ice cream"), "Bakery & Desserts")]:
        if any(w in t for w in words):
            return c
    return "American"


def features_of(name, tags):
    if name in FEATURES:
        return FEATURES[name]
    out = []
    for t in tags.split(","):
        t = t.strip()
        if not t or t.startswith("#") or t.lower() in SKIP_TAGS or len(t) > 22:
            continue
        t = t[0].upper() + t[1:]
        if t.lower() not in (o.lower() for o in out):
            out.append(t)
    return ", ".join(out[:3])


def gate_of(loc, term):
    loc = (loc or "").strip()
    if re.fullmatch(r"[A-E]\d+", loc):
        loc = "Gate " + loc
    return loc or f"Terminal {term}"


AREAS = [(t, f"Terminal {t}", t) for t in TERMINALS]


def main():
    stdout_utf8()
    data = json.load(open(DATA, encoding="utf-8"))
    rows = []
    for r in data:
        name = NAME_FIXES.get(r["name"], r["name"])
        if name in EXCLUDE or r["terminal"] not in TERMINALS:
            continue
        cuisine = CUISINE_OF.get(name) or guess_dfw(r.get("tags", ""))
        rows.append({"name": name, "concourse": r["terminal"], "gate": gate_of(r["location"], r["terminal"]), "hours": "",
                     "cuisine": cuisine, "desc": first_sentence(r["description"], f"{name} at DFW Airport."),
                     "features": features_of(name, r.get("tags", "")), "logo": r.get("logo", "")})
    rows.sort(key=lambda r: (r["name"].lower(), r["concourse"], r["gate"]))
    S = Stats(rows, AREAS)
    names, per, biggest = S.names, S.per, S.biggest
    total, n_unique = S.total, S.unique
    local_here = S.present(LOCAL)
    where = lambda x: "Terminal" + ("s " if len([t for t in TERMINALS if x in per[t]]) > 1 else " ") + plain_list(t for t in TERMINALS if x in per[t])

    faq = [
        ("What restaurants are in Dallas Fort Worth Airport?",
         f"Dallas/Fort Worth International Airport (DFW) has {total} restaurant, cafe, and bar locations ({n_unique} different restaurants) across Terminals A, B, C, D, and E, including {', '.join(local_here[:5])}, and national chains like Starbucks and Chick-fil-A."),
        ("How many terminals does DFW Airport have?",
         "Dallas/Fort Worth International Airport has five terminals: A, B, C, D, and E. All terminals are connected airside by the Skylink train."),
        ("Which DFW terminal has the most restaurants?",
         f"Terminal {biggest} has the most dining options at DFW, with {len(per[biggest])} different restaurants. " +
         " ".join(f"Terminal {t} has {len(per[t])}." for t in TERMINALS if t != biggest)),
        ("Does DFW Airport have local Texas restaurants?",
         f"Yes. DFW has Texas and Dallas-Fort Worth concepts including {', '.join(local_here[:8])}."),
        ("Where can I find BBQ at DFW Airport?",
         "Texas barbecue at DFW includes " + ", ".join(f"{x} ({where(x)})" for x in CUISINE["BBQ"] if x in names) + "."),
        ("What are DFW Airport restaurant hours?",
         "DFW Airport does not publish opening hours for its restaurants. Hours vary by location, so check with the restaurant or the DFW Airport app before you go."),
    ]
    texmex = S.present(["Pappasito's Cantina", "Cantina Laredo", "TX/MX", "Mesero"])
    local_txt = "; ".join(f"{n(x)} ({where(x)})" for x in local_here)
    intro = [
        f"Dallas/Fort Worth International Airport (DFW) is one of the largest and busiest airports in the world, and its dining scene is built to match. Dallas airport restaurants span {total} locations &mdash; {n_unique} different restaurants, cafes, and bars &mdash; across five terminals, A through E, all connected airside by the Skylink train. Whether you have twenty minutes before boarding or a long layover, there is a place to eat within a short walk of your gate.",
        f"Food at DFW Airport leans proudly Texan. You will find Texas barbecue from {name_list([x for x in CUISINE['BBQ'] if x in names])}, Tex-Mex from {name_list(texmex)}, and Whataburger, the Texas burger chain, alongside national favorites like Starbucks, Chick-fil-A, and McDonald&rsquo;s. The most common types of food at DFW are {plain_list(cuisine_label(c) for c in S.top_cuisines(4))}.",
        f"Navigating food in Dallas Airport is easiest when you know your terminal. Terminal {biggest} has the most choice with {len(per[biggest])} different restaurants, and every terminal has coffee, quick-service counters, and at least one full-service bar. The sections below list every restaurant by terminal with its nearest gate, so you can plan your meal before you get to the airport.",
    ]
    where_txt = f"Dining at DFW is spread across Terminals A, B, C, D, and E. Use the terminal navigation above to jump to the section for your departure gate, or browse all {total} Dallas airport restaurants with the search and cuisine filters below. Because Skylink connects every terminal behind security, you can also ride to another terminal for a specific restaurant if you have time."
    sections = [
        ("Local Dallas &amp; Texas Restaurants at DFW",
         f"DFW gives travelers a real taste of Dallas-Fort Worth and Texas without leaving the terminal: {local_txt}. These spots are worth seeking out over the familiar national chains."),
        ("DFW Airport Restaurant Hours",
         "DFW Airport does not publish opening hours for its restaurants, so this guide lists each restaurant&rsquo;s terminal and nearest gate instead. Hours vary by location and flight schedule; check with the restaurant or the DFW Airport app before you go."),
    ]
    descs = {}
    for t in TERMINALS:
        loc = [x for x in local_here if x in per[t]]
        extra = f" Local picks here include {name_list(loc[:4])}." if loc else ""
        descs[t] = (f"Terminal {t} at DFW has {len(per[t])} different places to eat and drink, with the most choice in "
                    f"{plain_list(cuisine_label(c) for c in S.top_cuisines(3, t))}.{extra}")
    build({
        "code": "DFW", "city": "Dallas", "page": "dallas-airport-restaurants.html",
        "airport": "Dallas/Fort Worth International Airport", "place": "Dallas/Fort Worth, TX", "area_word": "Terminal",
        "areas": AREAS, "rows": rows, "stats": S, "hours_published": False, "logo_cache": LOGO_CACHE,
        "meta_desc": f"Browse all {total} restaurants at Dallas/Fort Worth Airport (DFW). Find food by terminal, gate, and cuisine across Terminals A\u2013E.",
        "intro": intro, "where": where_txt, "sections": sections, "faq": faq, "area_desc": descs,
        "map": {"lat": 32.8998, "lon": -97.0403, "bbox": "-97.0700%2C32.8700%2C-97.0100%2C32.9300",
                "gmaps": "Dallas%2FFort+Worth+International+Airport",
                "text": "DFW&rsquo;s five semicircular terminals line International Parkway, the road through the middle of the airport, with Skylink running behind security between them. The map below shows the full airport layout."},
    })
    report_guesses(rows, CUISINE_OF)


if __name__ == "__main__":
    main()
