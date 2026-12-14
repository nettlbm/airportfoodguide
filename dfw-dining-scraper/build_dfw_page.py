"""Build dallas-airport-restaurants.html from dfw_restaurants.json, using the Atlanta page as the
design/code template (header, CSS, footer, filter + card JS).

    python dfw-dining-scraper/dfw_scraper.py       # refresh dfw_restaurants.json
    python dfw-dining-scraper/build_dfw_page.py    # regenerate the Dallas page

Re-running regenerates the whole page, so edit DFW wording here, not in the HTML.
- Cuisine comes from CUISINE (hand-assigned per restaurant); unknown new restaurants fall back
  to a keyword guess and are printed so you can add them to CUISINE.
- DFW publishes no opening hours, so cards show the location instead of hours.
- Logos are downloaded once and cached in logos_cache.json (white background, 80x80 PNG).
"""
import base64, collections, html, io, json, os, re, sys

import requests
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
TEMPLATE = os.path.join(ROOT, "atlanta-airport-restaurants.html")
OUT = os.path.join(ROOT, "dallas-airport-restaurants.html")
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


def guess_cuisine(tags):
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


def first_sentence(text, name):
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text or "")).strip()
    if not t:
        return f"{name} at DFW Airport."
    m = re.match(r"(.{25,230}?[.!?])(\s|$)", t)
    return (m.group(1) if m else t[:200].rsplit(" ", 1)[0] + "…").strip()


def gate_of(loc, term):
    loc = (loc or "").strip()
    if re.fullmatch(r"[A-E]\d+", loc):
        loc = "Gate " + loc
    return loc or f"Terminal {term}"


SESSION = requests.Session()
SESSION.headers["User-Agent"] = "Mozilla/5.0"


def fetch(url, tries=3):
    for n in range(tries):
        try:
            r = SESSION.get(url, timeout=(10, 20))
            r.raise_for_status()
            return r.content
        except requests.RequestException:
            if n == tries - 1:
                raise


def logo_uri(url, cache):
    if url in cache:
        return cache[url]
    raw = fetch(url)
    img = Image.open(io.BytesIO(raw)).convert("RGBA")
    bg = Image.new("RGBA", img.size, (255, 255, 255, 255))
    bg.paste(img, mask=img.split()[3])
    bg = bg.convert("RGB")
    bg.thumbnail((80, 80), Image.LANCZOS)
    buf = io.BytesIO()
    bg.save(buf, format="PNG", optimize=True)
    cache[url] = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    return cache[url]


def js(v):
    return json.dumps(v, ensure_ascii=False)


def e(s):
    """HTML-escape text and encode non-ASCII as entities (pages use entities, see CLAUDE.md)."""
    return html.escape(s, quote=False).encode("ascii", "xmlcharrefreplace").decode()


def plain_list(items):
    items = list(items)
    if len(items) <= 2:
        return " and ".join(items)
    return ", ".join(items[:-1]) + ", and " + items[-1]


def cuisine_label(c):
    return {"American": "American food", "Fast Food": "fast food", "Coffee & Bakery": "coffee and bakeries",
            "Bar & Grill": "bars and grills", "Bakery & Desserts": "desserts and snacks", "Healthy": "healthy options",
            "Italian": "Italian food", "Mexican": "Mexican and Tex-Mex", "Asian": "Asian food", "BBQ": "barbecue",
            "Seafood": "seafood", "Southern": "Southern food"}[c]


