# Airport Food Guide — Project Context for Claude Code

## What This Site Is
A static, multi-page HTML website that serves as a restaurant directory for major US airports.
Live at: **https://airportfoodguide.com**

There is no framework, no build step, no server, and no database.
Every page is a self-contained `.html` file with embedded CSS, JavaScript, and base64-encoded images.
Hosting: Cloudflare Pages (Direct Upload — see Deployment below).

---

## File Structure

```
/
├── index.html                          # Homepage — airport grid, hero section
├── atlanta-airport-restaurants.html    # ATL — LIVE, 160 locations / 110 restaurants
├── dallas-airport-restaurants.html     # DFW — LIVE, 124 locations / 81 restaurants (generated)
├── about.html                          # About Us page
├── shop.html                           # Shop — coming soon
├── sitemap.xml                         # XML sitemap for Google Search Console
├── CLAUDE.md                           # This file
├── requirements.txt                    # Python deps for the scrapers (site itself has none)
│
├── atl-dining-scraper/                 # ATL — Wayfinder API scraper (source of the live ATL data)
├── lax-dining-scraper/                 # LAX — data complete (crawl4ai)
├── mia-dining-scraper/                 # MIA — data complete (27 restaurants, has hours; crawl4ai)
├── den-dining-scraper/                 # DEN — scraped (113 restaurants, needs hours + page; crawl4ai)
├── sea-dining-scraper/                 # SEA — data complete (62 restaurants, has hours)
├── dfw-dining-scraper/                 # DFW — scraper + page builder (DFW publishes no hours)
├── jfk-dining-scraper/                 # JFK — data complete (142 locations, has hours)
└── ord-dining-scraper/                 # ORD — crawl4ai scripts, not yet run
```

`*_raw.html` page dumps are git-ignored; regenerate them with the dump scripts.

When new airports are added, follow the naming pattern:
`{city}-airport-restaurants.html`
Examples: `chicago-airport-restaurants.html`, `los-angeles-airport-restaurants.html`

---

## Tech Stack

- **HTML5** — semantic markup, ARIA labels throughout
- **CSS** — custom properties (CSS vars), no framework, all inline in `<style>` tag
- **JavaScript** — vanilla ES6, template literals, no libraries or bundler
- **Fonts** — Google Fonts: Playfair Display, Inter, Space Grotesk
- **Images** — base64-encoded PNGs/JPEGs embedded directly in HTML
- **Schemas** — JSON-LD structured data (BreadcrumbList, FAQPage, FoodEstablishment)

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

Each restaurant entry in the `RESTAURANTS` array follows this exact structure:

```javascript
{
  name: "Restaurant Name",       // string — must be unique per location
  concourse: "A",                // string — concourse letter or "Atrium"
  gate: "Near Gate A10",         // string — descriptive gate location
  open: "6:00 AM",               // string — opening time
  close: "10:00 PM",             // string — closing time
  cuisine: "American",           // string — must match a CUISINE_ICONS key (see below)
  desc: "Short description.",    // string — 1-2 sentences, ~15-25 words
  features: "WiFi, Full Bar"     // string — comma-separated feature tags
}
```

**Valid cuisine values** (must match exactly to get the right emoji icon):
`American`, `Fast Food`, `Coffee & Bakery`, `Bar & Grill`, `Asian`, `Mexican`,
`Italian`, `Seafood`, `Healthy`, `Southern`, `BBQ`, `Bakery & Desserts`

If a restaurant appears in multiple concourses, add a **separate entry per location**
with the same `name` but different `concourse` and `gate` values.
The JS `getUnique()` function deduplicates by name for display cards automatically.

---

## Logo Format

Restaurant logos are stored in a `LOGO_DATA` JavaScript object:

```javascript
const LOGO_DATA = {
  "Restaurant Name": "data:image/png;base64,iVBORw0KGgo...",
  ...
};
```

**Requirements before embedding:**
- Resize/thumbnail to **80×80px** using Pillow (`img.thumbnail((80,80), Image.LANCZOS)`)
- Convert to `RGBA`, composite onto a **white background**, then save as PNG
- This avoids transparency issues and removes dark/black backgrounds from logos
- Compress with `optimize=True`

**Python snippet for processing a logo:**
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
`python atl-dining-scraper/build_atl_page.py`. The build script keeps hand-written cuisine/desc/features
for known restaurants, adds new ones (see `OVERRIDES` in the script) with logos, drops closed ones,
and recomputes counts. It prints what changed — then review prose that names specific restaurants
(SEO intro, "Local Atlanta Restaurants", FAQ JSON-LD, concourse descriptions) by hand.

