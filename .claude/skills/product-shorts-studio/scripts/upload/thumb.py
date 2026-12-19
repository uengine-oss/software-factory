#!/usr/bin/env python3
"""쇼츠 썸네일 — 사용자가 고른 장면(jpg)을 YouTube Studio 동영상 세부정보에서 맞춤 썸네일로 넣는다.

    python3 thumb.py <영상 ID> <그림.jpg>          # 보기만: 썸네일 구역과 파일 입력칸을 찍어 thumb-peek.png
    python3 thumb.py <영상 ID> <그림.jpg> set      # 넣고 저장: thumb-set.png · thumb-saved.png
포트: --port 대신 환경변수 CHROME_DEBUG_PORT. 새 탭을 열어 쓰고 그 탭만 닫는다.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _port import debug_port  # noqa: E402

from playwright.sync_api import sync_playwright  # noqa: E402

if len(sys.argv) < 3:
    raise SystemExit(__doc__)
vid, img = sys.argv[1], sys.argv[2]
with sync_playwright() as p:
    ctx = p.chromium.connect_over_cdp(f"http://127.0.0.1:{debug_port()}").contexts[0]
    pg = ctx.new_page()
    try:
        pg.goto(f"https://studio.youtube.com/video/{vid}/edit", wait_until="domcontentloaded"); pg.wait_for_timeout(7000)
        sec = pg.locator("ytcp-video-thumbnail-editor, ytcp-thumbnails-compact-editor, ytcp-video-custom-still-editor").first
        print("section:", sec.count() and sec.inner_text()[:300].replace("\n", " | "))
        print("file inputs:", pg.evaluate("() => [...document.querySelectorAll('input[type=file]')].map(e => e.id + '|' + e.accept + '|' + (e.closest('ytcp-thumbnail-uploader, ytcp-thumbnails-compact-editor-uploader, ytcp-video-thumbnail-editor')||{}).tagName)"))
        if len(sys.argv) > 3 and sys.argv[3] == "set":
            inp = pg.locator("input[type=file][accept*=image]").first
            inp.set_input_files(img); pg.wait_for_timeout(6000)
            pg.screenshot(path="thumb-set.png")
            save = pg.locator("ytcp-button#save"); print("save disabled:", save.get_attribute("disabled"), save.get_attribute("aria-disabled"))
            save.click(); pg.wait_for_timeout(7000); pg.screenshot(path="thumb-saved.png")
        else:
            pg.screenshot(path="thumb-peek.png", full_page=False)
    finally:
        pg.close()
