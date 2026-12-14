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
from airport_page import AIRPORTS, ROOT, SITE, add_icons, og_tags, other_guides_html, page_url, replace_chrome  # noqa: E402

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


OLD_URL = re.compile(r"https://(?:www\.)?airportfoodguide\.com/([\w-]*?)(?:\.html)?(?=[\"<])")


def fix_urls(s):
    """Canonical, og:url, JSON-LD and sitemap URLs use the final served form (www, no .html)."""
    return OLD_URL.sub(lambda m: page_url(m.group(1) + ".html") if m.group(1) else f"{SITE}/", s)


def finish(s):
    return add_icons(add_nav_fit(add_og(fix_urls(replace_chrome(s)))))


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
    write(name, finish(s))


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
                                   "url": page_url(a["page"])} for i, a in enumerate(x for x in AIRPORTS if x["live"])]}
    ld = ('<script type="application/ld+json">' + json.dumps(site, indent=2, ensure_ascii=False) + "</script>\n"
          '<script type="application/ld+json">' + json.dumps(guides, indent=2) + "</script>")
    i = s.index('<script type="application/ld+json">')
    j = s.index("<section", i)
    s = s[:i] + ld + "\n" + s[j:]
    write("index.html", finish(s))
    return grand, len(cuisines)


def update_sitemap():
    s = fix_urls(read("sitemap.xml"))
    for a in AIRPORTS:
        if not a["live"]:
            continue
        loc = page_url(a["page"])
        entry = (f"  <url>\n    <loc>{loc}</loc>\n    <lastmod>{TODAY}</lastmod>\n    <changefreq>weekly</changefreq>\n"
                 f"    <priority>0.9</priority>\n  </url>\n")
        m = re.search(r"  <url>\n    <loc>" + re.escape(loc) + r"</loc>.*?</url>\n", s, re.S)
        if m:
            s = s.replace(m.group(0), entry)
        else:
            s = s.replace("  <!-- Supporting Pages -->", entry + "\n  <!-- Supporting Pages -->")
    s = re.sub(r"(<loc>" + re.escape(SITE) + r"/</loc>\n    <lastmod>)[^<]*", rf"\g<1>{TODAY}", s)
    write("sitemap.xml", s)


COVERAGE = """<div id="coverage">
        <h2 style="font-family:'Playfair Display',serif;font-size:22px;color:var(--text);margin-bottom:12px;">Airports We Cover</h2>
        <p>Airport Food Guide covers {n} of the busiest airports in the US, with {total:,} restaurant locations listed by terminal and concourse: {links}. Each guide is built from the airport&rsquo;s own published dining information and refreshed regularly. We&rsquo;re adding more airports, with the goal of being the most complete and up-to-date airport dining resource in the country.</p>
      </div>"""


def update_about(counts):
    """The About page's coverage paragraph lists every live guide (generated so it never goes stale)."""
    live = [a for a in AIRPORTS if a["live"]]
    links = [f'<a href="{a["page"]}" style="color:var(--accent)">{a["city"]} ({a["code"]})</a>' for a in live]
    links = ", ".join(links[:-1]) + ", and " + links[-1]
    block = COVERAGE.format(n=len(live), total=sum(c[0] for c in counts.values()), links=links)
    s = read("about.html")
    s = re.sub(r"<div(?: id=\"coverage\")?>\s*<h2[^>]*>(?:What’s Coming|Airports We Cover)</h2>.*?</div>",
               lambda m: block, s, count=1, flags=re.S)
    return s


NOT_FOUND = """<main>
  <div style="max-width:720px;margin:48px auto;padding:0 24px;font-size:16px;line-height:1.8;color:var(--text-soft);">
    <p>The page you were looking for doesn&rsquo;t exist or has moved. Pick an airport to see every restaurant by terminal,
    with hours and gate locations:</p>
    <ul style="margin:20px 0 0 20px;">
{links}
    </ul>
    <p style="margin-top:24px;"><a href="/" style="color:var(--accent)">Back to the Airport Food Guide homepage</a></p>
  </div>
</main>"""


def write_404():
    """Cloudflare Pages serves 404.html with status 404; without it every unknown URL returns the homepage (200)."""
    s = read("about.html")
    s = re.sub(r"<title>.*?</title>", "<title>Page Not Found | Airport Food Guide</title>", s, count=1, flags=re.S)
    s = re.sub(r'<meta name="description" content="[^"]*">', '<meta name="robots" content="noindex">', s, count=1)
    s = re.sub(r'<link rel="canonical"[^>]*>\n|<meta property="og:[^>]*>\n|<meta name="twitter:[^>]*>\n', "", s)
    # unknown URLs can be nested (/a/b), so every relative link and asset must be root-relative
    s = re.sub(r'(href|src)="(?!https?:|/|#|data:)([^"]*)"', r'\1="/\2"', s)
    s = s.replace("window.location='", "window.location='/")
    s = re.sub(r'<span>About Us</span>', "<span>Page Not Found</span>", s, count=1)
    s = re.sub(r'<h1 class="detail-name">.*?</h1>', '<h1 class="detail-name">Page Not Found</h1>', s, count=1, flags=re.S)
    s = re.sub(r'<p class="detail-desc">.*?</p>', '<p class="detail-desc">Sorry, we couldn&rsquo;t find that page.</p>', s, count=1, flags=re.S)
    links = "\n".join(f'      <li><a href="/{a["page"][:-5]}" style="color:var(--accent)">{a["city"]} Airport Restaurants ({a["code"]})</a></li>'
                      for a in AIRPORTS if a["live"])
    i, j = s.index("<main>"), s.index("</main>") + len("</main>")
    write("404.html", s[:i] + NOT_FOUND.format(links=links) + s[j:])


def make_icons():
    """favicon.ico + apple-touch-icon.png: the site's white plane on the accent orange. Made once."""
    if os.path.exists(path("favicon.ico")) and os.path.exists(path("apple-touch-icon.png")):
        return
    from PIL import Image, ImageDraw, ImageFont
    size = 512
    img = Image.new("RGB", (size, size), (0xE0, 0x5A, 0x2B))
    d = ImageDraw.Draw(img)
    for font in ("seguisym.ttf", "DejaVuSans.ttf"):
        try:
            f = ImageFont.truetype(font, 340)
            break
        except OSError:
            f = None
    glyph = "\u2708" if f else "A"
    f = f or ImageFont.load_default()
    box = d.textbbox((0, 0), glyph, font=f)
    d.text(((size - box[2] - box[0]) / 2, (size - box[3] - box[1]) / 2), glyph, font=f, fill="white")
    img.resize((180, 180), Image.LANCZOS).save(path("apple-touch-icon.png"), optimize=True)
    img.save(path("favicon.ico"), sizes=[(16, 16), (32, 32), (48, 48)])


def main():
    counts = {a["page"]: restaurant_rows(a["page"]) for a in AIRPORTS if a["live"] and os.path.exists(path(a["page"]))}
    fix_atlanta()
    write("about.html", finish(update_about(counts)))
    write("shop.html", finish(read("shop.html")))
    write_404()
    write("robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n")
    make_icons()
    grand, n_cuisines = update_index(counts)
    update_sitemap()
    for page, (n, u, _) in counts.items():
        print(f"{page}: {n} locations, {u} restaurants")
    print(f"homepage: {grand} restaurants listed, {n_cuisines} cuisine types")


if __name__ == "__main__":
    main()
