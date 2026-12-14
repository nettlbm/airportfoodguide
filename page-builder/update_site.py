"""Bring the hand-maintained pages in line with the generated airport pages. Safe to re-run.

    python page-builder/update_site.py

- index.html, about.html, shop.html, atlanta-airport-restaurants.html: shared header + footer (links to
  every live airport guide) and Open Graph / Twitter tags.
- atlanta-airport-restaurants.html: fixes invalid JSON in the FAQ schema (\\' is not valid JSON) and adds
  the "More Airport Restaurant Guides" links. Its own content is otherwise left alone (it ranks well).
- index.html: airport cards link to live guides with current restaurant counts; hero stats; schema.
- sitemap.xml: one entry per live airport guide.
Run it after any build_*_page.py so counts stay current. The generated pages copy the Atlanta page's
<head>, so changes made here to Atlanta's head reach them on their next build.
"""
import datetime, html, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from airport_page import AIRPORTS, ROOT, SITE, og_tags, other_guides_html, replace_chrome  # noqa: E402

TODAY = datetime.date.today().isoformat()


def path(name):
    return os.path.join(ROOT, name)


def read(name):
    return open(path(name), encoding="utf-8").read()


def write(name, s):
    open(path(name), "w", encoding="utf-8", newline="\n").write(s)


NAV_FIT = ('<style id="nav-fit">@media (max-width: 1000px) { .header-nav .nav-btn { padding-left: 8px; padding-right: 8px; } }'
           '</style>')


def add_nav_fit(s):
    """Eight airport links plus Shop must fit the header down to the 768px mobile breakpoint."""
    return s if 'id="nav-fit"' in s else s.replace("</head>", NAV_FIT + "\n</head>", 1)


def add_og(s):
    s = re.sub(r'<meta property="og:[^>]*>\n|<meta name="twitter:[^>]*>\n', "", s)
    title = html.unescape(re.search(r"<title>(.*?)</title>", s, re.S).group(1))
    desc = html.unescape(re.search(r'<meta name="description" content="([^"]*)"', s).group(1))
    m = re.search(r'<link rel="canonical" href="([^"]*)">', s)
    return s.replace(m.group(0), m.group(0) + "\n" + og_tags(title, desc, m.group(1)).rstrip("\n"), 1)


def restaurant_rows(page):
    s = read(page)
    i = s.index("const RESTAURANTS = [")
    block = s[i:s.index("\n]", i)]
    rows = re.findall(r"\{\s*name:\s*\"((?:[^\"\\]|\\.)*)\"", block)
    cuisines = set(re.findall(r"cuisine:\s*\"([^\"]+)\"", block))
    return len(rows), len(set(rows)), cuisines


def fix_atlanta():
    name = "atlanta-airport-restaurants.html"
    s = read(name)

    def fix_ld(m):
        body = m.group(1).replace("\\'", "'")
        json.loads(body)                      # must be valid now
        return m.group(0).replace(m.group(1), body)
    s = re.sub(r'<script type="application/ld\+json">(.*?)</script>', fix_ld, s, flags=re.S)
    if "More Airport Restaurant Guides" not in s:
        s = s.replace("</main>", other_guides_html("ATL") + "</main>", 1)
    else:
        s = re.sub(r'\n  <div class="seo-section"[^>]*>\n    <h2 class="seo-section-title">More Airport Restaurant Guides</h2>.*?</div>\n',
                   lambda m: other_guides_html("ATL"), s, count=1, flags=re.S)
    write(name, add_nav_fit(add_og(replace_chrome(s))))


