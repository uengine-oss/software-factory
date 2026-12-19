#!/usr/bin/env python3
"""재생목록을 정한 순서로 — 유튜브 재생목록 화면(소유자)의 「맨 아래로 이동」을 순서대로 누른다.

    python3 reorder.py --playlist <재생목록 ID> --order-regex '튜토리얼 (\\d+)장' [--port <포트>]   # 포트 기본: $CHROME_DEBUG_PORT
    python3 reorder.py --playlist <ID> --order-regex 'Chapter (\\d+)'

제목에서 정규식의 첫 그룹(숫자)으로 순서를 정한다(못 찾으면 0 — 「소개」 같은 첫 영상).
이미 맨 아래인 항목은 메뉴에 「맨 아래로 이동」이 없으니 건너뛴다. 재생목록 정렬은 「수동」이어야 한다.
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _port import debug_port  # noqa: E402

from playwright.sync_api import sync_playwright

MOVE_DOWN = "맨 아래로 이동"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--playlist", required=True)
    ap.add_argument("--order-regex", required=True)
    ap.add_argument("--port", type=int)
    a = ap.parse_args()
    rx = re.compile(a.order_regex)
    key = lambda t: int(m.group(1)) if (m := rx.search(t)) else 0
    with sync_playwright() as p:
        pg = p.chromium.connect_over_cdp(f"http://127.0.0.1:{debug_port(a.port)}").contexts[0].new_page()
        pg.goto(f"https://www.youtube.com/playlist?list={a.playlist}", wait_until="domcontentloaded")
        pg.locator("ytd-playlist-video-renderer").first.wait_for(timeout=30000)
        pg.wait_for_timeout(2000)
        titles = lambda: [t.strip() for t in pg.locator("ytd-playlist-video-renderer #video-title").all_inner_texts()]
        order = sorted(titles(), key=key)
        if titles() != order:
            for t in order:
                if titles()[-1] == t:
                    continue
                item = pg.locator("ytd-playlist-video-renderer").filter(has=pg.locator("#video-title", has_text=t)).first
                item.scroll_into_view_if_needed()
                item.hover()
                item.locator("#menu button").last.click()
                move = pg.locator("ytd-menu-service-item-renderer:visible", has_text=MOVE_DOWN).first
                move.wait_for(timeout=5000)
                move.click()
                pg.wait_for_timeout(1500)
            pg.reload(wait_until="domcontentloaded")
            pg.locator("ytd-playlist-video-renderer").first.wait_for(timeout=30000)
            pg.wait_for_timeout(2000)
        now = titles()
        print("in order" if now == order else "NOT in order", [key(t) for t in now])
        pg.close()


if __name__ == "__main__":
    main()
