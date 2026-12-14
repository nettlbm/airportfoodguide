"""DEN restaurants from flydenver.com. The site blocks plain HTTP clients (403), so this uses a
headless browser (Playwright): the dine listing page has every restaurant with hours and location;
each restaurant's own page adds the description. DEN publishes no logos, only storefront photos.
Usage: python den_scraper.py [OUTDIR]  (default: this folder)
Setup once: pip install playwright && python -m playwright install chromium"""
import asyncio, csv, html, json, os, re, sys

from playwright.async_api import async_playwright

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
LIST = "https://www.flydenver.com/dine-shop-relax/dine/"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36"


def text(s):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s or "")).split())


async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(user_agent=UA)
        await page.goto(LIST, wait_until="domcontentloaded", timeout=90000)
        await page.wait_for_selector(".post-card", timeout=60000)
        cards = await page.eval_on_selector_all(".post-card", """els => els.map(e => ({
            title: e.querySelector('h2') ? e.querySelector('h2').innerText : '',
            url: e.querySelector('a') ? e.querySelector('a').href : '',
            area: e.querySelector('.cardBasicCat') ? e.querySelector('.cardBasicCat').innerText : '',
            info: [...e.querySelectorAll('.cardBasicInfo')].map(x => ({icon: x.querySelector('span') ? x.querySelector('span').className : '', text: x.innerText})),
            image: (e.querySelector('.cardBasicImage') || {style: {}}).style.backgroundImage || '',
            type: e.dataset.type || '', feature: e.dataset.feature || '', price: e.dataset.price || ''
        }))""")
        rows = []
        for i, c in enumerate(cards, 1):
            hours = next((x["text"] for x in c["info"] if "calendar" in x["icon"] or "clock" in x["icon"]), "")
            loc = next((x["text"] for x in c["info"] if "location" in x["icon"]), "")
            desc = ""
            try:
                await page.goto(c["url"], wait_until="domcontentloaded", timeout=60000)
                body = await page.eval_on_selector_all(
                    ".concessionsHero .right p", "els => els.map(e => e.innerText.trim()).filter(Boolean)")
                desc = " ".join(body)
            except Exception as e:
                print(f"  detail failed for {c['title']}: {e}", flush=True)
            img = re.search(r'url\("?([^")]+)"?\)', c["image"])
            rows.append({
                "name": text(c["title"]),
                "concourse": text(c["area"]),           # "A Gates", "B Gates", "C Gates", "Jeppesen Terminal"...
                "location": text(loc),                  # "A Gates, Near Gate A81"
                "hours": text(hours),                   # "Daily, 5 a.m. – 10 p.m."
                "type": c["type"], "features": c["feature"], "price": c["price"],
                "description": text(desc),
                "photo": img.group(1) if img else "",
                "url": c["url"],
            })
            if i % 20 == 0:
                print(f"{i}/{len(cards)}", flush=True)
        await browser.close()
    rows.sort(key=lambda r: (r["name"].lower(), r["location"]))
    with open(f"{OUT}/den_restaurants.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    json.dump(rows, open(f"{OUT}/den_restaurants.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("done", len(rows), "locations,", sum(1 for r in rows if r["hours"]), "with hours,",
          sum(1 for r in rows if r["description"]), "with descriptions")


if __name__ == "__main__":
    asyncio.run(main())