**Notable local ATL spots:** One Flew South (E), Paschal's (B), Chicken + Beer (D),
Atlanta Stillhouse (T), Old Fourth Distillery (D, E), Terrapin Taphouse (D)

---

## Adding a New Airport — Step-by-Step

### 1. Create the HTML page

Preferred: write a `{code}-dining-scraper/build_{code}_page.py` modeled on
`dfw-dining-scraper/build_dfw_page.py`. It takes the Atlanta page as the design/code template
(CSS, header, footer, filter + card JS), injects the airport's RESTAURANTS / LOGO_DATA, and generates
the SEO text from the data, so counts and names stay correct on every refresh.
For a coming-soon page, copy an existing placeholder by hand.

Rename to: `{city}-airport-restaurants.html`

Update at minimum:
- `<title>` tag
- `<meta name="description">` 
- `<link rel="canonical">`
- `<h1>` in the detail-hero
- Breadcrumb text
- All JSON-LD schema blocks (BreadcrumbList, FAQPage)
- The SEO intro paragraphs (300+ words, naturally using "{City} airport restaurants" keywords)
- Per-concourse sections and restaurant data

### 2. Update index.html

Add the new airport to the `AIRPORTS` array and airport card grid.
Set `live: true` once data is ready, `live: false` for coming-soon.

### 3. Update all footer nav blocks

Every page has a shared footer with the airports list. Add the new page link to
the footer in **all existing HTML files**.

### 4. Update the header nav

The header `<nav>` shows key airport links. Add the new airport to the nav in all files.

### 5. Update sitemap.xml

Add a new `<url>` block:
```xml
<url>
  <loc>https://airportfoodguide.com/{city}-airport-restaurants.html</loc>
  <lastmod>YYYY-MM-DD</lastmod>
  <changefreq>weekly</changefreq>
  <priority>0.9</priority>
</url>
```

### 6. Re-submit sitemap in Google Search Console

---

## SEO Requirements for Every Airport Page

Every live airport page must have:

