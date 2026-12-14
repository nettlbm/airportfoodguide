# Airport Food Guide — Project Context for Claude Code

## What This Site Is
A static, multi-page HTML website that serves as a restaurant directory for major US airports.
Live at: **https://airportfoodguide.com**

There is no framework, no build step, no server, and no database.
Every page is a self-contained `.html` file with embedded CSS, JavaScript, and base64-encoded images.
Hosting: Cloudflare Pages (Direct Upload — see Deployment below).

The airport pages are **generated** by Python scripts from scraped data (see "Page Builder" below);
the HTML files are the output and are committed as-is.

---

## File Structure

```
/
├── index.html                              # Homepage — airport grid, hero section
├── atlanta-airport-restaurants.html        # ATL — 160 locations / 110 restaurants (hand-written prose, data via build_atl_page.py)
├── dallas-airport-restaurants.html         # DFW — 124 / 81   (generated; DFW publishes no hours)
├── los-angeles-airport-restaurants.html    # LAX — 84 / 75    (generated)
├── denver-airport-restaurants.html         # DEN — 121 / 93   (generated; DEN publishes no logos)
├── chicago-airport-restaurants.html        # ORD — 134 / 83   (generated)
├── new-york-airport-restaurants.html       # JFK — 137 / 108  (generated; no logos in JFK's API)
├── miami-airport-restaurants.html          # MIA — 86 / 56    (generated)
├── seattle-airport-restaurants.html        # SEA — 61 / 55    (generated)
├── about.html                              # About Us page
├── shop.html                               # Shop — coming soon
├── sitemap.xml                             # XML sitemap for Google Search Console
├── robots.txt, 404.html                    # written by update_site.py (404.html: real 404s on Cloudflare Pages)
├── favicon.ico, apple-touch-icon.png       # site icons (made once by update_site.py; delete to regenerate)
├── CLAUDE.md                               # This file
├── requirements.txt                        # Python deps for scrapers + builders (site itself has none)
│
├── page-builder/
│   ├── airport_page.py                     # shared page builder (layout, SEO, header/footer, card JS, helpers)
│   └── update_site.py                      # applies shared header/footer/OG to hand-maintained pages, homepage counts, sitemap
└── {code}-dining-scraper/                  # one per airport: {code}_scraper.py, {code}_restaurants.json/.csv,
                                            # build_{code}_page.py (ATL: atl_scraper.py, atl_dine.json, build_atl_page.py)
```

Old crawl4ai scrapers were moved out of the repo to `../airportfoodguide-archive/old-scrapers/` (also in git history).

---

## Refreshing the Site (all airports)

```bash
pip install -r requirements.txt && python -m playwright install chromium   # once
python {code}-dining-scraper/{code}_scraper.py       # refresh an airport's data
python {code}-dining-scraper/build_{code}_page.py    # regenerate its page (add --review to list cuisine guesses)
python page-builder/update_site.py                   # homepage counts, sitemap, shared header/footer on other pages
```

Each build prints counts and any restaurant whose cuisine was **guessed** (not in its `CUISINE` map) —
add those to the airport's `CUISINE` dict. Edit airport wording in its `build_{code}_page.py`, never in the HTML.
ATL is different: `build_atl_page.py` updates only the data/counts inside the hand-written Atlanta page.

---

## Page Builder (`page-builder/airport_page.py`)

Each `build_{code}_page.py` turns scraped JSON into rows, writes the airport-specific prose (intro, local
restaurants, FAQ, map), and calls `build(cfg)`. The shared module provides:
- `<head>` copied from the Atlanta page (CSS, fonts) with title / meta description / canonical / Open Graph replaced
- shared header nav + footer listing every airport in `AIRPORTS` (set `live: False` to hide a guide)
- JSON-LD BreadcrumbList + FAQPage (validated by `json.dumps`, so always valid JSON)
- hero, area nav, SEO intro, "Where to Eat", custom sections, OpenStreetMap embed, filter bar
- one section per terminal/concourse with **pre-rendered cards** (search engines see every restaurant without JS);
  the card script then re-renders them with logos
- "More Airport Restaurant Guides" internal links to every other guide
- helpers: `norm_hours` (one hours style), `Stats` (counts, per-area lists, early/late/24h), `area_desc`,
  `hours_paragraph`, `hours_faq`, `first_sentence`, `fallback_desc`, `guess_cuisine`, `features_from`, `load_logos`
- logos: downloaded, composited on white, 80×80 PNG, cached in `{code}-dining-scraper/logos_cache.json` (git-ignored);
  SVG logos are rasterized with Playwright; downloads are throttled and back off on HTTP 429

