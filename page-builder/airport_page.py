"""Shared builder for the generated airport pages ({city}-airport-restaurants.html).

Each airport has a small build_{code}_page.py in its scraper folder that turns its scraped JSON into
rows, writes the airport-specific wording, and calls build(cfg). This module supplies everything
common: the page head (taken from the Atlanta page, which ranks well), site header/footer, SEO tags
and JSON-LD, the hero, terminal sections with pre-rendered cards (so search engines see every
restaurant without running JS), and the card/filter script.

Row format: {name, concourse (area key), gate, hours ("" = not published), cuisine, desc, features}
plus "logo" (URL, optional; embedded as an 80x80 white-background PNG and cached).
"""
import base64, collections, html, io, json, os, re, sys, time

import requests
from PIL import Image

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SITE = "https://www.airportfoodguide.com"   # the URL Cloudflare Pages finally serves (no redirects)
ICON_LINKS = '<link rel="icon" href="favicon.ico" sizes="any">\n<link rel="apple-touch-icon" href="apple-touch-icon.png">'


def page_url(page):
    """Canonical URL of a page: www host, no .html (Cloudflare Pages 308-redirects x.html to x)."""
    return f"{SITE}/" + (page[:-5] if page.endswith(".html") else page)


def add_icons(page_html):
    return page_html if 'rel="apple-touch-icon"' in page_html else page_html.replace(
        '<link rel="canonical"', ICON_LINKS + '\n<link rel="canonical"', 1)
TEMPLATE = os.path.join(ROOT, "atlanta-airport-restaurants.html")

# Every airport guide on the site, in nav order. live=False keeps a guide out of nav/footer links.
AIRPORTS = [
    {"code": "ATL", "city": "Atlanta", "page": "atlanta-airport-restaurants.html", "live": True},
    {"code": "DFW", "city": "Dallas", "page": "dallas-airport-restaurants.html", "live": True},
    {"code": "LAX", "city": "Los Angeles", "page": "los-angeles-airport-restaurants.html", "live": True},
    {"code": "DEN", "city": "Denver", "page": "denver-airport-restaurants.html", "live": True},
    {"code": "ORD", "city": "Chicago", "page": "chicago-airport-restaurants.html", "live": True},
    {"code": "JFK", "city": "New York", "page": "new-york-airport-restaurants.html", "live": True},
    {"code": "MIA", "city": "Miami", "page": "miami-airport-restaurants.html", "live": True},
    {"code": "SEA", "city": "Seattle", "page": "seattle-airport-restaurants.html", "live": True},
]
CUISINES = ["American", "Fast Food", "Coffee & Bakery", "Bar & Grill", "Asian", "Mexican", "Italian", "Seafood",
            "Healthy", "Southern", "BBQ", "Bakery & Desserts", "Latin & Caribbean"]


# ---------------------------------------------------------------- text helpers
def e(s):
    """HTML-escape text and encode non-ASCII as entities (pages use entities, see CLAUDE.md)."""
    return html.escape(s, quote=False).encode("ascii", "xmlcharrefreplace").decode()


def n(name):
    """A restaurant name for page prose: escaped, curly apostrophe."""
    return e(name.replace("'", "’"))


def plain_list(items):
    items = list(items)
    if len(items) <= 2:
        return " and ".join(items)
    return ", ".join(items[:-1]) + ", and " + items[-1]


def name_list(names):
    return plain_list(n(x) for x in names)


def cuisine_label(c):
    return {"American": "American food", "Fast Food": "fast food", "Coffee & Bakery": "coffee and bakeries",
            "Bar & Grill": "bars and grills", "Bakery & Desserts": "desserts and snacks", "Healthy": "healthy options",
            "Italian": "Italian food and pizza", "Mexican": "Mexican food", "Asian": "Asian food", "BBQ": "barbecue",
            "Seafood": "seafood", "Southern": "Southern food", "Latin & Caribbean": "Latin and Caribbean food"}[c]


def clean(s):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s or "")).split())


def first_sentence(text, fallback):
    t = clean(text)
    if len(t) < 12:
        return fallback
    m = re.match(r"(.{25,230}?[.!?])(\s|$)", t)
    return (m.group(1) if m else t[:200].rsplit(" ", 1)[0] + "…").strip()


PHRASE = {"American": "American favorites", "Fast Food": "Quick-service fast food", "Coffee & Bakery": "Coffee, tea, and baked goods",
          "Bar & Grill": "Drinks and bar food", "Asian": "Asian dishes", "Mexican": "Mexican food", "Italian": "Pizza and Italian food",
          "Seafood": "Seafood", "Healthy": "Fresh, lighter options", "Southern": "Southern comfort food", "BBQ": "Barbecue",
          "Bakery & Desserts": "Sweets and snacks", "Latin & Caribbean": "Latin and Caribbean flavors"}


def fallback_desc(cuisine, where):
    """Description for a restaurant the airport publishes none for."""
    return f"{PHRASE[cuisine]} in {where}."