- [ ] Unique `<title>`: `{City} Airport Restaurants – Complete Guide to Dining at {CODE} | Airport Food Guide`
- [ ] Unique `<meta name="description">` under 160 characters
- [ ] `<link rel="canonical">` pointing to the page's full URL
- [ ] `<h1>` containing "{City} Airport Restaurants"
- [ ] Breadcrumb nav: Home → {City} Airport Restaurants
- [ ] 300+ words of descriptive body content naturally using target keywords
- [ ] H2 sections: "Where to Eat in {City} Airport", local restaurant callouts, concourse overview
- [ ] JSON-LD BreadcrumbList schema
- [ ] JSON-LD FAQPage schema (minimum 4 questions about the airport's dining)
- [ ] Internal links to at least one other airport page
- [ ] Alt text on all images: "{Restaurant Name} at {City} Airport"

---

## Common Cuisines and Their Emoji Entities

These are the values used in `CUISINE_ICONS` — use HTML entities to avoid encoding issues:

```javascript
"American":         "&#x1F354;"   // 🍔
"Fast Food":        "&#x1F35F;"   // 🍟
"Coffee & Bakery":  "☕"
"Bar & Grill":      "&#x1F37A;"   // 🍺
"Asian":            "&#x1F35C;"   // 🍜
"Mexican":          "&#x1F32E;"   // 🌮
"Italian":          "&#x1F355;"   // 🍕
"Seafood":          "&#x1F99E;"   // 🦞
"Healthy":          "&#x1F957;"   // 🥗
"Southern":         "&#x1F357;"   // 🍗
"BBQ":              "&#x1F969;"   // 🥩
"Bakery & Desserts":"&#x1F9C1;"   // 🧁
"default":          "&#x1F37D;"   // 🍽️
```

**Important:** Always use HTML entities for emoji in JavaScript strings.
Never use raw emoji or `\uXXXX` surrogate-pair escapes — they cause encoding errors
when writing UTF-8 files from Python.

---

## Known Gotchas

1. **Surrogate pair encoding** — emoji written as `\ud83c\udf54` in Python strings
   will cause `UnicodeEncodeError` when writing files. Always use `&#xXXXX;` HTML entities.

2. **Trailing commas in RESTAURANTS array** — every entry needs a trailing comma
   except the very last one. Missing commas cause `SyntaxError: Unexpected token '{'`.
   After sorting or inserting entries, verify the last entry has no trailing comma.

3. **Logo black backgrounds** — some vendor logos have black backgrounds baked into
   the PNG. Always composite onto white before embedding (see Logo Format above).

4. **Google Maps embeds are blocked** in local/standalone HTML files. Use OpenStreetMap
   embeds instead (`openstreetmap.org/export/embed.html`). Google Maps iframes work
   fine once the site is live on a real domain.

5. **File size** — the ATL page is ~1.2 MB due to embedded logos. This is acceptable
   for a static site on a CDN. Future airports without logos will be ~200-400 KB.

---

## Airport Scrapers — Data Collection Pipeline

Each airport has a dedicated scraper folder: `{code}-dining-scraper/`, writing
`{code}_restaurants.json` + `.csv` next to the script. Install deps with `pip install -r requirements.txt`.

**Preferred approach (decided Dec 2026): find the data feed the airport's own site uses, and query it
directly with `requests`.** Open the dining page in a browser (or Playwright) and watch the network tab
for JSON responses. Most airport sites load listings from an API or a map vendor feed (LocusLabs,
Wayfinder, GraphQL, WordPress). This is faster and more complete than parsing rendered HTML, and needs
no headless browser at run time. Used by ATL, SEA, DFW, JFK — each is one script:

```bash
python {code}-dining-scraper/{code}_scraper.py   # -> {code}_restaurants.json + .csv in that folder
```

Rules for scraped data: only use what the airport's official site shows; leave a field blank if it
isn't published (never fill hours from third-party sites). One row per physical location. Exclude shops,
vending machines, lounges (e.g. inside airline clubs) and services.

### Legacy 3-Script Pattern (crawl4ai — LAX, MIA, DEN, ORD)

```bash
python {code}_dump_html.py      # crawl4ai headless render → saves {code}_raw.html
python {code}_dining_scraper.py # parse raw HTML → {code}_restaurants.json + .csv
python {code}_fetch_hours.py    # fetch each detail page → adds "hours" field
```

**Dependencies:** `crawl4ai` (headless browser rendering), `beautifulsoup4` (parsing)

---

### Airport Scraper Status

| Code | Airport | Source URL | Data Status | Folder |
|------|---------|-----------|-------------|--------|
| ATL | Hartsfield-Jackson Atlanta | Wayfinder map API (see `atl_scraper.py`) | ✅ Live on site | `atl-dining-scraper/` |
| LAX | Los Angeles International | https://www.flylax.com/lax-dining-and-shopping | ✅ Complete (~85 restaurants, with hours) | `lax-dining-scraper/` |
| MIA | Miami International | https://www.shopmiamiairport.com/retailer-category/dine/?terminal=all | ✅ Complete (27 restaurants, with hours) | `mia-dining-scraper/` |
| DEN | Denver International | https://www.flydenver.com/dine-shop-relax/dine/ | 🔶 Scraped (113 restaurants, needs hours) | `den-dining-scraper/` |
| SEA | Seattle-Tacoma | https://exploresea.org/dining/ | ✅ Complete (62 restaurants, 57 with hours) | `sea-dining-scraper/` |
| DFW | Dallas/Fort Worth | https://www.dfwairport.com/shop-dine-services/ | ✅ Live on site (124 locations; no hours published) | `dfw-dining-scraper/` |
| ORD | O'Hare International | https://www.flychicago.com/ohare/eatshopmore/eat/Pages/default.aspx | ⚠️ Not yet run (selectors TODO after dump) | `ord-dining-scraper/` |
| JFK | John F. Kennedy | https://www.jfkairport.com/dine-shop-relax/food | ✅ Complete (142 locations, 127 with hours) | `jfk-dining-scraper/` |

---

### Per-Airport Scraper Notes

#### MIA — Miami International (`mia-dining-scraper/`)
WordPress directory plugin. Card selector confirmed:
```
div.directory__item
  img.directory__item__image     ← storefront photo
  h3.directory__item__title > a  ← name + href to detail page
  h4.directory__item__location   ← terminal/location
  img.directory__item__logo      ← logo
```
Detail URL pattern: `https://www.shopmiamiairport.com/directory/[restaurant-slug]/`

**Output data:** 27 restaurants in `mia_restaurants.json` / `.csv` (complete with hours).
**Hours quirk:** The hours field includes a short description fragment before the time,
e.g. `"order up. 10:00 am - 9:00 pm Phone 305-5"`. Strip everything before the time when
importing to the site.
**Location format:** Full terminal + concourse path, e.g. `"North Terminal, Concourse D - 2nd Level Departures by Gate D-17"` — needs parsing to extract concourse/gate for the RESTAURANTS array.

#### SEA — Seattle-Tacoma (`sea-dining-scraper/`)
WordPress site; restaurants are not in its REST API, so `sea_scraper.py` parses the listing page
(`div.single-tile[data-concept-name]`) then fetches each `/concept/[slug]/` page for hours
(`table.hours-table`), full description and logo. Location like `"Near Gate N5"`; concourse letter
comes from the tile's `gate-x` CSS class. Categories are CSS slugs (e.g. `quick-service`).

#### DFW — Dallas/Fort Worth (`dfw-dining-scraper/`)
The site's map is LocusLabs. `dfw_scraper.py` reads the account index
(`a.locuslabs.com/accounts/A1GKNNFXZEQW1J/v5.json`) to find the current `pois-3.0-dfw.json`, and keeps
categories `eat`, `eat.coffee`, `eat.bar` (skips `eat.vending` and anything inside the Admirals Club).
Terminal comes from `floorId` (`dfw-terminald-departures` → D); gate from `nearbyLandmark`; `tags` are
the displayed keywords; `logo` is a LocusLabs resize URL.
**DFW publishes no opening hours anywhere** — only a live open/closed flag — so the page shows each
restaurant's gate (or "N locations") instead of hours.

**Page:** `python dfw-dining-scraper/build_dfw_page.py` regenerates the whole Dallas page — edit DFW
wording in that script, not in the HTML. Cuisine is hand-assigned in its `CUISINE` dict (new restaurants
get a keyword guess and are printed). `NAME_FIXES` merges "Hickory" into "Hickory by Kent Rathbun";
`EXCLUDE` drops Ciao & Go (convenience store, not on DFW's dining list). Feed data error: Maggiano's
carries Chick-fil-A's keywords (overridden in `FEATURES`). Logos cache in `logos_cache.json` (git-ignored).

#### DEN — Denver International (`den-dining-scraper/`)
Returns 403 on static fetch — requires crawl4ai. Scraper has been run successfully.

**Output data:** 113 restaurants in `den_restaurants.json` / `.csv` (no hours yet — run `den_fetch_hours.py`).
**Location format:** Concourse letter + "Gates", e.g. `"A Gates"`, `"B Gates"`, `"C Gates"` — map to concourse letters when building the HTML page.
**Name format:** Multi-location restaurants are named with a suffix, e.g. `"Auntie Anne's Pretzels – C Gates"` — strip the suffix to get the display name, keep the location from the `location` field.

#### ORD — O'Hare International (`ord-dining-scraper/`)
SharePoint (.aspx) site, returns 403 on static fetch — requires crawl4ai.
SharePoint-specific class prefixes to watch for: `ms-rtestate-`, `sp-`.
After running dump, update `CARD_SELECTORS` in `ord_dining_scraper.py`.

#### JFK — John F. Kennedy (`jfk-dining-scraper/`)
Next.js site backed by `https://www.jfkairport.com/api/graphql`. Request bodies are a JSON string of
the lz-string-compressed (`compressToEncodedURIComponent`) GraphQL payload — `lzs.py` implements it.
`GetDinePOIs` lists everything (pageSize max 500); `GetPOIDetails` per POI gives `formattedHours`,
links, keywords. Keeps categories `eat`, `eat.bar`, `eat.coffee` (drops `shop`, `eat.vending`).
`terminal` can be `TWA Hotel` or `Jamaica Station (AirTrain)`. Data quirk: one Dunkin' (T4) is listed
as "Daily: 12:00 AM - 12:00 PM", probably meaning 24 hours.

---

### Airport HTML Pages — Build Status

| Page | Data Ready | HTML Status |
|------|-----------|-------------|
| `los-angeles-airport-restaurants.html` | ✅ LAX data complete | Not yet built |
| `miami-airport-restaurants.html` | ✅ MIA data complete | Not yet built |
| `denver-airport-restaurants.html` | 🔶 113 restaurants, needs hours | Not yet built |
| `dallas-airport-restaurants.html` | ✅ DFW data complete (no hours) | ✅ Built (generated by `build_dfw_page.py`) |
| `seattle-airport-restaurants.html` | ✅ SEA data complete | Not yet built |
| `chicago-airport-restaurants.html` | ⚠️ Scraper not yet run | Not yet built |
| `new-york-airport-restaurants.html` | ✅ JFK data complete | Not yet built |

Build order recommendation: LAX → MIA → DEN (after hours) → run remaining scrapers → build remaining pages.

---

## Deployment

- **Host:** Cloudflare Pages
- **Deploy method:** Direct Upload (the Cloudflare Pages project is NOT connected to Git; pushing to
  GitHub does not deploy). Upload the site files (HTML + sitemap.xml) — not the scraper folders.
  To get auto-deploy on push, create a new Git-connected Pages project from
  `github.com/nettlbm/airportfoodguide` and move the custom domain to it.
- **Domain:** airportfoodguide.com
- **Sitemap:** https://airportfoodguide.com/sitemap.xml (submitted to Google Search Console)
- **No build step required** — upload files as-is