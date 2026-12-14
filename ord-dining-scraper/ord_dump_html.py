"""
STEP 1 — Dump ORD page HTML for selector inspection
=====================================================
Run this first.  It saves the fully-rendered HTML to ord_raw.html
so you (or the next script) can find the real CSS class names.

Usage:
    python ord_dump_html.py
"""

import asyncio
import re
from crawl4ai import AsyncWebCrawler, CrawlerRunConfig, BrowserConfig


TARGET_URL  = "https://www.flychicago.com/ohare/eatshopmore/eat/Pages/default.aspx"
OUTPUT_HTML = "ord_raw.html"


async def dump():
    browser_cfg = BrowserConfig(
        headless=True,
        user_agent=(
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        ),
    )

    run_cfg = CrawlerRunConfig(
        page_timeout=60_000,
        delay_before_return_html=8.0,
        js_code="""
            window.scrollTo(0, document.body.scrollHeight);
            await new Promise(r => setTimeout(r, 2000));
            window.scrollTo(0, 0);
        """,
    )

    print(f"Fetching: {TARGET_URL}  (this may take ~20 s) …")
    async with AsyncWebCrawler(config=browser_cfg) as crawler:
        result = await crawler.arun(url=TARGET_URL, config=run_cfg)

    if not result.success:
        print(f"[ERROR] {result.error_message}")
        return

    html = result.html or ""
    with open(OUTPUT_HTML, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"\n[✓] Saved {len(html):,} chars → {OUTPUT_HTML}")
    print("\n── First 3000 chars (look for restaurant card wrappers) ──\n")
    print(html[:3000])
    print("\n── Searching for keyword hints ──")
    for kw in ["dining", "restaurant", "card", "item", "listing", "venue",
               "terminal", "hour", "logo", "tenant", "operator", "name",
               "ms-rtestate", "sp-", "wpb", "entry"]:
        matches = re.findall(rf'class="[^"]*{kw}[^"]*"', html, re.I)
        unique = sorted(set(matches))[:6]
        if unique:
            print(f"\n  [{kw}]  {unique}")


if __name__ == "__main__":
    asyncio.run(dump())