Cards show the location (gate) and, when the airport publishes hours, the hours. In a terminal section a card
shows that terminal's location(s); "Hours vary by location" when they differ.

`update_site.py` must run after builds: it rewrites the homepage cards/hero stats from the pages' data, keeps
`sitemap.xml` in sync with `AIRPORTS`, and applies the shared header/footer + OG tags to index/about/shop/Atlanta.
It also writes `404.html` and `robots.txt`, rewrites every canonical/og:url/JSON-LD/sitemap URL to the
final served form (`page_url()`: `https://www.airportfoodguide.com/x`, no `.html`), and adds the icon links.
Without `404.html`, Cloudflare Pages answers every unknown URL (favicon, `/wp-admin`, typos) with the homepage and
status 200 (soft 404s). It also fixed Atlanta's FAQ JSON (`\'` is invalid JSON) — keep FAQ text in JSON-LD free of backslash escapes.

---

## Tech Stack

- **HTML5** — semantic markup, ARIA labels throughout
- **CSS** — custom properties (CSS vars), no framework, all inline in `<style>` tag
- **JavaScript** — vanilla ES6, template literals, no libraries or bundler
- **Fonts** — Google Fonts: Playfair Display, Inter, Space Grotesk
- **Images** — base64-encoded PNGs/JPEGs embedded directly in HTML
- **Schemas** — JSON-LD structured data (BreadcrumbList, FAQPage; homepage WebSite + ItemList)

---

## Design System (CSS Variables)

```css
--sky: #2C2C2C          /* dark charcoal — primary background */
--sky-mid: #3D3D3D
--sky-light: #555555
--runway: #E8E8E8        /* light grey — borders, dividers */
--accent: #E05A2B        /* burnt orange — CTAs, links, highlights */
--accent-light: #F07A50
--cream: #F5F5F0         /* off-white — page background */
--text: #1A1A1A
--text-soft: #6B6B6B
--white: #FFFFFF
--radius: 4px
--card-shadow: 0 4px 24px rgba(0,0,0,0.12)
```

**Typography:**
- Headlines: `Playfair Display` (serif, italic for emphasis)
- UI / labels: `Space Grotesk` (mono-ish, uppercase for badges)
- Body: `Inter`

---

## Restaurant Data Format

Generated pages use:

```javascript
{name:"Restaurant Name", concourse:"B", gate:"Near Gate B12", hours:"Daily 5:00 AM – 9:00 PM",
 cuisine:"Coffee & Bakery", desc:"One sentence from the airport's description.", features:"Grab & Go, Full Bar"}
```
`concourse` is the area key from the builder's `AREAS` list (e.g. `"1"`, `"B"`, `"TWA"`, `"Central"`);
`hours` is `""` when the airport doesn't publish it. The Atlanta page uses `open`/`close` plus an optional `hours`.

**Valid cuisine values** (must match exactly to get the right emoji icon):
`American`, `Fast Food`, `Coffee & Bakery`, `Bar & Grill`, `Asian`, `Mexican`, `Italian`, `Seafood`,
`Healthy`, `Southern`, `BBQ`, `Bakery & Desserts`, `Latin & Caribbean` (Cuban, Caribbean, empanadas; not on ATL)

If a restaurant appears in multiple places, add a **separate entry per location** with the same `name`.
The JS `getUnique()` function deduplicates by name for display cards automatically.
Normalize name variants (e.g. "Starbucks Coffee" → "Starbucks", "Dunkin' Express" → "Dunkin'") with each
builder's `NAME_FIXES` so one restaurant gets one card.

---

## Logo Format

Restaurant logos are stored in a `LOGO_DATA` JavaScript object (`{"Restaurant Name": "data:image/png;base64,..."}`),
80×80, composited onto white (removes transparency / black backgrounds). The builders do this automatically
(`airport_page.to_data_uri`); by hand:

```python
from PIL import Image
import base64, io

img = Image.open('logo.png').convert('RGBA')
bg = Image.new('RGBA', img.size, (255, 255, 255, 255))
bg.paste(img, mask=img.split()[3])
bg = bg.convert('RGB')
bg.thumbnail((80, 80), Image.LANCZOS)
buf = io.BytesIO()
bg.save(buf, format='PNG', optimize=True)
b64 = 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode()
```

---

## ATL Airport — Current Data Summary

- **160 locations, 110 unique restaurants** (refreshed 2026-12-14 from the Wayfinder feed)
- **8 concourses:** Atrium, T, A, B, C, D, E, F
  - Unique per concourse: Atrium 10 | T 17 | A 25 | B 25 | C 25 | D 20 | E 18 | F 9