def norm_hours(h):
    """Normalize the many published hour formats to one style: 'Daily 5:00 AM – 10:00 PM'."""
    h = clean(h)
    if not h:
        return ""
    if re.fullmatch(r"(?i)always open|open 24[- ]hours?\b.*|24 hours|24/7", h):
        return "Open 24 hours"
    h = re.sub(r"(?i)\bmidnight\b", "12:00 AM", h)
    h = re.sub(r"(?i)\bnoon\b", "12:00 PM", h)
    h = re.sub(r"(?i)\b(\d{1,2})(?::(\d\d))?\s*([ap])\.?\s?m\.?(?![a-z])",
               lambda m: f"{int(m.group(1))}:{m.group(2) or '00'} {m.group(3).upper()}M", h)
    h = re.sub(r"(?i)^(sunday\s*-\s*saturday|monday\s*-\s*sunday|mon\s*-\s*sun|daily)\s*[:,]?\s*", "Daily ", h)
    h = re.sub(r"(?i)\b(sunday\s*-\s*saturday|monday\s*-\s*sunday)\s*:?\s*", "daily ", h)   # inside multi-part hours
    h = h.replace(" | ", "; ")
    h = re.sub(r"(?<=[0-9M])\s*-\s*(?=\d)", " – ", h)              # time ranges get an en dash
    h = re.sub(r"\s*–\s*", " – ", h)
    if re.fullmatch(r"(?i)(Daily )?(12:00 AM – 12:00 AM|12:00 AM – 11:59 PM|open 24 hours|24 hours a day|24/7)", h):
        return "Open 24 hours"
    return h


_T = re.compile(r"(\d{1,2}):(\d\d) ([AP])M – (\d{1,2}):(\d\d) ([AP])M")


def open_close(h):
    """Minutes after midnight for the first time range in normalized hours, or None."""
    m = _T.search(h or "")
    if not m:
        return None
    o = (int(m.group(1)) % 12 + (12 if m.group(3) == "P" else 0)) * 60 + int(m.group(2))
    c = (int(m.group(4)) % 12 + (12 if m.group(6) == "P" else 0)) * 60 + int(m.group(5))
    if c <= o:            # closes after midnight
        c += 24 * 60
    return o, c


GUESS = [
    ("Coffee & Bakery", r"\bcoffee|caf[eé]\b|caffe|espresso|starbucks|dunkin|peet|bagel|bakery|pastr|tea leaf|latte|croissant"),
    ("Mexican", r"mexic|taco|tequila|burrito|cantina|tortas|tex-?mex|salsa|margarita"),
    ("Latin & Caribbean", r"cuban|caribbean|jamaican|haitian|creole|empanada|colombian|peruvian|venezuelan|arepa"),
    ("BBQ", r"\bbbq\b|barbe?cue|bar-?b-?q|smokehouse"),
    ("Asian", r"asian|sushi|ramen|chinese|wok|panda|noodle|japan|thai|pho\b|dumpling|teriyaki|korean|bao\b|poke"),
    ("Italian", r"pizza|italian|pasta|trattoria|panini|osteria"),
    ("Seafood", r"seafood|oyster|lobster|crab|fish|clam|shrimp"),
    ("Healthy", r"smoothie|juice|salad|healthy|acai|açaí|jamba|vegan|bowl"),
    ("Bakery & Desserts", r"ice cream|gelato|dessert|cupcake|chocolate|candy|donut|doughnut|pretzel|cinnabon|cookie|sweets|frozen yogurt|popcorn"),
    ("Southern", r"southern|fried chicken|biscuit|soul food|cajun|creole"),
    ("Fast Food", r"mcdonald|burger king|wendy|chick-?fil-?a|popeyes|kfc|kentucky fried|five guys|shake shack|smashburger|carl'?s jr|subway|wingstop|chicken tender|chicken finger|nathan'?s|sbarro|auntie"),
    ("Bar & Grill", r"\bbar\b|pub\b|tavern|brew|taphouse|tap house|sports|grill|wine|beer|saloon|lounge|cocktail|spirits|distill"),
]


def guess_cuisine(*texts):
    t = " ".join(texts).lower()
    for cuisine, pat in GUESS:
        if re.search(pat, t):
            return cuisine
    return "American"


def features_from(tags, skip=(), limit=3):
    out = []
    for t in re.split(r"[,;|]", tags or ""):
        t = clean(t)
        if not t or t.startswith(("#", "$")) or t.lower() in skip or len(t) > 22 or re.search(r"[A-Z][a-z]+[A-Z]", t):
            continue
        t = t[0].upper() + t[1:]
        if t.lower() not in (o.lower() for o in out):
            out.append(t)
    return ", ".join(out[:limit])


# ---------------------------------------------------------------- logos
SESSION = requests.Session()
SESSION.headers["User-Agent"] = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131"


