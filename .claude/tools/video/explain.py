#!/usr/bin/env python3
"""구현 설명 영상 — 끝낸 기능을 어떻게 만들었는지 아키텍처 그림과 함께 설명한다(feature-ship-studio 6칸의 첫 편).

    python3 explain.py --diagrams <slug>      # diagrams/<slug>-*.html → extra/<slug>-*.png (1920×1080, Playwright, 무료)
    python3 explain.py --stats <slug>         # 장면 · 글자 수 · 추정 길이
    python3 explain.py --frames <slug>        # 장면 그림만 → preview/<slug>/ (무료 — 직접 열어 본다)
    python3 explain.py <slug>                 # 나레이션(ElevenLabs, 유료, 장면마다 캐시) + 영상 → out/00-<slug>.mp4 · .srt · .json · .jpg
    … --en                                    # 영어(ELEVENLABS_VOICE_ID_EN)

폴더: video.config.json 의 explain_dir(기본 <루트>/demo/explain) — 그 안에 diagrams/ · scripts/ · extra/ · narration/ · out/ · preview/.
scripts/<slug>.json = {"title", "lead", "part", "url", "say": {읽는 말: 자막 글자}, "scenes": [{"show": [...], "text": "...", "hold": 0}]}
그림은 build.py 와 같다: "@title"(이 영상의 제목 카드), {"slide": {"title", "md"}}, "cap:<파일>[@x0,y0,x1,y1]"(extra/ 의 그림 —
다이어그램 PNG · 시험이 찍은 화면), "tut:<이름>"(튜토리얼 그림). 나레이션 · 자막 · 슬라이드 · 합성은 build.py 것을 그대로 쓰고,
여기서는 폴더와 제목 카드만 바꾼다. 업로드는 upload.py --explain <slug>.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build as B  # noqa: E402
import videocfg as C  # noqa: E402

ROOT = C.from_root(os.environ.get("EXPLAIN_DIR") or C.cfg("explain_dir", "demo/explain"))
B.SCRIPTS = os.path.join(ROOT, "scripts")
B.NAR = os.path.join(ROOT, "narration-en" if B.EN else "narration")
B.OUT = os.path.join(ROOT, "out")
B.EXTRA = os.path.join(ROOT, "extra")
B.PREVIEW = os.path.join(ROOT, "preview")
B.SLIDES = os.path.join(ROOT, "preview", "slides")
B.UI = {**B.UI, "brand": f"{B.PRODUCT} " + ("implementation notes" if B.EN else "구현 노트")}


def info_of(slug):
    spec = B.load(slug)
    return {"no": 0, "slug": slug, "part": spec.get("part", "Implementation notes" if B.EN else "구현 설명"),
            "title": spec["title"], "lead": spec.get("lead", ""), "next": None}


B.chapter_info = info_of
B.page_url = lambda slug: B.load(slug).get("url") or C.by_lang(C.cfg("youtube.product_url"), B.L, "")
B.youtube_title = lambda info: (info["title"] if len(info["title"]) <= 100 else info["title"][:99] + "…")


def diagrams(slug):
    """diagrams/<slug>-*.html 을 하나씩 1920×1080 으로 → extra/<slug>-*.png."""
    from playwright.sync_api import sync_playwright
    src = os.path.join(ROOT, "diagrams")
    names = sorted(f for f in os.listdir(src) if f.startswith(slug) and f.endswith(".html"))
    os.makedirs(B.EXTRA, exist_ok=True)
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        p = b.new_page(viewport={"width": B.W, "height": B.H})
        for n in names:
            p.goto("file://" + os.path.join(src, n))
            p.wait_for_timeout(300)
            out = os.path.join(B.EXTRA, n[:-5] + ".png")
            p.screenshot(path=out)
            print("drew", os.path.relpath(out, ROOT))
        b.close()


def stats(slug):
    spec = B.load(slug)
    n = sum(len(s["text"]) for s in spec["scenes"])
    hold = sum(s.get("hold", 0) for s in spec["scenes"])
    print(f"{slug}: {len(spec['scenes'])} scenes, {n} chars, ≈{(n / B.CHARS_PER_SEC + len(spec['scenes']) * (B.LEAD + B.TAIL) + hold) / 60:.1f} min")


if __name__ == "__main__":
    argv = sys.argv[1:]
    if "--voice-id" in argv:  # 그 값은 slug 가 아니다
        del argv[argv.index("--voice-id"):argv.index("--voice-id") + 2]
    args = [a for a in argv if not a.startswith("--")]
    if not args:
        raise SystemExit(__doc__)
    for slug in args:
        if "--diagrams" in sys.argv:
            diagrams(slug)
        elif "--stats" in sys.argv:
            stats(slug)
        elif "--frames" in sys.argv:
            B.frames(slug)
        else:
            B.build(slug)
