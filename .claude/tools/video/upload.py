#!/usr/bin/env python3
"""영상 하나를 유튜브에 올린다 — 업로드 전용 Chrome(사람이 로그인해 둔 전용 프로필, 원격 디버깅 포트)에 붙어서.

    python3 upload.py <slug> [--ko|--en] [--public] [--port <포트>]       # 데모 영상: <slug>/out/<slug>-<ko|en>.mp4
    python3 upload.py --explain <slug> [--ko|--en] [--public]             # 구현 설명 영상: <explain_dir>/out/00-<slug>.mp4

데모 영상의 <slug>/upload.json: {"title": "…(100자 이하)", "desc": "…", "playlist": "재생목록 이름" 또는 null}
구현 설명 영상은 <explain_dir>/scripts/<slug>.upload.json 이 있으면 그것, 없으면 대본의 title · lead · url 로 만든다.
설명 끝에는 video.config.json 의 youtube.desc_footer(제품 소개 · 튜토리얼 주소 등)를 붙인다(이미 들어 있으면 그대로).
재생목록이 없으면 youtube.product_playlist(이름), 그것도 없으면 재생목록 없이.
공개 범위: 기본 일부 공개. --public 은 바로 공개(구독자 알림이 갈 수 있어 쓰지 않는 것이 원칙 — 나중에 visibility.py 로 알림 없이).
결과: 데모는 <slug>/youtube.json, 설명은 <explain_dir>/out/youtube.json — {"<slug>": {id, len, title, visibility}}
(tutorial-video-studio/scripts/check_youtube_ids.py 가 그대로 읽는 모양). 무음 초안(--estimate)과 이미 올린 영상은 거절한다.

화면 조작은 tutorial-video-studio/scripts/yt/upload.py 의 upload() 를 그대로 쓴다(같은 일을 두 벌 두지 않는다).
채널: video.config.json 의 youtube.channel. 포트: --port 또는 CHROME_DEBUG_PORT(.env).
사람이 할 일: 그 전용 Chrome 프로필로 유튜브에 한 번 로그인(chrome.sh). 다른 세션도 쓰는 Chrome 이면 먼저 알리고, 내가 연 탭만 닫는다.
"""
import argparse
import importlib.util
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import videocfg as C  # noqa: E402

YT = os.path.join(os.path.dirname(os.path.dirname(HERE)), "skills", "tutorial-video-studio", "scripts", "yt")


def yt_module():
    """tutorial-video-studio/scripts/yt/upload.py (이 파일과 이름이 같아 경로로 불러온다)."""
    spec = importlib.util.spec_from_file_location("yt_studio_upload", os.path.join(YT, "upload.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def seconds(mp4):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", mp4]).decode())


def demo_job(slug, lang):
    d = C.video_dir(slug)
    name, out = os.path.basename(d), os.path.join(d, "out")
    tl = os.path.join(out, "timeline.json")
    if not os.path.exists(tl):
        raise SystemExit(f"아직 영상이 없습니다: edit.py {slug} --narrate --{lang}")
    if json.load(open(tl)).get("estimate"):
        raise SystemExit(f"무음 초안(--estimate)뿐입니다: edit.py {slug} --narrate --{lang} 로 최종본을 먼저")
    meta = json.load(open(os.path.join(d, "upload.json"), encoding="utf-8"))
    return {"key": name, "mp4": os.path.join(out, f"{name}-{lang}.mp4"), "thumb": os.path.join(out, f"{name}-{lang}.jpg"),
            "meta": meta, "result": os.path.join(d, "youtube.json"), "shots": os.path.join(out, "upload-shots")}