- "International" is NOT used as a concourse — those restaurants use `"F"` instead
- Restaurants are sorted **alphabetically by name** within the RESTAURANTS array
- Optional `hours` field: display text used instead of `open`–`close` when hours vary by day
  or are unknown ("Hours not listed"); `renderCard()` shows `r.hours || open – close`

**Refreshing ATL:** `python atl-dining-scraper/atl_scraper.py` then
`python atl-dining-scraper/build_atl_page.py`, then `python page-builder/update_site.py`. The build script keeps
hand-written cuisine/desc/features for known restaurants, adds new ones (see `OVERRIDES` in the script) with logos,
drops closed ones, and recomputes counts. It prints what changed — then review prose that names specific
restaurants (SEO intro, "Local Atlanta Restaurants", FAQ JSON-LD, concourse descriptions) by hand.
The Atlanta page ranks well on Google: change its wording only deliberately.

**Notable local ATL spots:** One Flew South (E), Paschal's (B), Chicken + Beer (D),
Atlanta Stillhouse (T), Old Fourth Distillery (D, E), Terrapin Taphouse (D)

---

## Adding a New Airport

1. Write `{code}-dining-scraper/{code}_scraper.py` (see "Scrapers" below) → `{code}_restaurants.json`.
2. Copy the closest `build_{code}_page.py` (e.g. ORD for a terminal-based airport, DEN for concourses) and
   adapt `AREAS`, `NAME_FIXES`/`EXCLUDE`, `CUISINE`, `LOCAL`, the prose, FAQ and map coordinates.
   Only state facts you can verify (airport layout, local restaurants); text that names restaurants is
   generated from the data so it stays correct on refresh.
3. Add the airport to `AIRPORTS` in `page-builder/airport_page.py` (code, city, page `{city}-airport-restaurants.html`).
4. Add its card to `index.html` (copy an existing `airport-card`, set the aria-label to "{City} Airport Restaurants").
5. Run the build, then `python page-builder/update_site.py` (nav/footer on every page, homepage count, sitemap).
6. Rebuild the other generated pages so their header/footer/"More guides" links include it.
7. Re-submit the sitemap in Google Search Console.

---

## SEO Requirements for Every Airport Page

Every live airport page has (the builder enforces most of these):

- [ ] Unique `<title>`: `{City} Airport Restaurants – Complete Guide to Dining at {CODE} | Airport Food Guide`
- [ ] Unique `<meta name="description">` under 160 characters (asserted by the builder)
- [ ] `<link rel="canonical">` pointing to the page's full URL, plus Open Graph / Twitter tags
- [ ] `<h1>` containing "{City} Airport Restaurants"
- [ ] Breadcrumb nav: Home → {City} Airport Restaurants
- [ ] 300+ words of descriptive body content naturally using target keywords ("{City} airport restaurants",
      "food in {City} Airport", "{CODE} restaurant hours")
- [ ] H2 sections: "Where to Eat in {City} Airport", local restaurant callouts, hours, map, one per terminal
- [ ] JSON-LD BreadcrumbList + FAQPage (minimum 4 questions; builders add early/late hours questions)
- [ ] Internal links to every other airport page ("More Airport Restaurant Guides", header, footer)
- [ ] Alt text on all images: "{Restaurant Name} at {City} Airport"
- [ ] Restaurant cards present in the HTML (pre-rendered), not only via JavaScript

---

## Common Cuisines and Their Emoji Entities

These are the values used in `CUISINE_ICONS` — use HTML entities to avoid encoding issues:

```javascript
"American":          "&#x1F354;"   // 🍔
"Fast Food":         "&#x1F35F;"   // 🍟
"Coffee & Bakery":   "&#x2615;"    // ☕
"Bar & Grill":       "&#x1F37A;"   // 🍺
"Asian":             "&#x1F35C;"   // 🍜
"Mexican":           "&#x1F32E;"   // 🌮
"Italian":           "&#x1F355;"   // 🍕
"Seafood":           "&#x1F99E;"   // 🦞
"Healthy":           "&#x1F957;"   // 🥗
"Southern":          "&#x1F357;"   // 🍗
"BBQ":               "&#x1F969;"   // 🥩
"Bakery & Desserts": "&#x1F9C1;"   // 🧁
"Latin & Caribbean": "&#x1F334;"   // 🌴
"default":           "&#x1F37D;"   // 🍽️
```