def fetch(url, tries=4):
    for k in range(tries):
        try:
            time.sleep(0.4)                       # be gentle with airport sites
            r = SESSION.get(url, timeout=(10, 20))
            if r.status_code == 429 and k < tries - 1:
                time.sleep(10 * (k + 1))
                continue
            r.raise_for_status()
            return r.content
        except requests.RequestException:
            if k == tries - 1:
                raise


def svg_to_png(svgs):
    """Rasterize {url: svg bytes} with a headless browser (Pillow cannot read SVG). Returns {url: png bytes}."""
    from playwright.sync_api import sync_playwright
    out = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={"width": 400, "height": 400})
        for url, data in svgs.items():
            uri = "data:image/svg+xml;base64," + base64.b64encode(data).decode()
            page.set_content(f'<body style="margin:0;background:transparent"><img id="i" src="{uri}" '
                             'style="max-width:240px;max-height:240px;width:240px;height:240px;object-fit:contain"></body>')
            page.wait_for_function("document.getElementById('i').complete")
            out[url] = page.locator("#i").screenshot(omit_background=True)
        b.close()
    return out


def to_data_uri(data):
    img = Image.open(io.BytesIO(data)).convert("RGBA")
    bg = Image.new("RGBA", img.size, (255, 255, 255, 255))
    bg.paste(img, mask=img.split()[3])
    bg = bg.convert("RGB")
    bg.thumbnail((80, 80), Image.LANCZOS)
    buf = io.BytesIO()
    bg.save(buf, format="PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def is_svg(data):
    head = data[:300].lstrip().lower()
    return head.startswith(b"<svg") or (head.startswith(b"<?xml") and b"<svg" in data[:2000].lower())


def load_logos(rows, cache_path, raw=None):
    """Logos as 80x80 white-background PNG data URIs, cached by URL in cache_path.
    raw: optional {url: base64 image bytes} saved by a scraper, for hosts that block plain downloads."""
    cache = json.load(open(cache_path, encoding="utf-8")) if os.path.exists(cache_path) else {}
    want = {}
    for r in rows:
        if r.get("logo") and r["name"] not in want:
            want[r["name"]] = r["logo"]
    svgs = {}
    for name, url in want.items():
        if url in cache or url in svgs:
            continue
        try:
            data = base64.b64decode(raw[url]) if raw and url in raw else fetch(url)
            if is_svg(data):
                svgs[url] = data
                continue
            cache[url] = to_data_uri(data)
            json.dump(cache, open(cache_path, "w", encoding="utf-8"))
            print(f"  logo: {name}", flush=True)
        except Exception as ex:
            print(f"  logo failed for {name}: {ex}", flush=True)
    if svgs:
        for url, png in svg_to_png(svgs).items():
            cache[url] = to_data_uri(png)
        print(f"  rasterized {len(svgs)} SVG logos", flush=True)
    json.dump(cache, open(cache_path, "w", encoding="utf-8"))
    return {name: cache[url] for name, url in want.items() if url in cache}


# ---------------------------------------------------------------- data summary
class Stats:
    def __init__(self, rows, areas):
        self.rows, self.areas = rows, areas
        self.label = {k: lab for k, lab, _ in areas}
        self.keys = [k for k, _, _ in areas]
        self.total = len(rows)
        self.names = sorted({r["name"] for r in rows}, key=str.lower)
        self.unique = len(self.names)
        self.per = {k: sorted({r["name"] for r in rows if r["concourse"] == k}, key=str.lower) for k in self.keys}
        self.cuisine = {r["name"]: r["cuisine"] for r in rows}
        self.by_cuisine = collections.Counter(self.cuisine.values())
        self.biggest = max(self.keys, key=lambda k: len(self.per[k]))
        self.ranked = sorted(self.keys, key=lambda k: -len(self.per[k]))
        oc = [(r, open_close(r["hours"])) for r in rows]
        self.h24 = sorted({r["name"] for r in rows if r["hours"] == "Open 24 hours"}, key=str.lower)
        self.with_hours = sum(1 for r in rows if r["hours"])
        early = [(t[0], r["name"]) for r, t in oc if t and t[0] <= 5 * 60]
        late = [(t[1], r["name"]) for r, t in oc if t and t[1] >= 23 * 60]
        self.earliest = min((t for t, _ in early if t >= 60), default=None)   # a 12:00 AM "opening" is overnight service
        self.early = sorted({nm for _, nm in early}, key=str.lower)
        self.late = sorted({nm for _, nm in late}, key=str.lower)

    def where(self, name):
        """Where a restaurant is, for use inside parentheses: area labels without their own "(...)" part."""
        ks = [k for k in self.keys if name in self.per[k]]
        return plain_list(re.sub(r" \(.*\)$", "", self.label[k]) for k in ks)

    def present(self, names):
        return [x for x in names if x in self.names]

    def of_cuisine(self, c):
        return [x for x in self.names if self.cuisine[x] == c]

    def top_cuisines(self, k=4, area=None):
        names = self.per[area] if area else self.names
        return [c for c, _ in collections.Counter(self.cuisine[x] for x in names).most_common(k)]


def plural(k, word):
    return f"{k} {word}{'' if k == 1 else 's'}"


def clock(minutes):
    h, m = divmod(minutes % (24 * 60), 60)
    return f"{(h % 12) or 12}:{m:02d} {'AM' if h < 12 else 'PM'}"


def area_desc(S, k, local=(), extra=""):
    """Default per-terminal paragraph, generated from the data."""
    names = S.per[k]
    lab = S.label[k]
    if not names:
        return ""
    if len(names) < 3:
        txt = f"{lab} has {plain_list(n(x) for x in names)}."
    else:
        txt = (f"{lab} has {len(names)} different places to eat and drink, with the most choice in "
               f"{plain_list(cuisine_label(c) for c in S.top_cuisines(3, k))}.")
    loc = [x for x in local if x in names]
    if loc and len(names) >= 3:
        txt += f" Local picks here include {name_list(loc[:4])}."
    return txt + (" " + extra if extra else "")


def hours_paragraph(S, city, code):
    """Hours section text, generated from published hours."""
    parts = [f"{city} airport restaurant hours below are as published by {code}. Most places open before the first "
             f"morning departures and close in the late evening, but hours vary by location and can change with flight schedules."]
    if S.h24:
        parts.append(f"Open 24 hours: {name_list(S.h24)}.")
    if S.earliest is not None and S.early:
        parts.append(f"The earliest openings are at {clock(S.earliest)}; {plural(len(S.early), 'restaurant')} open by 5:00 AM, "
                     f"including {name_list(S.early[:6])}.")
    if S.late:
        parts.append(f"For late flights, {plural(len(S.late), 'restaurant')} {'stays' if len(S.late) == 1 else 'stay'} open "
                     f"until 11:00 PM or later{', such as' if len(S.late) > 1 else ':'} {name_list(S.late[:6])}.")
    return " ".join(parts)


def hours_faq(S, city, code):
    out = []
    if S.early:
        a = f"{plural(len(S.early), 'restaurant')} at {code} open by 5:00 AM, including {', '.join(S.early[:6])}."
        if S.h24:
            a += f" Open 24 hours: {', '.join(S.h24)}."
        out.append((f"What food is open early at {city} Airport?", a))
    if S.late:
        out.append((f"What restaurants are open late at {city} Airport?",
                    f"{plural(len(S.late), 'restaurant')} at {code} {'stays' if len(S.late) == 1 else 'stay'} open until 11:00 PM or later: {', '.join(S.late[:6])}."
                    " Hours vary by location, so check before you go."))
    return out


# ---------------------------------------------------------------- shared page chrome
def header_html():
    live = [a for a in AIRPORTS if a["live"]]
    desk = "\n".join(f'      <a class="nav-btn" href="{a["page"]}">{a["code"]}</a>' for a in live)
    mob = "\n".join(f'    <a class="nav-btn" href="{a["page"]}">{a["code"]} &mdash; {e(a["city"])}</a>' for a in live)
    return f'''<header>
  <div class="header-inner">
    <a class="logo" href="index.html" aria-label="Airport Food Guide home">
      <div class="logo-icon">&#9992;&#65039;</div>
      <div class="logo-text">Airport Food<span> Guide</span></div>
    </a>
    <nav class="header-nav" aria-label="Main navigation">
{desk}
      <a class="nav-btn" href="shop.html">Shop</a>
    </nav>
    <button class="mobile-menu-btn" onclick="document.getElementById('mobile-menu').classList.toggle('open')" aria-label="Toggle menu">&#9776;</button>
  </div>
  <nav class="mobile-menu" id="mobile-menu" aria-label="Mobile navigation">
{mob}
    <a class="nav-btn" href="shop.html">Shop (Coming Soon)</a>
  </nav>
</header>'''


def footer_html():
    items = "\n".join(f'        <li><a href="{a["page"] if a["live"] else "#"}">{a["code"]} &mdash; {e(a["city"])}</a></li>'
                      for a in AIRPORTS)
    return f'''<footer>
  <div class="footer-inner">
    <div>
      <div class="footer-logo">
        <div class="footer-logo-icon">&#9992;&#65039;</div>
        <div class="footer-logo-text">Airport Food<span> Guide</span></div>
      </div>
      <p class="footer-tagline">Your complete guide to dining at major US airports.</p>
    </div>
    <div>
      <div class="footer-col-title">Airports</div>
      <ul class="footer-links">
{items}
      </ul>
    </div>
    <div>
      <div class="footer-col-title">About</div>
      <ul class="footer-links">
        <li><a href="about.html">About Us</a></li>
        <li><a href="shop.html">Shop (Coming Soon)</a></li>
      </ul>
    </div>
  </div>
  <div class="footer-bottom">
    <span>&copy; 2026 Airport Food Guide. All rights reserved.</span>
    <span>Made for travelers, by travelers &#9992;&#65039;</span>
  </div>
</footer>'''


def other_guides_html(code):
    links = [f'<a href="{a["page"]}" style="color:var(--accent)">{e(a["city"])} Airport restaurants ({a["code"]})</a>'
             for a in AIRPORTS if a["live"] and a["code"] != code]
    return f'''
  <div class="seo-section" style="max-width:860px;margin:0 auto 48px;padding:0 24px;">
    <h2 class="seo-section-title">More Airport Restaurant Guides</h2>
    <p>Flying on from here? See our other guides: {plain_list(links)}.</p>
  </div>
'''


def og_tags(title, desc, url):
    a = lambda s: html.escape(s, quote=True)
    return (f'<meta property="og:type" content="website">\n<meta property="og:site_name" content="Airport Food Guide">\n'
            f'<meta property="og:title" content="{a(title)}">\n<meta property="og:description" content="{a(desc)}">\n'
            f'<meta property="og:url" content="{url}">\n<meta name="twitter:card" content="summary">\n'
            f'<meta name="twitter:title" content="{a(title)}">\n<meta name="twitter:description" content="{a(desc)}">\n')


def replace_chrome(page_html):
    """Swap a hand-maintained page's <header> and <footer> for the shared ones."""
    s = page_html
    i, j = s.index("<header>"), s.index("</header>") + len("</header>")
    s = s[:i] + header_html() + s[j:]
    i, j = s.index("<footer>"), s.index("</footer>") + len("</footer>")
    return s[:i] + footer_html() + s[j:]


# ---------------------------------------------------------------- card script
SCRIPT = r'''<script>
const RESTAURANTS = [
__ROWS__
];

const LOGO_DATA = {
__LOGOS__
};

const CUISINE_ICONS = {"American":"&#x1F354;","Fast Food":"&#x1F35F;","Coffee & Bakery":"&#x2615;","Bar & Grill":"&#x1F37A;","Asian":"&#x1F35C;","Mexican":"&#x1F32E;","Italian":"&#x1F355;","Seafood":"&#x1F99E;","Healthy":"&#x1F957;","Southern":"&#x1F357;","BBQ":"&#x1F969;","Bakery & Desserts":"&#x1F9C1;","Latin & Caribbean":"&#x1F334;","default":"&#x1F37D;"};
const AREAS = __AREAS__;
const AREA_ORDER = AREAS.map(a=>a[0]);
const AREA_LABEL = Object.fromEntries(AREAS.map(a=>[a[0],a[1]]));
const AREA_SHORT = Object.fromEntries(AREAS.map(a=>[a[0],a[2]]));
const HOURS_PUBLISHED = __HOURS__;
const CITY = __CITY__;

function slugify(s){return s.toLowerCase().replace(/[^a-z0-9]+/g,"-").replace(/^-|-$/g,"");}
function getCuisineIcon(c){return CUISINE_ICONS[c]||CUISINE_ICONS.default;}
function esc(s){return String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/"/g,"&quot;");}

function getUnique(){
  const seen={};
  return RESTAURANTS.reduce((acc,r)=>{if(!seen[r.name]){seen[r.name]=true;acc.push(r);}return acc;},[]);
}
function getLocations(name){return RESTAURANTS.filter(r=>r.name===name);}

function renderCard(r,area){
  const locs=getLocations(r.name);
  const here=area?locs.filter(l=>l.concourse===area):locs;
  const areas=[...new Set(locs.map(l=>l.concourse))];
  const lg=LOGO_DATA[r.name];
  const logoHtml=lg
    ?`<div class="restaurant-logo" style="background:white;overflow:hidden;padding:4px;"><img src="${lg}" alt="${esc(r.name)} at ${CITY} Airport" style="width:100%;height:100%;object-fit:contain;" loading="lazy"></div>`
    :`<div class="restaurant-logo" aria-hidden="true">${getCuisineIcon(r.cuisine)}</div>`;
  const place=here.length>1?here.length+" locations":here[0].gate;
  const hrs=[...new Set(here.map(l=>l.hours||"Hours not listed"))];
  const hours=hrs.length>1?"Hours vary by location":hrs[0];
  return `<article class="restaurant-card">
    <div class="restaurant-card-top">
      ${logoHtml}
      <div class="restaurant-info">
        <div class="restaurant-name" title="${esc(r.name)}">${esc(r.name)}</div>
        <div class="restaurant-badges">
          <span class="badge badge-cuisine">${r.cuisine}</span>
          ${areas.map(c=>`<span class="badge badge-concourse">&#9992; ${AREA_SHORT[c]}</span>`).join("")}
        </div>
      </div>
    </div>
    <div class="restaurant-card-bottom">
      <div class="restaurant-desc">${esc(r.desc)}</div>
      <div class="restaurant-meta"><span class="restaurant-hours">&#x1F4CD; ${esc(place)}</span>${HOURS_PUBLISHED?`<span class="restaurant-hours">&#x1F550; ${esc(hours)}</span>`:""}</div>
    </div>
  </article>`;
}

function populateFilters(){
  const cuisines=[...new Set(RESTAURANTS.map(r=>r.cuisine))].sort();
  const cf=document.getElementById("cuisine-filter");
  cuisines.forEach(c=>{const o=document.createElement("option");o.value=c;o.innerHTML=getCuisineIcon(c)+" "+c;cf.appendChild(o);});
  const conc=document.getElementById("concourse-filter");
  AREA_ORDER.forEach(c=>{const o=document.createElement("option");o.value=c;o.textContent=AREA_LABEL[c];conc.appendChild(o);});
}

function filterAndRender(){
  const q=(document.getElementById("search-input")?.value||"").toLowerCase();
  const cuisine=document.getElementById("cuisine-filter")?.value||"";
  const area=document.getElementById("concourse-filter")?.value||"";
  let unique=getUnique();
  if(q) unique=unique.filter(r=>(r.name+" "+r.cuisine+" "+r.desc+" "+r.features).toLowerCase().includes(q));
  if(cuisine) unique=unique.filter(r=>r.cuisine===cuisine);
  if(area){const names=RESTAURANTS.filter(r=>r.concourse===area).map(r=>r.name);unique=unique.filter(r=>names.includes(r.name));}
  const grid=document.getElementById("main-restaurant-grid");
  const count=document.getElementById("result-count");
  if(grid) grid.innerHTML=unique.length?unique.map(r=>renderCard(r,area)).join(""):`<div class="empty-state" style="grid-column:1/-1;text-align:center;padding:60px 0"><div style="font-size:48px;margin-bottom:16px">&#x1F37D;&#xFE0F;</div><p style="color:var(--text-soft)">No restaurants match your filters.</p></div>`;
  if(count) count.textContent=unique.length+" spot"+(unique.length!==1?"s":"");
}

function renderConcourseGrids(){
  AREA_ORDER.forEach(c=>{
    const grid=document.getElementById("grid-"+slugify(c));
    if(!grid) return;
    const names=[...new Set(RESTAURANTS.filter(r=>r.concourse===c).map(r=>r.name))];
    grid.innerHTML=getUnique().filter(r=>names.includes(r.name)).map(r=>renderCard(r,c)).join("");
  });
}

document.addEventListener("DOMContentLoaded",()=>{
  populateFilters();
  filterAndRender();
  renderConcourseGrids();
});
</script>'''


def slug(s):
    return re.sub(r"^-|-$", "", re.sub(r"[^a-z0-9]+", "-", s.lower()))


def static_card(r, here, all_areas, short, city, hours_published, icon):
    """Same markup as renderCard (without the logo image) for the pre-rendered terminal grids."""
    place = f"{len(here)} locations" if len(here) > 1 else here[0]["gate"]
    hrs = sorted({h["hours"] or "Hours not listed" for h in here})
    hours = "Hours vary by location" if len(hrs) > 1 else hrs[0]
    badges = "".join(f'<span class="badge badge-concourse">&#9992; {e(short[k])}</span>' for k in all_areas)
    meta = f'<span class="restaurant-hours">&#x1F4CD; {e(place)}</span>'
    if hours_published:
        meta += f'<span class="restaurant-hours">&#x1F550; {e(hours)}</span>'
    return f'''<article class="restaurant-card">
    <div class="restaurant-card-top">
      <div class="restaurant-logo" aria-hidden="true">{icon}</div>
      <div class="restaurant-info">
        <h3 class="restaurant-name" style="margin:0">{e(r["name"])}</h3>
        <div class="restaurant-badges"><span class="badge badge-cuisine">{e(r["cuisine"])}</span>{badges}</div>
      </div>
    </div>
    <div class="restaurant-card-bottom">
      <div class="restaurant-desc">{e(r["desc"])}</div>
      <div class="restaurant-meta">{meta}</div>
    </div>
  </article>'''


ICONS = {"American": "&#x1F354;", "Fast Food": "&#x1F35F;", "Coffee & Bakery": "&#x2615;", "Bar & Grill": "&#x1F37A;",
         "Asian": "&#x1F35C;", "Mexican": "&#x1F32E;", "Italian": "&#x1F355;", "Seafood": "&#x1F99E;",
         "Healthy": "&#x1F957;", "Southern": "&#x1F357;", "BBQ": "&#x1F969;", "Bakery & Desserts": "&#x1F9C1;",
         "Latin & Caribbean": "&#x1F334;"}


# ---------------------------------------------------------------- page
def build(cfg):
    """cfg keys: code, city, page, airport, place, area_word, areas [(key, label, short)], rows, stats,
    logo_cache, hours_published, title_area ("Terminals 1-8"), meta_desc, intro [html paragraphs],
    where [html], sections [(h2, html)], area_desc {key: html}, faq [(q, a)], map {bbox, lat, lon, text}"""
    code, city, rows, S = cfg["code"], cfg["city"], cfg["rows"], cfg["stats"]
    areas = cfg["areas"]
    short = {k: s for k, _, s in areas}
    for r in rows:
        assert r["cuisine"] in CUISINES, f"bad cuisine {r['cuisine']} for {r['name']}"
        assert r["concourse"] in short, f"unknown area {r['concourse']} for {r['name']}"
    logos = load_logos(rows, cfg["logo_cache"], cfg.get("logo_raw")) if cfg.get("logo_cache") else {}
    url = page_url(cfg["page"])
    title = f"{city} Airport Restaurants – Complete Guide to Dining at {code} | Airport Food Guide"
    desc = cfg["meta_desc"]
    assert len(desc) <= 160, f"meta description is {len(desc)} chars"

    tpl = open(TEMPLATE, encoding="utf-8").read()
    head = add_icons(tpl[:tpl.index("</head>")])
    head = re.sub(r"<title>.*?</title>", lambda m: f"<title>{e(title)}</title>", head)
    head = re.sub(r'<meta name="description" content="[^"]*">', lambda m: f'<meta name="description" content="{html.escape(desc, quote=True)}">', head)
    head = re.sub(r'<link rel="canonical" href="[^"]*">', lambda m: f'<link rel="canonical" href="{url}">', head)
    head = re.sub(r'<meta property="og:.*?>\n|<meta name="twitter:.*?>\n', "", head)
    head = head.replace(f'<link rel="canonical" href="{url}">', f'<link rel="canonical" href="{url}">\n' + og_tags(title, desc, url).rstrip("\n"))

    faq = cfg["faq"]
    assert len(faq) >= 4
    ld = ('<script type="application/ld+json">' + json.dumps({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
              {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{SITE}/"},
              {"@type": "ListItem", "position": 2, "name": f"{city} Airport Restaurants", "item": url}]}, indent=2) + "</script>\n"
          '<script type="application/ld+json">' + json.dumps({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
              {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": clean(a)}} for q, a in faq]},
              indent=2, ensure_ascii=False) + "</script>\n")

    badge = 'style="background:rgba(255,255,255,0.1);color:white;font-size:13px"'
    n_areas = len(areas)
    hero = f'''
<div class="detail-hero">
  <div class="detail-hero-inner">
    <nav class="breadcrumb" aria-label="Breadcrumb">
      <a href="index.html">Home</a>
      <span class="breadcrumb-sep">&#x203a;</span>
      <span>{e(city)} Airport Restaurants</span>
    </nav>
    <h1 class="detail-name">{e(city)} Airport Restaurants</h1>
    <div class="detail-badges">
      <span class="badge" style="background:rgba(232,160,48,0.2);color:var(--accent-light);font-size:13px">&#9992; {code}</span>
      <span class="badge" {badge}>&#x1F4CD; {e(cfg["place"])}</span>
      <span class="badge" {badge}>&#x1F37D; {S.total} Restaurants</span>
      <span class="badge" {badge}>&#x1F3D9; {e(cfg.get("hero_areas") or f"{n_areas} {cfg['area_word']}s")}</span>
    </div>
  </div>
</div>
'''
    nav = "\n".join(f'    <a class="concourse-btn" href="#concourse-{slug(k)}">{e(lab)}</a>' for k, lab, _ in areas)
    sec = 'class="seo-section" style="max-width:860px;margin:24px auto 0;padding:0 24px;"'
    intro = "\n".join(f"    <p>{p}</p>" for p in cfg["intro"])
    sections = "".join(f'''
  <div {sec}>
    <h2 class="seo-section-title">{h}</h2>
    <p>{p}</p>
  </div>
''' for h, p in cfg["sections"])
    mp = cfg["map"]
    lat, lon = mp["lat"], mp["lon"]
    bbox = f"{lon - 0.035:.4f}%2C{lat - 0.03:.4f}%2C{lon + 0.035:.4f}%2C{lat + 0.03:.4f}" if "bbox" not in mp else mp["bbox"]
    gq = mp.get("gmaps") or cfg["airport"].replace(" ", "+")
    main = f'''
<main>
  <!-- AREA NAV -->
  <nav class="concourse-nav" aria-label="Jump to {cfg["area_word"].lower()}" style="max-width:1280px;margin:0 auto;padding:20px 24px 0;">
{nav}
    <a class="concourse-btn" href="#all-restaurants" style="background:var(--sky);color:white;border-color:var(--sky)">&#x1F37D; All Restaurants</a>
  </nav>

  <!-- SEO INTRO -->
  <div class="seo-intro" style="max-width:860px;margin:28px auto 0;padding:0 24px;">
{intro}
  </div>

  <div {sec.replace("24px auto 0", "32px auto 0")}>
    <h2 class="seo-section-title">Where to Eat in {e(city)} Airport</h2>
    <p>{cfg["where"]}</p>
  </div>
{sections}
  <!-- MAP -->
  <div class="seo-section" style="max-width:860px;margin:24px auto 32px;padding:0 24px;">
    <h2 class="seo-section-title">&#x1F5FA;&#xFE0F; {e(cfg["airport"])} Map</h2>
    <p style="margin-bottom:16px">{mp["text"]}</p>
    <div style="border-radius:8px;overflow:hidden;border:1px solid var(--runway);">
      <iframe title="{e(cfg["airport"])} Map"
        src="https://www.openstreetmap.org/export/embed.html?bbox={bbox}&amp;layer=mapnik&amp;marker={lat}%2C{lon}"
        width="100%" height="380" style="border:0;display:block;" allowfullscreen loading="lazy"
        aria-label="Map of {e(cfg["airport"])}"></iframe>
    </div>
    <p style="margin-top:10px;font-size:13px;color:var(--text-soft)">
      &#8599; <a href="https://www.google.com/maps/place/{gq}/@{lat},{lon},14z" target="_blank" rel="noopener noreferrer" style="color:var(--accent)">Open in Google Maps</a>
    </p>
  </div>

  <!-- FILTER BAR -->
  <div id="all-restaurants" style="max-width:1280px;margin:0 auto;padding:0 24px;">
    <div class="section-header" style="padding-top:16px">
      <div>
        <h2 class="section-title">All {e(city)} Airport Restaurants</h2>
        <p class="section-sub">{S.total} dining options &mdash; filter or browse by {cfg["area_word"].lower()} below</p>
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
        <label class="filter-label" for="concourse-filter">{cfg["area_word"]}</label>
        <select class="filter-select" id="concourse-filter" onchange="filterAndRender()" aria-label="Filter by {cfg["area_word"].lower()}">
          <option value="">All {cfg["area_word"]}s</option>
        </select>
      </div>
      <div class="filter-count" id="result-count" aria-live="polite"></div>
    </div>
    <section class="restaurant-grid" id="main-restaurant-grid" aria-label="All {code} restaurant listings"></section>
  </div>

  <!-- PER-AREA SECTIONS -->
  <div style="max-width:1280px;margin:0 auto;padding:0 24px 48px;">
'''
    for k, lab, _ in areas:
        names = S.per[k]
        cards = []
        for nm in names:
            locs = [r for r in rows if r["name"] == nm]
            here = [r for r in locs if r["concourse"] == k]
            all_areas = [a for a, _, _ in areas if any(r["concourse"] == a for r in locs)]
            cards.append(static_card(here[0], here, all_areas, short, city, cfg["hours_published"], ICONS[here[0]["cuisine"]]))
        main += f'''
    <section class="concourse-section" id="concourse-{slug(k)}" aria-labelledby="conc-title-{slug(k)}">
      <div class="conc-header">
        <h2 class="conc-title" id="conc-title-{slug(k)}">&#9992;&#65039; {e(city)} Airport {e(lab)}</h2>
        <span class="conc-count">{len(names)} restaurant{"s" if len(names) != 1 else ""}</span>
      </div>
      <p class="conc-desc">{cfg["area_desc"][k]}</p>
      <div class="restaurant-grid" id="grid-{slug(k)}">
{chr(10).join(cards)}
      </div>
    </section>'''
    main += "\n  </div>\n" + other_guides_html(code) + "</main>\n"

    js = lambda v: json.dumps(v, ensure_ascii=False)
    keep = ("name", "concourse", "gate", "hours", "cuisine", "desc", "features")
    rows_js = ",\n".join("  {" + ",".join(f"{k}:{js(r[k])}" for k in keep) + "}" for r in rows)
    logos_js = ",\n".join(f"  {js(x)}:{js(logos[x])}" for x in sorted(logos, key=str.lower))
    script = (SCRIPT.replace("__ROWS__", rows_js).replace("__LOGOS__", logos_js)
              .replace("__AREAS__", js([[k, lab, s] for k, lab, s in areas]))
              .replace("__HOURS__", "true" if cfg["hours_published"] else "false").replace("__CITY__", js(city)))
    page = (head + "</head>\n<body>\n" + header_html() + "\n\n" + ld + hero + main + footer_html() + "\n" + script
            + "\n</body>\n</html>\n")
    assert "Hartsfield" not in page and "Concourse T" not in page, "leftover Atlanta text"
    out = os.path.join(ROOT, cfg["page"])
    open(out, "w", encoding="utf-8", newline="\n").write(page)
    print(f"{cfg['page']}: {S.total} locations, {S.unique} restaurants, {S.with_hours} with hours, "
          f"{len(logos)} logos; per area: { {k: len(S.per[k]) for k in S.keys} }; {len(page) // 1024} KB")


def report_guesses(rows, fixed):
    """Print cuisine guesses that are not in the hand-checked map, so they can be reviewed."""
    g = sorted({(r["name"], r["cuisine"]) for r in rows if r["name"] not in fixed})
    if g:
        print("cuisine guessed (review, add to CUISINE):", "; ".join(f"{a} -> {b}" for a, b in g))


def stdout_utf8():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
