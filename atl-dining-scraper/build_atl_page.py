"""Update atlanta-airport-restaurants.html from a fresh atl_dine.json scrape.

    python atl-dining-scraper/atl_scraper.py       # refresh atl_dine.json
    python atl-dining-scraper/build_atl_page.py    # rewrite RESTAURANTS / LOGO_DATA / counts in the page

What it does:
- One RESTAURANTS entry per location in the feed. Entries with neither a location nor hours are
  skipped (usually not open yet), unless the page already lists them there, in which case the
  existing entry is kept.
- Restaurants already on the page keep their hand-written cuisine / desc / features and logo.
- Hours: the feed's text ("Mon-Sun 6am-10pm") wins over its structured hours, which sometimes have
  typos. Structured "00:00-00:00" with no text means UNKNOWN, not 24 hours. Hours that differ by day
  go in an extra `hours` display field. Unknown hours fall back to the page's previous hours for that
  location, else "Hours not listed".
- New restaurants get cuisine / desc / features from OVERRIDES or derived from the feed, and their
  logo is downloaded and processed per CLAUDE.md (white background, 80x80 PNG).
- Logos for restaurants no longer listed are dropped. Counts in the page text are recomputed.
Prose that names specific restaurants (SEO intro, FAQ) is NOT rewritten; review it by hand.
"""
import base64, collections, difflib, io, json, os, re, sys

import requests
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
PAGE = os.path.join(HERE, "..", "atlanta-airport-restaurants.html")
FEED = os.path.join(HERE, "atl_dine.json")
CONCOURSE_ORDER = ["Atrium", "T", "A", "B", "C", "D", "E", "F"]
CUISINES = {"American", "Fast Food", "Coffee & Bakery", "Bar & Grill", "Asian", "Mexican", "Italian",
            "Seafood", "Healthy", "Southern", "BBQ", "Bakery & Desserts"}

# Corrections to names on the current page (old name -> correct name).
NAME_FIXES = {"Willy's Mexicana Grill": "Willy's Mexican Grill", "Starbucks": "Starbucks Coffee", "LeeAnn Chin": "Leeann Chin"}

# Hand-written fields for new restaurants whose feed data is thin. Keyed by feed name.
OVERRIDES = {
    "Atlanta United Bar & Grill": {"cuisine": "Bar & Grill", "features": "Sports Bar, Full Bar, Vegetarian Options"},
    "Cava": {"cuisine": "Healthy", "features": "Mediterranean, Bowls, Pitas"},
    "Century Bar & Bites": {"cuisine": "Bar & Grill", "desc": "Bar with drinks and bites near Gate D36.", "features": "Full Bar, Bites"},
    "Duff's Deli & Market": {"cuisine": "American", "features": "Deli, Breakfast, Coffee"},
    "Fat Tuesday": {"cuisine": "Bar & Grill", "features": "Frozen Daiquiris, Cocktails, New Orleans Style"},
    "Johnny's Chicken & Waffles": {"cuisine": "Southern", "features": "Chicken & Waffles, Brunch, Southern"},
    "Modern Market Eatery": {"cuisine": "Healthy", "features": "Salads, Sandwiches, Made from Scratch"},
    "Old Fourth Distillery": {"cuisine": "Bar & Grill", "desc": "Bar from Atlanta's Old Fourth Distillery, pouring its locally made spirits and cocktails.", "features": "Local Atlanta, Spirits, Cocktails"},
    "Wolfgang Puck Express": {"cuisine": "American", "features": "Salads, Sandwiches, Quick Service"},
    "Za'Acai Cafe": {"cuisine": "Healthy", "desc": "Café near Gate D29.", "features": "Café"},
}

TIME = r"(\d{1,2})(?::(\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)"


def key(name):
    return re.sub(r"[^a-z0-9]", "", name.lower().replace("&", "and").replace("’", "'"))


def t12(h, m):
    h %= 24
    return f"{(h % 12) or 12}:{m:02d} {'AM' if h < 12 else 'PM'}"