def explain_job(slug):
    root = C.from_root(os.environ.get("EXPLAIN_DIR") or C.cfg("explain_dir", "demo/explain"))
    base = os.path.join(root, "out", f"00-{slug}")
    if not os.path.exists(base + ".json"):
        raise SystemExit(f"아직 영상이 없습니다: explain.py {slug}")
    over = os.path.join(root, "scripts", f"{slug}.upload.json")
    if os.path.exists(over):
        meta = json.load(open(over, encoding="utf-8"))
    else:
        spec = json.load(open(os.path.join(root, "scripts", f"{slug}.json"), encoding="utf-8"))
        meta = {"title": spec["title"] if len(spec["title"]) <= 100 else spec["title"][:99] + "…",
                "desc": "\n\n".join(x for x in (spec.get("lead", ""), spec.get("url", "")) if x), "playlist": None}
    return {"key": slug, "mp4": base + ".mp4", "thumb": base + ".jpg", "meta": meta,
            "result": os.path.join(root, "out", "youtube.json"), "shots": os.path.join(root, "out", "upload-shots")}


def main():
    ap = argparse.ArgumentParser(description="유튜브 업로드(일부 공개 기본)")
    ap.add_argument("slug")
    ap.add_argument("--explain", action="store_true")
    ap.add_argument("--ko", action="store_true")
    ap.add_argument("--en", action="store_true")
    ap.add_argument("--public", action="store_true")
    ap.add_argument("--port", type=int)
    a = ap.parse_args()
    lang = "en" if a.en else "ko" if a.ko else C.cfg("lang", "ko")
    job = explain_job(a.slug) if a.explain else demo_job(a.slug, lang)
    res = json.load(open(job["result"], encoding="utf-8")) if os.path.exists(job["result"]) else {}
    if job["key"] in res:
        raise SystemExit(f"이미 올렸습니다: {res[job['key']]} — 다시 올리려면 {job['result']} 에서 지운다")
    meta = job["meta"]
    desc = meta.get("desc", "")
    footer = C.by_lang(C.cfg("youtube.desc_footer"), lang, "")
    if footer and footer not in desc:
        desc = f"{desc}\n\n{footer}" if desc else footer
    if len(meta["title"]) > 100:
        raise SystemExit(f"제목이 {len(meta['title'])}자입니다 — 유튜브는 100자까지")
    # (유튜브는 제목 · 설명의 < > 를 받지 않는다: 세부정보 단계에서 오류가 나고 업로드는 비공개 초안으로 남는다)
    if any(c in meta["title"] + desc for c in "<>"):
        raise SystemExit("제목이나 설명에 < 또는 > 가 있습니다 — 미만 · 초과(또는 ‹ ›)로 바꾸세요")
    channel = C.cfg("youtube.channel")
    if C.unset(channel):
        raise SystemExit("video.config.json 의 youtube.channel(UC…)을 정하세요")
    playlist = meta.get("playlist") or C.by_lang(C.cfg("youtube.product_playlist"), lang) or None
    visibility = "PUBLIC" if a.public else "UNLISTED"
    if not os.path.exists(job["mp4"]):
        raise SystemExit(f"영상 파일이 없습니다: {job['mp4']}")
    sec = seconds(job["mp4"])

    yt = yt_module()
    from playwright.sync_api import sync_playwright
    port = yt.debug_port(a.port)
    os.makedirs(job["shots"], exist_ok=True)
    video = {"key": job["key"], "file": job["mp4"], "title": meta["title"], "description": desc,
             "thumbnail": job["thumb"] if os.path.exists(job["thumb"]) else None}
    with sync_playwright() as p:
        # 같은 Chrome 을 다른 세션도 쓸 수 있다 — 새 탭을 열어 쓰고, 끝나면 그 탭만 닫는다
        pg = p.chromium.connect_over_cdp(f"http://127.0.0.1:{port}").contexts[0].new_page()
        pg.on("dialog", lambda d: d.accept())  # 「페이지를 나가시겠습니까?」
        try:
            vid = yt.upload(pg, channel, playlist, video, visibility, job["shots"])
        finally:
            pg.close()
    res[job["key"]] = {"id": vid, "len": f"{int(sec // 60)}:{int(sec % 60):02d}", "title": meta["title"], "visibility": visibility}
    json.dump(res, open(job["result"], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"https://youtu.be/{vid}")


if __name__ == "__main__":
    main()
