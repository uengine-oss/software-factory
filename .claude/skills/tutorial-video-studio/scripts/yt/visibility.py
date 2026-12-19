#!/usr/bin/env python3
"""올린 영상의 공개 범위를 한꺼번에 바꾼다 — 일부 공개로 다 올린 뒤 튜토리얼과 같이 공개할 때.

    python3 visibility.py --results results.json [--to PUBLIC|UNLISTED|PRIVATE] [--notify] [--port <포트>] [key …]
    (포트 기본: $CHROME_DEBUG_PORT)

YouTube Studio 의 동영상 세부정보 화면에서 「공개 상태」 → 선택 → 「완료」 → 「저장」. 결과는 results.json 의 visibility 에.
기본은 알림 없이: 바꾸기 전에 「더보기」의 「구독 피드에 게시하고 구독자에게 알림 전송」을 끈다(업로드 기본값은 켜짐이라,
켠 채로 일부 공개 → 공개로 바꾸면 구독 피드에 올라가고 구독자에게 알림이 갈 수 있다). 알림을 보내려면 --notify.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _port import debug_port  # noqa: E402

from playwright.sync_api import sync_playwright

LABEL = {"PUBLIC": "공개", "UNLISTED": "일부 공개", "PRIVATE": "비공개"}


def save_and_wait(pg):
    save = pg.locator("ytcp-button#save, #save").first
    save.click()
    for _ in range(60):  # 저장이 끝나면 「저장」이 다시 비활성
        if save.get_attribute("aria-disabled") == "true" or save.is_disabled():
            break
        pg.wait_for_timeout(1000)
    pg.wait_for_timeout(1500)


def set_notify(pg, want):
    """「구독 피드에 게시하고 구독자에게 알림 전송」(더보기 안의 ytcp-checkbox-lit)을 want 로. 지금 상태 'true'/'false' 또는 'missing'."""
    more = pg.locator("#toggle-button").first
    if more.count():
        more.click(); pg.wait_for_timeout(1200)
    box = pg.locator("ytcp-checkbox-lit").filter(has_text="구독자에게 알림").locator("#checkbox").first
    if not box.count():
        return "missing"
    if box.get_attribute("aria-disabled") == "true":  # 이미 공개된 영상: 알림은 처음 공개할 때만 정할 수 있다
        return "disabled"
    if (box.get_attribute("aria-checked") == "true") != want:
        # 보통 클릭은 덮인 요소 때문에 재시도만 하다 끝난다. 상자 자체를 강제로 누른다.
        box.scroll_into_view_if_needed(); box.click(force=True); pg.wait_for_timeout(600)
    return box.get_attribute("aria-checked")


def set_visibility(pg, vid, to, notify=False):
    pg.goto(f"https://studio.youtube.com/video/{vid}/edit", wait_until="domcontentloaded")
    vis = pg.locator("ytcp-video-metadata-visibility").first
    vis.wait_for(timeout=60000)
    pg.wait_for_timeout(2500)
    now = lambda: pg.locator("#visibility-text").first.inner_text().strip()
    note = ""
    if to == "PUBLIC":
        state = set_notify(pg, notify)
        note = f" · 알림 {'켬' if state == 'true' else '끔' if state == 'false' else '정할 수 없음(이미 공개)' if state == 'disabled' else state}"
        if state == "missing" and not notify:
            raise SystemExit(f"{vid}: 알림 설정을 찾지 못해 공개로 바꾸지 않았습니다(화면이 바뀌었는지 확인)")
    if now() == LABEL[to]:
        if not pg.locator("ytcp-button#save, #save").first.is_disabled():
            save_and_wait(pg)
        return f"{now()} (already){note}"
    vis.click()
    pg.locator(f'tp-yt-paper-radio-button[name="{to}"]').first.click()
    pg.wait_for_timeout(500)
    pg.locator("tp-yt-paper-dialog:visible").last.get_by_role("button", name="완료").click()
    pg.wait_for_timeout(1000)
    save_and_wait(pg)
    return now() + note


def main():
    argv = sys.argv[1:]
    opt = lambda k, d=None: argv[argv.index(k) + 1] if k in argv else d
    to, RESULT, port_arg = opt("--to", "PUBLIC"), opt("--results"), opt("--port")
    port = debug_port(port_arg)
    notify = "--notify" in argv
    skip = {to, RESULT, str(port_arg)}
    args = [a for a in argv if not a.startswith("--") and a not in skip]
    res = json.load(open(RESULT, encoding="utf-8"))
    slugs = args or list(res)
    with sync_playwright() as p:
        pg = p.chromium.connect_over_cdp(f"http://127.0.0.1:{port}").contexts[0].new_page()
        pg.on("dialog", lambda d: d.accept())
        for slug in slugs:
            now = set_visibility(pg, res[slug]["id"], to, notify)
            res[slug]["visibility"] = to
            json.dump(res, open(RESULT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            print(f"{slug}: {res[slug]['id']} → {now}")
        pg.close()


if __name__ == "__main__":
    main()
