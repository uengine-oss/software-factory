#!/usr/bin/env python3
"""YouTube Studio 쇼츠 업로드 — 로그인한 Chrome(따로 둔 프로필, 원격 디버깅)에 붙어 영상 목록을 차례로 올린다.
tutorial-video-studio 의 scripts/yt/upload.py 와 같고, 세로 영상의 shorts/ID 링크를 읽고 업로드가 끝날 때까지 기다린다.

    bash "$CLAUDE_PROJECT_DIR/.claude/skills/tutorial-video-studio/scripts/yt/chrome.sh" <프로필 폴더>   # 한 번: 사람이 로그인
    python3 upload_shorts.py --manifest videos.json [키 …] [--public] [--port <포트>]   # 포트 기본: $CHROME_DEBUG_PORT

크롬 규칙: 업로드용 크롬은 전용 프로필 하나를 따로 쓴다 · 공유 프로필을 쓰기 전에는 다른 세션에 알린다 ·
닫을 때는 내가 연 탭만 닫는다.

videos.json:
  {"channel": "UC…", "playlist": "재생목록 이름",
   "videos": [{"key": "cypher-basics", "file": "/절대/경로.mp4", "title": "…", "description": "…",
               "thumbnail": "/절대/경로.jpg", "seconds": 175.2}, …]}
결과: videos.json 옆 results.json {key: {id, title, len, visibility}} — 이미 있는 키는 건너뛴다.

- 공개 범위: 기본 일부 공개. 공개는 사용자가 말한 뒤 visibility.py 로 알림 없이 바꾼다. --public 은 바로 공개.
- 영상 ID 는 업로드 창의 링크에서 읽는다(사람이 옮겨 적지 않는다).
- 게시 뒤 「동영상 처리 중」·「동영상 게시됨」 안내가 업로드 창과 함께 뜬다 — 그 안내의 「닫기」를 글자로 찾아 누른다.
- 화면은 한국어 Studio 기준(버튼 「완료」「닫기」, 메뉴 이름). 다른 언어 계정이면 LABELS 를 바꾼다.
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _port import debug_port  # noqa: E402

from playwright.sync_api import sync_playwright

LABELS = {"done": "완료", "close": "닫기", "notices": ("동영상 처리 중", "동영상 게시됨")}


def upload(pg, ch, playlist, v, visibility, shots):
    shot = lambda name: pg.screenshot(path=os.path.join(shots, f"{v['key']}-{name}.png"))
    pg.goto(f"https://studio.youtube.com/channel/{ch}/videos/upload?d=ud", wait_until="domcontentloaded")
    pg.locator("input[type=file]").first.set_input_files(v["file"], timeout=60000)
    title = pg.locator("#title-textarea [contenteditable=true]").first
    title.wait_for(timeout=120000)
    pg.wait_for_timeout(1500)
    title.click(); pg.keyboard.press("Meta+A"); pg.keyboard.type(v["title"])
    desc = pg.locator("#description-textarea [contenteditable=true]").first
    desc.click(); pg.keyboard.press("Meta+A"); pg.keyboard.type(v.get("description", ""))
    if v.get("thumbnail"):
        try:  # 맞춤 썸네일을 못 쓰는 채널이면 건너뛴다
            pg.locator("input#file-loader").first.set_input_files(v["thumbnail"], timeout=5000)
            pg.wait_for_timeout(2000)
        except Exception as e:  # noqa: BLE001
            print(f"  썸네일 건너뜀: {str(e)[:80]}")
    if playlist:
        pg.locator("ytcp-video-metadata-playlists ytcp-dropdown-trigger").first.click()
        dlg = pg.locator("ytcp-playlist-dialog tp-yt-paper-dialog:visible, ytcp-playlist-dialog:visible").first
        dlg.get_by_text(playlist, exact=True).first.click()
        pg.wait_for_timeout(500)
        dlg.get_by_role("button", name=LABELS["done"]).click()
        pg.wait_for_timeout(800)
    pg.locator('tp-yt-paper-radio-button[name="VIDEO_MADE_FOR_KIDS_NOT_MFK"]').click()
    shot("1-details")
    for _ in range(3):
        pg.locator("#next-button").click()
        pg.wait_for_timeout(1500)
    pg.locator(f'tp-yt-paper-radio-button[name="{visibility}"]').click()
    pg.wait_for_timeout(800)
    url = pg.locator("ytcp-video-info a, .video-url-fadeable a").first.get_attribute("href")
    vid = re.search(r"(?:youtu\.be/|v=|shorts/)([\w-]{11})", url).group(1)
    shot("2-visibility")
    done = pg.locator("#done-button")
    for _ in range(600):  # 업로드가 끝나야 「게시」를 누를 수 있다
        if done.get_attribute("aria-disabled") != "true":
            break
        pg.wait_for_timeout(1000)
    for _ in range(1500):  # 올리는 중에 창을 닫으면 「업로드가 중단되었습니다」 임시본만 남는다 — 다 올라갈 때까지 기다린다
        prog = pg.locator("ytcp-video-upload-progress, .progress-label").first.inner_text() if pg.locator("ytcp-video-upload-progress, .progress-label").count() else ""
        if "업로드 중" not in prog:
            break
        pg.wait_for_timeout(2000)
    print("  progress:", prog.strip()[:60])
    done.click()
    pg.wait_for_timeout(4000)
    shot("3-published")
    for _ in range(30):
        notice = [d for d in pg.locator("tp-yt-paper-dialog:visible").all() if d.inner_text().startswith(LABELS["notices"])]
        if notice:
            notice[0].get_by_role("button", name=LABELS["close"], exact=True).last.click()
            break
        pg.wait_for_timeout(1000)
    return vid


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--unlisted", action="store_true", help="(기본값과 같음 — 예전 명령과 호환)")
    ap.add_argument("--public", action="store_true", help="바로 공개(구독자 알림이 갈 수 있음)")
    ap.add_argument("--port", type=int)
    ap.add_argument("keys", nargs="*")
    a = ap.parse_args()
    m = json.load(open(a.manifest, encoding="utf-8"))
    results_path = os.path.join(os.path.dirname(os.path.abspath(a.manifest)), "results.json")
    res = json.load(open(results_path, encoding="utf-8")) if os.path.exists(results_path) else {}
    shots = os.path.join(os.path.dirname(os.path.abspath(a.manifest)), "upload-shots")
    os.makedirs(shots, exist_ok=True)
    visibility = "PUBLIC" if a.public and not a.unlisted else "UNLISTED"
    port = debug_port(a.port)
    todo = [v for v in m["videos"] if (not a.keys or v["key"] in a.keys) and v["key"] not in res]
    with sync_playwright() as p:
        # 같은 Chrome 을 다른 세션도 쓴다 — 남의 탭을 쓰지 않고 새 탭을 열어 쓰고, 끝나면 그 탭만 닫는다
        pg = p.chromium.connect_over_cdp(f"http://127.0.0.1:{port}").contexts[0].new_page()
        pg.on("dialog", lambda d: d.accept())  # 「페이지를 나가시겠습니까?」
        try:
            for v in todo:
                vid = upload(pg, m["channel"], m.get("playlist"), v, visibility, shots)
                sec = v.get("seconds", 0)
                res[v["key"]] = {"id": vid, "title": v["title"], "len": f"{int(sec // 60)}:{int(sec % 60):02d}", "visibility": visibility}
                json.dump(res, open(results_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
                print(f"{v['key']}: https://youtu.be/{vid}")
        finally:
            pg.close()


if __name__ == "__main__":
    main()