**Important:** Always use HTML entities for emoji in JavaScript strings.
Never use raw emoji or `\uXXXX` surrogate-pair escapes — they cause encoding errors
when writing UTF-8 files from Python.

---

## Known Gotchas

1. **Surrogate pair encoding** — emoji written as `🍔` in Python strings
   will cause `UnicodeEncodeError` when writing files. Always use `&#xXXXX;` HTML entities.
2. **Trailing commas in RESTAURANTS array** (hand edits on the Atlanta page) — every entry needs a trailing
   comma except the very last one.
3. **Logo black backgrounds** — always composite onto white before embedding (builders do this).
4. **Google Maps embeds are blocked** in local/standalone HTML files. Use OpenStreetMap embeds.
5. **File size** — pages with logos are ~0.6–1.3 MB; without logos ~0.4 MB. Acceptable on a CDN.
6. **Windows console** — scripts call `sys.stdout.reconfigure(encoding="utf-8")`; run Python with `-I`.
7. **Header width** — 8 airport links + Shop fit down to the 768px mobile breakpoint thanks to the
   `nav-fit` style that `update_site.py` adds. Adding more airports may need a dropdown.

---

## Scrapers — Data Collection Pipeline

**Approach (decided Dec 2026): find the data feed the airport's own site uses and query it directly.**
Open the dining page in a browser (or Playwright) and watch the network tab for JSON responses. Most airport sites
load listings from an API or a map vendor feed (LocusLabs, Wayfinder, GraphQL, Servy, WordPress). Where the site
blocks plain HTTP clients (DEN, LAX), load it in headless Playwright and read the same data from the page.

Rules for scraped data: only use what the airport's official site shows; leave a field blank if it isn't
published (never fill hours from third-party sites). One row per physical location. Exclude shops, vending
machines, lounges (inside airline clubs, gaming lounges, pools) and services. Don't work around bot protection
beyond loading the page normally; don't save personal contact data.

| Code | Source | Method | Data |
|------|--------|--------|------|
| ATL | Wayfinder map API | requests | 163 rows, hours |
| DFW | LocusLabs (`A1GKNNFXZEQW1J`) | requests | 125 rows, **no hours published** |
| LAX | flylax.com `drupalSettings.tenants` | Playwright (403 to plain clients) | 84 rows, hours |
| DEN | flydenver.com dine list + detail pages | Playwright (403 to plain clients) | 123 rows, hours, **no logos** |
| ORD | LocusLabs (`A1UY6J33FTHAJ8`) | requests | 134 rows, hours |
| JFK | jfkairport.com GraphQL (lz-string bodies) | requests | 142 rows, hours, **no logos** |
| MIA | Servy API (shopmiamiairport.com) | requests | 96 rows, hours |
| SEA | exploresea.org pages | requests | 62 rows, hours, SVG logos |

### Per-Airport Notes

#### ATL (`atl-dining-scraper/`)
Wayfinder feed. Structured hours "00:00–00:00" with no text mean unknown, not 24 hours; the text hours win
over the structured hours (which sometimes have typos).

#### DFW (`dfw-dining-scraper/`)
LocusLabs: `dfw_scraper.py` reads the account index (`a.locuslabs.com/accounts/A1GKNNFXZEQW1J/v5.json`) to find
the current `pois-3.0-dfw.json`, keeps `eat`, `eat.coffee`, `eat.bar` (skips `eat.vending` and anything inside
the Admirals Club). Terminal from `floorId`; gate from `nearbyLandmark`. **DFW publishes no opening hours**, so
cards show the gate. `build_dfw_page.py`: `NAME_FIXES` merges "Hickory" into "Hickory by Kent Rathbun"; `EXCLUDE`
drops Ciao & Go (convenience store). Feed error: Maggiano's carries Chick-fil-A's keywords (overridden in `FEATURES`).

#### LAX (`lax-dining-scraper/`)
flylax.com is behind Cloudflare. The dining list page (loads fine in headless Chromium) embeds every tenant in
`drupalSettings.tenants` (name, terminal, location, `Hours`, description, logo URL, categories). Dining category
is `FOOD AND BEVERAGE FACILITIES`; 7-Eleven is excluded. Detail pages are *not* fetched (Cloudflare challenges
them). Logos come from `media.flylax.com`, which rate-limits: the scraper captures them as the page loads them,
saves `lax_logos_raw.json`, and skips ones it already has, so a second run fills any gaps.
Terminal key `B` = Tom Bradley International (TBIT). LAX has no Terminal 5 restaurants listed.