def name_list(names):
    names = [e(n).replace("'", "&rsquo;") for n in names]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + ", and " + names[-1]


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    data = json.load(open(DATA, encoding="utf-8"))
    cache = json.load(open(LOGO_CACHE, encoding="utf-8")) if os.path.exists(LOGO_CACHE) else {}
    rows, logos, guessed = [], {}, []
    for r in data:
        name = NAME_FIXES.get(r["name"], r["name"])
        if name in EXCLUDE or r["terminal"] not in TERMINALS:
            continue
        cuisine = CUISINE_OF.get(name)
        if not cuisine:
            cuisine = guess_cuisine(r.get("tags", ""))
            guessed.append(f"{name} -> {cuisine}")
        rows.append({"name": name, "concourse": r["terminal"], "gate": gate_of(r["location"], r["terminal"]),
                     "cuisine": cuisine, "desc": first_sentence(r["description"], name),
                     "features": features_of(name, r.get("tags", ""))})
        if r.get("logo") and name not in logos:
            try:
                fresh = r["logo"] not in cache
                logos[name] = logo_uri(r["logo"], cache)
                if fresh:
                    json.dump(cache, open(LOGO_CACHE, "w", encoding="utf-8"))
                    print(f"  logo: {name}", flush=True)
            except Exception as ex:
                print(f"  logo failed for {name}: {ex}", flush=True)
    json.dump(cache, open(LOGO_CACHE, "w", encoding="utf-8"))
    rows.sort(key=lambda r: (r["name"].lower(), r["concourse"], r["gate"]))
    names = sorted({r["name"] for r in rows}, key=str.lower)
    total, n_unique = len(rows), len(names)
    per = {t: sorted({r["name"] for r in rows if r["concourse"] == t}, key=str.lower) for t in TERMINALS}
    local_here = [n for n in LOCAL if n in names]
    local_in = {n: sorted({r["concourse"] for r in rows if r["name"] == n}) for n in local_here}
    where = lambda n: "Terminal" + ("s " if len(local_in[n]) > 1 else " ") + plain_list(local_in[n])
    biggest = max(TERMINALS, key=lambda t: len(per[t]))
    by_cuisine = collections.Counter(r["cuisine"] for r in rows if r["name"] in names)

    tpl = open(TEMPLATE, encoding="utf-8").read()
    head, rest = tpl.split("</head>", 1)
    header = rest[rest.index("<header>"): rest.index("</header>") + len("</header>")]
    footer = rest[rest.index("<footer>"): rest.index("</footer>") + len("</footer>")]
    script = rest[rest.index("<script>\nconst RESTAURANTS"): rest.index("</script>", rest.index("<script>\nconst RESTAURANTS")) + 9]

    # ---- head
    head = re.sub(r"<title>.*?</title>", "<title>Dallas Airport Restaurants – Complete Guide to Dining at DFW | Airport Food Guide</title>", head)
    head = re.sub(r'<meta name="description" content="[^"]*">',
                  f'<meta name="description" content="Browse all {total} restaurants at Dallas/Fort Worth Airport (DFW). Find food by terminal, gate, and cuisine across Terminals A&ndash;E.">', head)
    head = re.sub(r'<link rel="canonical" href="[^"]*">', '<link rel="canonical" href="https://airportfoodguide.com/dallas-airport-restaurants.html">', head)

    # ---- structured data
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
         "Texas barbecue at DFW includes " + ", ".join(f"{n} ({where(n)})" for n in CUISINE["BBQ"] if n in names) + "."),
        ("What are DFW Airport restaurant hours?",
         "DFW Airport does not publish opening hours for its restaurants. Hours vary by location, so check with the restaurant or the DFW Airport app before you go."),
    ]
    ld = ('<script type="application/ld+json">{\n  "@context": "https://schema.org",\n  "@type": "BreadcrumbList",\n  "itemListElement": [\n'
          '    {"@type":"ListItem","position":1,"name":"Home","item":"https://airportfoodguide.com/"},\n'
          '    {"@type":"ListItem","position":2,"name":"Dallas Airport Restaurants","item":"https://airportfoodguide.com/dallas-airport-restaurants.html"}\n  ]\n}</script>\n'
          '<script type="application/ld+json">' + json.dumps({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
              {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}, indent=2, ensure_ascii=False) + "</script>\n")

    badge = 'style="background:rgba(255,255,255,0.1);color:white;font-size:13px"'
    hero = f'''
<div class="detail-hero">
  <div class="detail-hero-inner">
    <nav class="breadcrumb" aria-label="Breadcrumb">
      <a href="index.html">Home</a>
      <span class="breadcrumb-sep">&#x203a;</span>
      <span>Dallas Airport Restaurants</span>
    </nav>
    <h1 class="detail-name">Dallas Airport Restaurants</h1>
    <div class="detail-badges">
      <span class="badge" style="background:rgba(232,160,48,0.2);color:var(--accent-light);font-size:13px">&#9992; DFW</span>
      <span class="badge" {badge}>&#x1F4CD; Dallas/Fort Worth, TX</span>
      <span class="badge" {badge}>&#x1F37D; {total} Restaurants</span>
      <span class="badge" {badge}>&#x1F3D9; 5 Terminals</span>
    </div>
  </div>
</div>
'''
    nav = "\n".join(f'    <a class="concourse-btn" href="#concourse-{t.lower()}">Terminal {t}</a>' for t in TERMINALS)
    sec = 'class="seo-section" style="max-width:860px;margin:24px auto 0;padding:0 24px;"'
    local_txt = "; ".join(f"{e(n).replace(chr(39), '&rsquo;')} ({where(n)})" for n in local_here)
    top_cuisines = plain_list(cuisine_label(c) for c, _ in by_cuisine.most_common(4))
    main = f'''
<main>
  <!-- TERMINAL NAV -->
  <nav class="concourse-nav" aria-label="Jump to terminal" style="max-width:1280px;margin:0 auto;padding:20px 24px 0;">
{nav}
    <a class="concourse-btn" href="#all-restaurants" style="background:var(--sky);color:white;border-color:var(--sky)">&#x1F37D; All Restaurants</a>
  </nav>

  <!-- SEO INTRO -->
  <div class="seo-intro" style="max-width:860px;margin:28px auto 0;padding:0 24px;">
    <p>Dallas/Fort Worth International Airport (DFW) is one of the largest and busiest airports in the world, and its dining scene is built to match. Dallas airport restaurants span {total} locations &mdash; {n_unique} different restaurants, cafes, and bars &mdash; across five terminals, A through E, all connected airside by the Skylink train. Whether you have twenty minutes before boarding or a long layover, there is a place to eat within a short walk of your gate.</p>
    <p>Food at DFW Airport leans proudly Texan. You will find Texas barbecue from {name_list([n for n in CUISINE["BBQ"] if n in names])}, Tex-Mex from {name_list([n for n in ["Pappasito's Cantina", "Cantina Laredo", "TX/MX", "Mesero"] if n in names])}, and Whataburger, the Texas burger chain, alongside national favorites like Starbucks, Chick-fil-A, and McDonald&rsquo;s. The most common types of food at DFW are {top_cuisines}.</p>
    <p>Navigating food in Dallas Airport is easiest when you know your terminal. Terminal {biggest} has the most choice with {len(per[biggest])} different restaurants, and every terminal has coffee, quick-service counters, and at least one full-service bar. The sections below list every restaurant by terminal with its nearest gate, so you can plan your meal before you get to the airport.</p>
  </div>

  <div {sec.replace("24px auto 0", "32px auto 0")}>
    <h2 class="seo-section-title">Where to Eat in Dallas Airport</h2>
    <p>Dining at DFW is spread across Terminals A, B, C, D, and E. Use the terminal navigation above to jump to the section for your departure gate, or browse all {total} Dallas airport restaurants with the search and cuisine filters below. Because Skylink connects every terminal behind security, you can also ride to another terminal for a specific restaurant if you have time.</p>
  </div>

  <div {sec}>
    <h2 class="seo-section-title">Local Dallas &amp; Texas Restaurants at DFW</h2>
    <p>DFW gives travelers a real taste of Dallas-Fort Worth and Texas without leaving the terminal: {local_txt}. These spots are worth seeking out over the familiar national chains.</p>
  </div>

  <div {sec}>
    <h2 class="seo-section-title">DFW Airport Restaurant Hours</h2>
    <p>DFW Airport does not publish opening hours for its restaurants, so this guide lists each restaurant&rsquo;s terminal and nearest gate instead. Hours vary by location and flight schedule; check with the restaurant or the DFW Airport app before you go.</p>
  </div>

  <!-- DFW MAP -->
  <div class="seo-section" style="max-width:860px;margin:24px auto 32px;padding:0 24px;">
    <h2 class="seo-section-title">&#x1F5FA;&#xFE0F; Dallas/Fort Worth Airport Map</h2>
    <p style="margin-bottom:16px">DFW&rsquo;s five semicircular terminals line International Parkway, the road through the middle of the airport, with Skylink running behind security between them. The map below shows the full airport layout.</p>
    <div style="border-radius:8px;overflow:hidden;border:1px solid var(--runway);">
      <iframe title="Dallas/Fort Worth International Airport Map"
        src="https://www.openstreetmap.org/export/embed.html?bbox=-97.0700%2C32.8700%2C-97.0100%2C32.9300&layer=mapnik&marker=32.8998%2C-97.0403"
        width="100%" height="380" style="border:0;display:block;" allowfullscreen loading="lazy"
        aria-label="Map of Dallas/Fort Worth International Airport"></iframe>
    </div>
    <p style="margin-top:10px;font-size:13px;color:var(--text-soft)">
      &#8599; <a href="https://www.google.com/maps/place/Dallas%2FFort+Worth+International+Airport/@32.8998,-97.0403,14z" target="_blank" rel="noopener noreferrer" style="color:var(--accent)">Open in Google Maps</a>
      &nbsp;&middot;&nbsp; Also see our guide to <a href="atlanta-airport-restaurants.html" style="color:var(--accent)">Atlanta Airport restaurants</a>.
    </p>
  </div>

  <!-- FILTER BAR -->
  <div id="all-restaurants" style="max-width:1280px;margin:0 auto;padding:0 24px;">
    <div class="section-header" style="padding-top:16px">
      <div>
        <h2 class="section-title">All Dallas Airport Restaurants</h2>
        <p class="section-sub">{total} dining options &mdash; filter or browse by terminal below</p>
      </div>
    </div>
    <div class="filters-bar" role="search" aria-label="Filter restaurants">
      <div class="filter-group">
        <label class="filter-label" for="search-input">Search</label>
        <input class="filter-input" id="search-input" type="search" placeholder="Restaurant name..." oninput="filterAndRender()" aria-label="Search restaurants">
      </div>
      <div class="filter-group">
        <label class="filter-label" for="cuisine-filter">Cuisine</label>
        <select class="filter-select" id="cuisine-filter" onchange="filterAndRender()" aria-label="Filter by cuisine">
          <option value="">All Cuisines</option>
        </select>
      </div>
      <div class="filter-group">
        <label class="filter-label" for="concourse-filter">Terminal</label>
        <select class="filter-select" id="concourse-filter" onchange="filterAndRender()" aria-label="Filter by terminal">
          <option value="">All Terminals</option>
        </select>
      </div>
      <div class="filter-count" id="result-count" aria-live="polite"></div>
    </div>
    <section class="restaurant-grid" id="main-restaurant-grid" aria-label="All DFW restaurant listings"></section>
  </div>

  <!-- PER-TERMINAL SECTIONS -->
  <div style="max-width:1280px;margin:0 auto;padding:0 24px 48px;">
'''
    for t in TERMINALS:
        loc = [n for n in local_here if n in per[t]]
        extra = f" Local picks here include {name_list(loc[:4])}." if loc else ""
        cu = collections.Counter(r["cuisine"] for r in rows if r["concourse"] == t and r["name"] in per[t])
        main += f'''
    <section class="concourse-section" id="concourse-{t.lower()}" aria-labelledby="conc-title-{t.lower()}">
      <div class="conc-header">
        <h2 class="conc-title" id="conc-title-{t.lower()}">&#9992;&#65039; Dallas Airport Terminal {t}</h2>
        <span class="conc-count">{len(per[t])} restaurants</span>
      </div>
      <p class="conc-desc">Terminal {t} at DFW has {len(per[t])} different places to eat and drink, with the most choice in {plain_list(cuisine_label(c) for c, _ in cu.most_common(3))}.{extra}</p>
      <div class="restaurant-grid" id="grid-{t.lower()}">
        <!-- Populated by JS -->
      </div>
    </section>'''
    main += "\n  </div>\n</main>\n"

    # ---- script
    rows_js = ",\n".join("  {" + ",".join(f"{k}:{js(v)}" for k, v in r.items()) + "}" for r in rows)
    logos_js = ",\n".join(f"  {js(n)}:{js(logos[n])}" for n in sorted(logos, key=str.lower))
    i = script.index("const RESTAURANTS = [")
    j = script.index("\n]", i) + 2
    script = script[:i] + "const RESTAURANTS = [\n" + rows_js + "\n]" + script[j:]
    li = script.index("const LOGO_DATA = {")
    lj = script.index("\n}", li) + 2
    script = script[:li] + "const LOGO_DATA = {\n" + logos_js + "\n}" + script[lj:]
    subs = [
        ('const CONCOURSE_ORDER = ["Atrium","T","A","B","C","D","E","F"];', 'const CONCOURSE_ORDER = ["A","B","C","D","E"];'),
        ('o.textContent="Concourse "+c;', 'o.textContent="Terminal "+c;'),
        ('alt="${r.name} at Atlanta Airport"', 'alt="${r.name} at Dallas Airport"'),
        # cards are not links (no per-restaurant pages yet)
        ('''<article class="restaurant-card" onclick="window.location='atlanta-restaurant-'+encodeURIComponent('${slugify(r.name)}').replace(/%/g,'')+ '.html'" role="button" tabindex="0"
    onkeydown="if(event.key===\\'Enter\\')this.click()">''', '<article class="restaurant-card">'),
        # DFW publishes no hours: show nearest gate, or the number of locations
        ('<div class="restaurant-meta"><span class="restaurant-hours">&#x1F550; ${r.hours||(r.open+" &ndash; "+r.close)}</span></div>',
         '<div class="restaurant-meta"><span class="restaurant-hours">&#x1F4CD; ${locs.length>1?locs.length+" locations":r.gate}</span></div>'),
        ("const concourses=[...new Set(getLocations(r.name).map(l=>l.concourse))];",
         "const locs=getLocations(r.name);\n  const concourses=[...new Set(locs.map(l=>l.concourse))];"),
    ]
    for a, b in subs:
        assert script.count(a) == 1, f"template changed, can't find: {a[:70]}"
        script = script.replace(a, b)

    page = head + "</head>\n<body>\n" + header + "\n\n" + ld + hero + main + footer + "\n" + script + "\n</body>\n</html>\n"
    assert "Atlanta" not in page.replace("atlanta-airport-restaurants.html", "").replace("Atlanta Airport restaurants</a>", "").replace("ATL &mdash; Atlanta", ""), "leftover Atlanta text"
    open(OUT, "w", encoding="utf-8", newline="\n").write(page)
    print(f"{total} locations, {n_unique} restaurants; per terminal: { {t: len(per[t]) for t in TERMINALS} }; logos: {len(logos)}")
    if guessed:
        print("cuisine guessed (add to CUISINE):", "; ".join(guessed))


if __name__ == "__main__":
    main()
