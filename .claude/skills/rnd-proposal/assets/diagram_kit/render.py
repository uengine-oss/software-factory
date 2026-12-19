import sys, os, asyncio
from playwright.async_api import async_playwright
async def main(names):
    d = os.path.dirname(os.path.abspath(__file__))
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={'width':1260,'height':900}, device_scale_factor=2)
        for n in names:
            await pg.goto('file://'+os.path.join(d, n+'.html'))
            await pg.wait_for_timeout(250)
            el = await pg.query_selector('.wrap')
            out = os.path.join(d, n+'.png')
            await el.screenshot(path=out)
            print(n, os.path.getsize(out))
        await b.close()
asyncio.run(main(sys.argv[1:]))