#### DEN (`den-dining-scraper/`)
flydenver.com returns 403 to plain clients; Playwright loads `/dine-shop-relax/dine/`. Cards:
`.post-card` with `h2` name, `.cardBasicCat` area ("A Gates"…), `.cardBasicInfo` hours + location. Descriptions
from each detail page (`.concessionsHero .right p`). No logos published. Names carry location suffixes
("Peet's Coffee – B Gates", "– REDUCED HOURS") which `build_den_page.py` strips; it drops the robotic vending
kiosk and anything "Temporarily Closed". Areas: Concourses A/B/C (DEN signs them "A Gates"…), Jeppesen
Terminal, Hotel & Transit Center, Cell Phone Lot.

#### ORD (`ord-dining-scraper/`)
LocusLabs account `A1UY6J33FTHAJ8`; keeps `eat`/`eat.coffee`/`eat.bar`; skips non-terminal floors (Hilton).
`operationHours` are OSM-style ("Mo-Su 06:00-21:00"), converted by `hours_text()`. Data error: one Dunkin'
listed "12:00 PM - 12:00 PM" — shown as not listed (`BAD_HOURS`).

#### JFK (`jfk-dining-scraper/`)
Next.js site backed by `https://www.jfkairport.com/api/graphql`. Request bodies are a JSON string of the
lz-string-compressed (`compressToEncodedURIComponent`) GraphQL payload — `lzs.py` implements it. `GetDinePOIs`
lists everything (pageSize max 500); `GetPOIDetails` per POI gives `formattedHours`, links, keywords. Keeps `eat`,
`eat.bar`, `eat.coffee`. `terminal` can be `TWA Hotel` or `Jamaica Station (AirTrain)`. The builder excludes the
generic "Food Hall" entries, the TWA pool bar and GameWay gaming lounges. Data quirk: one Dunkin' (T4) is listed
as "Daily: 12:00 AM - 12:00 PM", probably meaning 24 hours (shown as published).

#### MIA (`mia-dining-scraper/`)
Servy API: `gw.poweredbyservy.com/pax2/v2/api/products/displayCollection?collectionId=akjdka434qd3ersMIAdirectory…`
— needs `Origin`/`Referer` of shopmiamiairport.com or it returns nothing. **The API also returns staff contact
details (names, emails, phones); the scraper never reads or saves them.** Location is terminal-level only
(North = Concourse D, Central = E–G, South = H–J) plus pre/post security; a gate is added when the description
names one. The directory lists some outlets twice (identical rows are dropped) and has name variants
("FARM2AIR MARKET", "Sergio's GO", "Dunkin' (Open 24 Hours)") merged by `NAME_FIXES`. Carlo's Bake Shop vending
machines and the TGI Friday's smoking patio are excluded.

#### SEA (`sea-dining-scraper/`)
WordPress site; restaurants are not in its REST API, so `sea_scraper.py` parses the listing page
(`div.single-tile[data-concept-name]`) then each `/concept/[slug]/` page for hours (`table.hours-table`),
description and logo. Concourse comes from the tile's `gate-x` CSS class. Logos are SVG (rasterized by the
builder); the site rate-limits (HTTP 429), which the builder's fetch handles. Sky Gamerz (gaming lounge) is
excluded. Areas: Central Terminal, Concourses A–D, North/South Satellites, Ticketing, Baggage Claim.

---

## Deployment

- **Host:** Cloudflare Pages
- **Deploy method:** Direct Upload (the Cloudflare Pages project is NOT connected to Git; pushing to
  GitHub does not deploy). Upload the site files — every `*.html` in the repo root (including `404.html`) plus `sitemap.xml`,
  `robots.txt`, `favicon.ico` and `apple-touch-icon.png` —
  not the scraper or page-builder folders.
  To get auto-deploy on push, create a new Git-connected Pages project from
  `github.com/nettlbm/airportfoodguide` and move the custom domain to it (planned: first move the site
  files into `public/` and use that as the output directory).
- **Domain:** airportfoodguide.com. Live behaviour (checked 2026-12-14): `https://airportfoodguide.com/x.html`
  → 301 → `https://www.airportfoodguide.com/x.html` → 308 (Cloudflare Pages) → `https://www.airportfoodguide.com/x`.
  Since 2026-12-14 canonical tags, og:url, JSON-LD and the sitemap use the final URL
  (`https://www.airportfoodguide.com/x`); Search Console already treated it as canonical. Internal links stay
  relative `x.html` so the local preview works (Pages 308-redirects them).
- **Sitemap:** https://airportfoodguide.com/sitemap.xml (submitted to Google Search Console)
- **No build step required** — upload files as-is