def parse_time(h, m, ap):
    h, m = int(h), int(m or 0)
    pm = ap.lower().startswith("p")
    if pm and h != 12:
        h += 12
    if not pm and h == 12:
        h = 0
    return t12(h, m)


def tidy(text):
    return re.sub(r"\s+", " ", re.sub(r"\s*\n\s*", "; ", text)).strip(" ;")


def hours_for(rec):
    """Return (open, close, hours_text_or_''); ('', '', '') when unknown."""
    text = tidy(rec.get("opening_hours_text") or "")
    try:
        st = json.loads(rec.get("opening_hours_struct") or "null") or {}
    except ValueError:
        st = {}
    spans = [(d.get("oh"), d.get("ch")) for d in st.values() if d.get("value") and d.get("oh")]
    real = [s for s in spans if s != ("00:00", "00:00")]

    if text:
        core = re.sub(r"(?i)^mon\s*-\s*sun\s*", "", text)
        core = re.sub(r"(?i)[\s/(]*(or\s+)?last flight\)?", "", core).strip(" .;")
        times = re.findall(TIME, core, re.I)
        if re.fullmatch(r"(?i)(open\s+)?24\s*(hours|hrs\.?)", core):
            return "12:00 AM", "11:59 PM", ""
        if len(times) == 2 and not re.search(r"(?i)\b(mon|tue|wed|thu|fri|sat|sun|closed|24)", core):
            return parse_time(*times[0]), parse_time(*times[1]), ""
        # varies by day (or unparseable): show the text, keep the most common span as open/close
        o = c = ""
        if real:
            (oh, ch), _ = collections.Counter(real).most_common(1)[0]
            o, c = t12(*map(int, oh.split(":"))), t12(*map(int, ch.split(":")))
        return o, c, text
    if real and len(set(real)) == 1:
        oh, ch = real[0]
        return t12(*map(int, oh.split(":"))), t12(*map(int, ch.split(":"))), ""
    return "", "", ""


def concourse_of(floor):
    m = re.match(r"Concourse ([A-FT])\b", floor or "")
    if m:
        return m.group(1)
    if (floor or "").startswith("Domestic Terminal"):
        return "Atrium"
    if "Int'l" in (floor or ""):
        return "F"
    return None


def gate_of(loc, conc):
    loc = re.sub(r"\s+", " ", (loc or "")).strip()
    loc = re.sub(r"Gate ([A-FT]) (\d)", r"Gate \1\2", loc)
    if not loc:
        return f"Concourse {conc}" if conc != "Atrium" else "Atrium"
    if not re.search(r"(?i)gate|concourse|atrium|terminal|arrivals|baggage", loc):
        loc = f"Concourse {conc}, {loc}"
    return loc


def first_sentence(text, name):
    t = re.sub(r"<[^>]+>", " ", re.sub(r"^.*?<br>", "", text or "", count=1))
    t = re.sub(r"\s+", " ", t).strip()
    if not t or key(t) == key(name):
        return ""
    m = re.match(r"(.{20,220}?[.!?])(\s|$)", t)
    return (m.group(1) if m else t[:200].rsplit(" ", 1)[0] + "…").strip()


def derive_cuisine(cats, tags):
    s = (cats + " " + tags).lower()
    for words, c in [(("coffee", "tea"), "Coffee & Bakery"), (("bar",), "Bar & Grill"), (("mexican", "tacos"), "Mexican"),
                     (("asian", "chinese", "japanese", "sushi"), "Asian"), (("pizza", "italian"), "Italian"),
                     (("seafood",), "Seafood"), (("bbq", "barbecue"), "BBQ"), (("dessert", "bakery", "candy"), "Bakery & Desserts"),
                     (("healthy", "salad"), "Healthy")]:
        if any(re.search(rf"\b{w}\b", s) for w in words):
            return c
    return "American"


def derive_features(cats, tags):
    junk = {"bottled drinks", "fountain drinks", "bottled water", "dine", "counter service", "live games", ""}
    vals = [t.strip(" ,") for t in tags.split(",")] + [c.strip() for c in cats.split(",")]
    out = []
    for v in vals:
        if v.lower() not in junk and v not in out:
            out.append(v)
    return ", ".join(out[:3])


