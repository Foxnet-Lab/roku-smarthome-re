#!/usr/bin/env python3
"""Open a visible browser for manual Roku login; capture ks.session cookie after."""
import asyncio, json, sys
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        ctx = await browser.new_context(viewport={"width": 1280, "height": 900})
        page = await ctx.new_page()
        await page.goto("https://my.roku.com/signin")
        print("BROWSER OPEN - log in manually. Waiting for redirect away from /signin...", flush=True)
        for i in range(300):  # up to 10 min
            await page.wait_for_timeout(2000)
            if "/signin" not in page.url:
                print("LOGIN OK ->", page.url, flush=True)
                break
        else:
            print("timeout", flush=True)
        cookies = await ctx.cookies()
        ks = [c for c in cookies if c["name"] == "ks.session"]
        if ks:
            header = "; ".join(f"{c['name']}={c['value']}" for c in cookies if "roku" in c["domain"])
            json.dump({"cookie": header, "cookies": cookies},
                      open("/tmp/opencode/roku_bridge/cookies.json", "w"), indent=2)
            print("ks.session CAPTURED. Cookie header saved.", flush=True)
            print("HEADER:", header[:100], "...", flush=True)
        else:
            print("no ks.session. cookies:", [c["name"] for c in cookies], flush=True)
        await browser.close()

asyncio.run(main())
