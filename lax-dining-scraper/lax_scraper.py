"""LAX restaurants from flylax.com. The site sits behind a bot check that blocks plain HTTP clients
(403), so this loads the dining list in a headless browser (Playwright) and reads the tenant data the
page itself embeds (drupalSettings.tenants): name, terminal, location, hours, description, logo.
Logo images are saved to lax_logos_raw.json (git-ignored) for build_lax_page.py; the image host
rate-limits, so each run keeps the logos it already has and fetches more.
Detail pages are not fetched (Cloudflare challenges headless browsers there).
Usage: python lax_scraper.py [OUTDIR]  (default: this folder)
Setup once: pip install playwright && python -m playwright install chromium"""
import asyncio, base64, collections, csv, html, json, os, re, sys

from playwright.async_api import async_playwright

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
LIST = "https://www.flylax.com/lax-dining-and-shopping"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36"
FOOD = "FOOD AND BEVERAGE FACILITIES"   # LAX's dining category (85 places)
EXCLUDE = re.compile(r"^7-? ?Eleven", re.I)  # convenience store listed under food


def clean(s):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s or "")).split())


async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(user_agent=UA)
        raw_path = f"{OUT}/lax_logos_raw.json"
        logos = json.load(open(raw_path, encoding="utf-8")) if os.path.exists(raw_path) else {}
        have = set(logos)

        # The media host stops serving images after a few dozen requests, so skip logos saved by an
        # earlier run; each run then adds more.
        async def skip_known(route):
            await (route.abort() if route.request.url in have else route.continue_())
        await page.route("**/concessions/imageLogo*", skip_known)

        async def grab(resp):
            if "/concessions/imageLogo" in resp.url and resp.ok:
                try:
                    logos[resp.url] = base64.b64encode(await resp.body()).decode()
                except Exception:
                    pass
        page.on("response", grab)
        await page.goto(LIST, wait_until="domcontentloaded", timeout=90000)
        await page.wait_for_function("window.drupalSettings && drupalSettings.tenants && drupalSettings.tenants.length",
                                     timeout=60000)
        tenants = await page.evaluate("drupalSettings.tenants")
        # media.flylax.com also blocks plain HTTP clients, so download logos with the browser
        urls = sorted({(t.get("MediaImageLogoURL") or "").replace("\\/", "/") for t in tenants
                       if FOOD in (t.get("Categories") or "")} - {""})
        # bring every logo into view so lazy-loaded ones are requested (and captured by grab)
        n_imgs = await page.evaluate("""() => { const im = [...document.querySelectorAll('#tenant-list img')];
            im.forEach(i => { i.loading = 'eager'; if (i.dataset.src) i.src = i.dataset.src; }); return im.length; }""")
        for i in range(n_imgs):
            await page.evaluate("i => { const im = document.querySelectorAll('#tenant-list img')[i]; if (im) im.scrollIntoView(); }", i)
            await page.wait_for_timeout(150)
        await page.wait_for_timeout(3000)
        # logos the listener missed (served from cache): screenshot the rendered image instead
        imgs = await page.query_selector_all("#tenant-list img")
        for im in imgs:
            src = await im.get_attribute("src") or ""
            if src.startswith("/"):
                src = "https://www.flylax.com" + src
            if src in urls and src not in logos and await im.evaluate("i => i.naturalWidth > 0"):
                try:
                    await im.scroll_into_view_if_needed()
                    logos[src] = base64.b64encode(await im.screenshot(omit_background=True)).decode()
                except Exception as ex:
                    print("  logo failed:", src, ex, flush=True)
        json.dump(logos, open(raw_path, "w", encoding="utf-8"))
        print(len(logos), "of", len(urls), "logos downloaded", flush=True)
        await browser.close()
    print(len(tenants), "tenants; categories:",
          collections.Counter(c.strip() for t in tenants for c in (t.get("Categories") or "").split(",")).most_common())
    rows = []
    for t in tenants:
        name = clean(t.get("CompanyName"))
        cats = [c.strip() for c in (t.get("Categories") or "").split(",")]
        if FOOD not in cats or EXCLUDE.match(name) or t.get("TemporarilyClosed"):
            continue
        after = t.get("securitycheckpoint")
        rows.append({
            "name": name,
            "terminal": clean(t.get("Terminal")),             # "Terminal 3", "Terminal B" (Tom Bradley)
            "location": clean(t.get("Location")),             # "Departure Level"
            "gate": clean(t.get("gate")),
            "after_security": {"1": "yes", "0": "no"}.get(str(after), ""),
            "hours": clean(t.get("Hours")),                   # "6:00am-11:00pm"
            "temporary_hours": clean(t.get("WestfieldTemporaryHours")),
            "description": clean(t.get("CompanyLocationDescription") or t.get("CompanyDescription")),
            "tags": clean(t.get("displayTags")),
            "logo": (t.get("MediaImageLogoURL") or "").replace("\\/", "/"),
            "order_url": (t.get("OrderURL") or t.get("WestfieldOrderURL") or "").replace("\\/", "/"),
            "id": t.get("CompanyLocationID"),
        })
    rows.sort(key=lambda r: (r["name"].lower(), r["terminal"], r["location"]))
    with open(f"{OUT}/lax_restaurants.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    json.dump(rows, open(f"{OUT}/lax_restaurants.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("done", len(rows), "locations,", len({r["name"] for r in rows}), "unique,",
          sum(1 for r in rows if r["hours"]), "with hours;",
          dict(collections.Counter(r["terminal"] for r in rows)))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run(main())