def logo_data_uri(url):
    raw = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"}).content
    img = Image.open(io.BytesIO(raw)).convert("RGBA")
    bg = Image.new("RGBA", img.size, (255, 255, 255, 255))
    bg.paste(img, mask=img.split()[3])
    bg = bg.convert("RGB")
    bg.thumbnail((80, 80), Image.LANCZOS)
    buf = io.BytesIO()
    bg.save(buf, format="PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def js_str(v):
    return json.dumps(v, ensure_ascii=False)


def main():
    page = open(PAGE, encoding="utf-8").read()

    # --- current page data
    i = page.index("[", page.index("const RESTAURANTS = "))
    j = page.index("\n]", i) + 2
    body = re.sub(r"([{,])\s*(\w+):\"", r'\1"\2":"', page[i:j])
    current = json.loads(re.sub(r",\s*\]$", "]", body))
    li = page.index("const LOGO_DATA = {")
    lj = page.index("\n}", li) + 2
    logos = dict(re.findall(r'^\s*"((?:[^"\\]|\\.)*)"\s*:\s*"(data:[^"]+)"', page[li:lj], re.M))
    for old, new in NAME_FIXES.items():
        for r in current:
            if r["name"] == old:
                r["name"] = new
        if old in logos:
            moved = logos.pop(old)
            logos.setdefault(new, moved)

    by_loc = collections.defaultdict(list)   # (key, concourse) -> current entries
    by_name = {}
    for r in current:
        by_loc[(key(r["name"]), r["concourse"])].append(r)
        by_name.setdefault(key(r["name"]), r)

    feed = json.load(open(FEED, encoding="utf-8"))
    out, skipped, new_names, logo_urls = [], [], [], {}
    for rec in feed:
        conc = concourse_of(rec.get("floor_name"))
        o, c, htext = hours_for(rec)
        if not conc or (not rec.get("location") and not (o or htext)):
            # Still listed but without details: keep the page's existing entry if there is one.
            cands = by_loc.get((key(rec["name"]), conc)) or []
            if cands:
                kept = cands.pop(0)
                out.append(kept)
                skipped.append(f"{rec['name']} ({rec.get('floor_name')}: no location/hours in feed, kept page entry)")
            else:
                skipped.append(f"{rec['name']} ({rec.get('floor_name')}: no location/hours, likely not open yet)")
            continue
        gate = gate_of(rec.get("location"), conc)
        rec = dict(rec, name=NAME_FIXES.get(rec["name"], rec["name"]))
        k = key(rec["name"])
        cands = by_loc.get((k, conc)) or []
        match = None
        if cands:
            match = max(cands, key=lambda r: difflib.SequenceMatcher(None, r["gate"].lower(), gate.lower()).ratio())
            cands.remove(match)
        base = match or by_name.get(k)
        if base:
            name, cuisine, desc, features = base["name"], base["cuisine"], base["desc"], base["features"]
        else:
            ov = OVERRIDES.get(rec["name"], {})
            name = rec["name"]
            cuisine = ov.get("cuisine") or derive_cuisine(rec.get("categories") or "", rec.get("tags") or "")
            desc = ov.get("desc") or first_sentence(rec.get("description"), name) or f"{name} in Concourse {conc}."
            features = ov.get("features") or derive_features(rec.get("categories") or "", rec.get("tags") or "")
            if name not in new_names:
                new_names.append(name)
        assert cuisine in CUISINES, (name, cuisine)
        if not (o or htext):
            if match and match.get("open"):
                o, c, htext = match["open"], match["close"], match.get("hours", "")
            else:
                htext = "Hours not listed"
        entry = {"name": name, "concourse": conc, "gate": gate, "open": o, "close": c}
        if htext:
            entry["hours"] = htext
        entry.update({"cuisine": cuisine, "desc": desc, "features": features})
        out.append(entry)
        if name not in logos and rec.get("logo"):
            logo_urls.setdefault(name, rec["logo"])

    removed = [r for v in by_loc.values() for r in v]
    out.sort(key=lambda r: (r["name"].lower(), CONCOURSE_ORDER.index(r["concourse"]), r["gate"]))

    # --- logos: keep those still used, add new ones
    names = {r["name"] for r in out}
    for name, url in logo_urls.items():
        try:
            logos[name] = logo_data_uri(url)
        except Exception as e:  # keep going; the card falls back to the cuisine emoji
            print(f"  logo failed for {name}: {e}")
    logos = {n: logos[n] for n in sorted(logos, key=str.lower) if n in names}

    # --- write data blocks
    rows = ",\n".join("  {" + ",".join(f"{k}:{js_str(v)}" for k, v in r.items()) + "}" for r in out)
    logo_js = "const LOGO_DATA = {\n" + ",\n".join(f"  {js_str(n)}:{js_str(u)}" for n, u in logos.items()) + "\n}"
    page = page[:i] + "[\n" + rows + "\n]" + page[j:]
    li = page.index("const LOGO_DATA = {")
    lj = page.index("\n}", li) + 2
    page = page[:li] + logo_js + page[lj:]

    # --- counts in page text
    total = len(out)
    uniq = {c: len({r["name"] for r in out if r["concourse"] == c}) for c in CONCOURSE_ORDER}
    page = re.sub(r"(Browse all |over |With over |browse all |&#x1F37D; )\d+( (Atlanta airport )?[Rr]estaurants)", rf"\g<1>{total}\g<2>", page)
    page = re.sub(r"(<p class=\"section-sub\">)\d+( dining options)", rf"\g<1>{total}\g<2>", page)
    for c in CONCOURSE_ORDER:
        sec = page.index(f'id="concourse-{c.lower()}"')
        end = page.index("</section>", sec)
        chunk = re.sub(r'(<span class="conc-count">)\d+( restaurants?</span>)', rf"\g<1>{uniq[c]}\g<2>", page[sec:end])
        chunk = re.sub(r"\b(\d+)( unique (dining options|restaurants))", rf"{uniq[c]}\g<2>", chunk)
        page = page[:sec] + chunk + page[end:]
    best = max(uniq.values())
    tops = [c for c in CONCOURSE_ORDER if uniq[c] == best]
    tops_txt = tops[0] if len(tops) == 1 else ", ".join(tops[:-1]) + (", and " if len(tops) > 2 else " and ") + tops[-1]
    widest = (f"Concourse {tops_txt} has the widest selection with {best} unique restaurants" if len(tops) == 1
              else f"Concourses {tops_txt} have the widest selection, with {best} unique restaurants each")
    page = re.sub(r"Concourses? [A-FT,\sand]+ ha(s|ve) the widest selection,? with \d+ unique restaurants( each)?", widest, page)
    most = (f"Concourse {tops_txt} has the most dining options at Atlanta Airport, with {best} unique restaurants" if len(tops) == 1
            else f"Concourses {tops_txt} have the most dining options at Atlanta Airport, with {best} unique restaurants each")
    page = re.sub(r"Concourses? [A-FT,\sand]+ ha(s|ve) the most dining options at Atlanta Airport,[^\"]*?(?=\.\")", most, page)

    open(PAGE, "w", encoding="utf-8", newline="\n").write(page)
    print(f"{total} locations, {len(names)} unique restaurants; per concourse: {uniq}")
    print(f"new restaurants ({len(new_names)}): {', '.join(new_names)}")
    print(f"removed locations ({len(removed)}): " + "; ".join(f"{r['name']} [{r['concourse']}] {r['gate']}" for r in removed))
    print(f"skipped from feed ({len(skipped)}): " + "; ".join(skipped))
    print(f"hours not listed: {sum(1 for r in out if r.get('hours') == 'Hours not listed')}; "
          f"varies by day: {sum(1 for r in out if r.get('hours') and r['hours'] != 'Hours not listed')}")
    print(f"logos: {len(logos)} ({len(logo_urls)} new)")


if __name__ == "__main__":
    main()