def update_index(counts):
    s = read("index.html")
    for a in AIRPORTS:
        if not a["live"] or a["page"] not in counts:
            continue
        total = counts[a["page"]][0]
        m = re.search(r'  <article class="airport-card"[^>]*\n[^\n]*\n\s*aria-label="' + re.escape(a["city"]) +
                      r' Airport Restaurants">.*?</article>', s, re.S)
        if not m:
            print("no homepage card for", a["code"])
            continue
        card = m.group(0)
        new = re.sub(r"window\.location='[^']*'", f"window.location='{a['page']}'", card)
        new = re.sub(r'<a href="[^"]*" style="color:inherit', f'<a href="{a["page"]}" style="color:inherit', new)
        new = re.sub(r'(<div class="airport-code">\w+</div>)\s*(?:<div class="airport-code-badge">LIVE DATA</div>)?\s*</div>',
                     r'\1\n      <div class="airport-code-badge">LIVE DATA</div>\n    </div>', new, count=1)
        new = re.sub(r'\s*<span>&#x1F37D; \d+ restaurants</span>', "", new)
        new = re.sub(r'(<span>&#x1F3D9; [^<]*</span>)\s*\n\s*(</div>)',
                     rf'\1\n        <span>&#x1F37D; {total} restaurants</span>\n      \2', new)
        new = new.replace('<div class="coming-soon-badge">Coming Soon</div>',
                          '<div class="airport-code-badge" style="background:var(--accent);color:white;margin-top:8px">LIVE DATA</div>')
        s = s.replace(card, new)
    grand = sum(c[0] for c in counts.values())
    cuisines = set().union(*(c[2] for c in counts.values()))
    s = re.sub(r'<div class="hero-stat"><strong>\d+</strong>Restaurants Listed</div>',
               f'<div class="hero-stat"><strong>{grand:,}</strong>Restaurants Listed</div>', s)
    s = re.sub(r'<div class="hero-stat"><strong>\d+</strong>Major Airports</div>',
               f'<div class="hero-stat"><strong>{sum(1 for a in AIRPORTS if a["live"])}</strong>Major Airports</div>', s)
    s = re.sub(r'<div class="hero-stat"><strong>\d+</strong>Cuisine Types</div>',
               f'<div class="hero-stat"><strong>{len(cuisines)}</strong>Cuisine Types</div>', s)
    site = {"@context": "https://schema.org", "@type": "WebSite", "name": "Airport Food Guide", "url": f"{SITE}/",
            "description": "Find exactly what restaurants are available at the major US airports — browse by terminal, "
                           "concourse, cuisine type, and hours."}
    guides = {"@context": "https://schema.org", "@type": "ItemList", "name": "Airport restaurant guides",
              "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": f"{a['city']} Airport Restaurants ({a['code']})",
                                   "url": f"{SITE}/{a['page']}"} for i, a in enumerate(x for x in AIRPORTS if x["live"])]}
    ld = ('<script type="application/ld+json">' + json.dumps(site, indent=2, ensure_ascii=False) + "</script>\n"
          '<script type="application/ld+json">' + json.dumps(guides, indent=2) + "</script>")
    i = s.index('<script type="application/ld+json">')
    j = s.index("<section", i)
    s = s[:i] + ld + "\n" + s[j:]
    write("index.html", add_nav_fit(add_og(replace_chrome(s))))
    return grand, len(cuisines)


def update_sitemap():
    s = read("sitemap.xml")
    for a in AIRPORTS:
        if not a["live"]:
            continue
        loc = f"{SITE}/{a['page']}"
        entry = (f"  <url>\n    <loc>{loc}</loc>\n    <lastmod>{TODAY}</lastmod>\n    <changefreq>weekly</changefreq>\n"
                 f"    <priority>0.9</priority>\n  </url>\n")
        m = re.search(r"  <url>\n    <loc>" + re.escape(loc) + r"</loc>.*?</url>\n", s, re.S)
        if m:
            s = s.replace(m.group(0), entry)
        else:
            s = s.replace("  <!-- Supporting Pages -->", entry + "\n  <!-- Supporting Pages -->")
    s = re.sub(r"(<loc>https://airportfoodguide.com/</loc>\n    <lastmod>)[^<]*", rf"\g<1>{TODAY}", s)
    write("sitemap.xml", s)


def main():
    counts = {a["page"]: restaurant_rows(a["page"]) for a in AIRPORTS if a["live"] and os.path.exists(path(a["page"]))}
    fix_atlanta()
    for name in ("about.html", "shop.html"):
        write(name, add_nav_fit(add_og(replace_chrome(read(name)))))
    grand, n_cuisines = update_index(counts)
    update_sitemap()
    for page, (n, u, _) in counts.items():
        print(f"{page}: {n} locations, {u} restaurants")
    print(f"homepage: {grand} restaurants listed, {n_cuisines} cuisine types")


if __name__ == "__main__":
    main()
