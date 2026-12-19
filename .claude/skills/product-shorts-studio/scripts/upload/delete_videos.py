#!/usr/bin/env python3
"""YouTube Studio 에서 영상 지우기 — 사용자가 지우라고 한 옛 판만. 되돌릴 수 없다.

    python3 delete_videos.py --expect-title "<옛 판 제목의 일부>" <영상 ID> …

영상마다 세부정보 화면을 열어 제목에 --expect-title 이 들어 있을 때만 지운다(아니면 건너뛴다).
지우기 전 확인 상자를 찍어 del-<ID>.png 로 남긴다. 포트: 환경변수 CHROME_DEBUG_PORT. 새 탭을 열어 쓰고 그 탭만 닫는다.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _port import debug_port  # noqa: E402

from playwright.sync_api import sync_playwright  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--expect-title", required=True, help="지울 영상 제목에 반드시 들어 있어야 하는 글자")
ap.add_argument("--port", type=int)
ap.add_argument("ids", nargs="+")
a = ap.parse_args()
with sync_playwright() as p:
    ctx = p.chromium.connect_over_cdp(f"http://127.0.0.1:{debug_port(a.port)}").contexts[0]
    pg = ctx.new_page()
    try:
        for vid in a.ids:
            pg.goto(f"https://studio.youtube.com/video/{vid}/edit", wait_until="domcontentloaded"); pg.wait_for_timeout(6000)
            title = pg.locator("#textbox").first.inner_text() if pg.locator("#textbox").count() else ""
            print(vid, "title:", title[:60], "| url:", pg.url)
            if vid not in pg.url or a.expect_title not in title:
                print("  skip — not the expected video"); continue
            pg.locator("ytcp-video-metadata-editor ~ * #overflow-menu-button, #overflow-menu-button, ytcp-icon-button#overflow-menu-button").first.click(); pg.wait_for_timeout(1200)
            items = pg.locator("tp-yt-paper-item:visible").all_inner_texts(); print("  menu:", [i.strip() for i in items])
            pg.locator("tp-yt-paper-item:visible", has_text="삭제").first.click(); pg.wait_for_timeout(2000)
            dlg = pg.locator("ytcp-video-delete-dialog, ytcp-confirmation-dialog, tp-yt-paper-dialog:visible").first
            print("  dialog:", dlg.inner_text()[:200].replace("\n", " | "))
            dlg.locator("#confirm-checkbox, ytcp-checkbox-lit, tp-yt-paper-checkbox").first.click(); pg.wait_for_timeout(800)
            pg.screenshot(path=f"del-{vid}.png")
            dlg.locator("#confirm-button, ytcp-button#confirm-button").first.click(); pg.wait_for_timeout(5000)
            print("  after:", pg.url)
    finally:
        pg.close()
