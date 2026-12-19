#!/usr/bin/env python3
"""장 영상 엔진 — 그림 + 나레이션 + 자막으로 만드는 설명 영상. scripts/<slug>.json → out/<NN>-<slug>.mp4 (+ .srt · .json · .jpg)
튜토리얼 장 영상(tutorial-video-studio)이 직접 쓰고, 구현 설명 영상(explain.py)이 빌려 쓴다.

    python3 build.py --stats                        # 대본마다 장면 · 글자 수 · 추정 길이
    python3 build.py --needs                        # 대본이 쓰는데 아직 없는 그림
    python3 build.py --frames <slug> [...]          # 장면 그림만(무료) → <chapters_dir>/capture/preview/<slug>/sNN-k.png
    python3 build.py --narrate <slug>|all           # 나레이션만(ElevenLabs, 유료) — 글이 같으면 다시 쓴다
    python3 build.py <slug> [...] | all             # 나레이션 + 영상 → out/<NN>-<slug>.mp4 · .srt · .json · .jpg
    python3 build.py --upload                       # out/videos.json(유튜브 업로드 목록) · out/youtube.md · out/upload/<제목>.mp4

--en 이면 영문판(scripts-en/ · narration-en/ · out-en/ · 영문 그림 · ELEVENLABS_VOICE_ID_EN). --voice-id <id> 로 목소리를 바꾼다.
--allow-ko: 영문 그림이 없는 자리에 한국어 그림을 넣어 렌더(시험용 — 화면에 「KO」 띠, 업로드 목록에서 빠진다).

폴더 · 주소 · 그림 위치는 video.config.json 의 chapters_dir · product · chapters.* (README.md, video.config.example.json).
scripts/<slug>.json = {"title"?, "lead"?, "part"?, "no"?, "say": {읽는 말: 자막 글자}, "placeholders": [...], "scenes": [{"show": [...], "text": "...", "hold": 4}]}
"text" 는 나레이션이자, 문장마다 자막이다. "say" 는 자막만 바꾼다(소리 나는 대로 쓴 말 → 표기). "placeholders" 는 사람이 볼 메모.
title · lead 가 없으면 튜토리얼 원문(chapters.src/<slug>.md 의 "# 제목" · "> 요약")에서, 순서 · 부는 chapters.order_file 에서.
"show" 의 그림은 장면 길이를 고르게 나눠 보여 준다:
  "@title"                     장 제목 카드(번호 · 부 · 제목 · 요약)
  "@next"                      다음 장 안내 카드(부록 바로 앞 장은 부록으로, 마지막 장은 튜토리얼 처음으로)
  "tut:<이름>[@x0,y0,x1,y1]"   튜토리얼 그림 chapters.tut_images/<이름>(.webp|.png) — @ 는 0~1 비율로 잘라 크게
  "img:<경로>"                 개념도 chapters.images/<경로> (--en 이면 <폴더>/en/<파일> 이 있으면 그것)
  "cap:<파일>[@x0,y0,x1,y1]"   따로 찍은 화면 chapters.extra/<파일>
  "demo:<폴더>:<장면>"         시연 녹화의 장면 마지막 프레임 chapters.demo_root/<폴더>/capture(-en)/frames.json
  {"slide": {"title", "md"}}   튜토리얼 모양 슬라이드(markdown: 표 8줄 · 코드 10줄 이하)
장면의 "hold": 초 — 나레이션 뒤 그만큼 더 보여 준다(확인 문제처럼 생각할 자리).
제품에만 있는 그림 종류(예: 질의 콘솔 화면을 찍어 입력칸 · 결과를 확대)가 필요하면 picture() 에 한 갈래를 더한다.
렌더는 그림이 하나라도 없거나 슬라이드가 넘치면 유료 호출 전에 멈춘다.
"""
import base64
import hashlib
import html
import json
import os
import re
import subprocess
import sys

import markdown
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import videocfg as C  # noqa: E402

EN = "--en" in sys.argv
L = "en" if EN else "ko"
ALLOW_KO = "--allow-ko" in sys.argv
CH = C.cfg("chapters", {}) or {}
PRODUCT = C.cfg("product", "<YOUR_PRODUCT>")
BASE = C.from_root(os.environ.get("CHAPTERS_DIR") or C.cfg("chapters_dir", "demo/chapters"))
SCRIPTS = os.path.join(BASE, "scripts-en" if EN else "scripts")
NAR = os.path.join(BASE, "narration-en" if EN else "narration")
OUT = os.path.join(BASE, "out-en" if EN else "out")
PREVIEW = os.path.join(BASE, "capture", "preview-en" if EN else "preview")
SLIDES = os.path.join(BASE, "capture", "slides")
EXTRA = C.from_root(C.by_lang(CH.get("extra"), L)) or os.path.join(BASE, "capture", "extra-en" if EN else "extra")
TUT_KO = C.from_root(C.by_lang(CH.get("tut_images"), "ko"))
TUT_EN = C.from_root(C.by_lang(CH.get("tut_images"), "en"))
IMAGES = C.from_root(CH.get("images")) or os.path.join(BASE, "capture", "images")
SRC = C.from_root(C.by_lang(CH.get("src"), L))
DEMO_ROOT = C.from_root(CH.get("demo_root") or "demo")
DEMO_CAPTURE = "capture-en" if EN else "capture"
LOGO = C.from_root(CH.get("logo"))
ORDER_FILE = C.from_root(CH.get("order_file")) or os.path.join(BASE, "chapters.json")
DOCS_URL = C.by_lang(CH.get("docs_url"), L, "")
LINKS = C.by_lang(CH.get("links"), L, "")
APPENDIX = CH.get("appendix_part", "부록")
PARTS_EN = CH.get("parts_en", {}) or {}
ACCENT, ACCENT2 = CH.get("accent", "#2563eb"), CH.get("accent2", "#7c6cf0")
W, H = 1920, 1080
LEAD, TAIL = 0.3, 0.7
CHARS_PER_SEC = C.rate(L)
UI = ({"brand": f"{PRODUCT} Tutorial", "chapter": "Chapter {n}", "next": "Next chapter", "done": "Well done",
       "appendix": "Appendix", "home": "Back to the tutorial"} if EN else
      {"brand": f"{PRODUCT} 튜토리얼", "chapter": "{n}장", "next": "다음 장", "done": "수고하셨습니다",
       "appendix": "부록", "home": "튜토리얼 처음으로"})
UI.update((CH.get("ui") or {}).get(L, {}))
TITLE_FORMAT = C.by_lang(CH.get("title_format"), L) or (
    "{product} Tutorial {no:02d} · {title}" if EN else "{product} 튜토리얼 {no:02d}장 · {title}")
INTRO_NAME = "Introduction" if EN else "소개"
# 모든 장에 쓰는 「읽는 말 → 자막 글자」(장의 "say" 가 덧붙는다, 긴 것부터 바꾼다)
SAY = (CH.get("say") or {}).get(L, {})


def voice_id():
    if "--voice-id" in sys.argv:
        return sys.argv[sys.argv.index("--voice-id") + 1]
    return C.voice_id(L)


# ---------------------------------------------------------------- 장 순서 · 원문

def chapters():
    """[(slug, 부)] 순서대로 — 장 번호 = 자리(첫 장 = 0장). order_file 이 없으면 대본 파일 이름 순서."""
    if os.path.exists(ORDER_FILE):
        rows = json.load(open(ORDER_FILE, encoding="utf-8"))
        return [(r["slug"], r.get("part", "")) if isinstance(r, dict) else (r[0], r[1] if len(r) > 1 else "") for r in rows]
    if not os.path.isdir(SCRIPTS):
        return []
    return [(f[:-5], "") for f in sorted(os.listdir(SCRIPTS)) if f.endswith(".json")]


def plain(md):
    md = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", md)
    return md.replace("**", "").replace("`", "").strip()


def source_md(slug):
    p = os.path.join(SRC, f"{slug}.md") if SRC else None
    return open(p, encoding="utf-8").read() if p and os.path.exists(p) else ""


def title_of(slug):
    m = re.search(r"^# (.+)$", source_md(slug), re.M)
    if m:
        return m.group(1).strip()
    p = os.path.join(SCRIPTS, f"{slug}.json")
    return (json.load(open(p, encoding="utf-8")).get("title") if os.path.exists(p) else None) or slug


def chapter_info(slug):
    spec = load(slug) if os.path.exists(os.path.join(SCRIPTS, f"{slug}.json")) else {}
    order = chapters()
    slugs = [s for s, _ in order]
    i = slugs.index(slug) if slug in slugs else None
    md = source_md(slug)
    lead = spec.get("lead") or plain((re.search(r"^> (.+)$", md, re.M) or [None, ""])[1])
    part = spec.get("part") or (order[i][1] if i is not None else "")
    nxt = None
    if i is not None and i + 1 < len(order):
        s2, part2 = order[i + 1]
        # 부록 바로 앞 장은 부록 전체를 가리킨다
        if part2 == APPENDIX and order[i][1] != APPENDIX:
            nxt = {"appendix": True, "slug": s2}
        else:
            nxt = {"no": i + 1, "slug": s2, "title": title_of(s2)}
    return {"no": spec.get("no", i if i is not None else 0), "slug": slug, "part": PARTS_EN.get(part, part) if EN else part,
            "title": spec.get("title") or title_of(slug), "lead": lead, "next": nxt}


def page_url(slug):
    if not DOCS_URL:
        return ""
    return DOCS_URL if slug == "index" else f"{DOCS_URL}{slug}.html"


# ---------------------------------------------------------------- 슬라이드 (HTML → PNG)

def logo():
    if not LOGO or not os.path.exists(LOGO):
        return ""
    kind = "svg+xml" if LOGO.endswith(".svg") else "png" if LOGO.endswith(".png") else "jpeg"
    with open(LOGO, "rb") as f:
        return f"data:image/{kind};base64," + base64.b64encode(f.read()).decode()


CSS = """
:root { --fg:#1d2129; --dim:#555d6b; --mute:#8a92a0; --line:#e3e6eb; --panel:#f6f7f9; --accent:%(accent)s; --accent-soft:#eef2fb;
  --purple:%(accent2)s; --code-bg:#f4f5f7; }
* { box-sizing: border-box; }
html, body { margin:0; width:1920px; height:1080px; overflow:hidden; background:#fff; color:var(--fg);
  font-family: "Pretendard Variable", Pretendard, -apple-system, "Apple SD Gothic Neo", "Noto Sans KR", "Malgun Gothic", sans-serif; word-break: keep-all; }
.bar { position:absolute; top:0; left:0; right:0; height:96px; display:flex; align-items:center; gap:18px; padding:0 72px;
  border-bottom:1px solid var(--line); color:var(--mute); font-size:26px; font-weight:600; }
.bar img { width:44px; height:44px; }
.bar b { color:var(--fg); }
.bar .ch { margin-left:auto; color:var(--accent); max-width:900px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
main { position:absolute; top:96px; left:0; right:0; bottom:190px; padding:52px 120px 0; display:flex; flex-direction:column; }
h1 { margin:0 0 32px; font-size:58px; line-height:1.25; letter-spacing:-0.5px; }
.md { font-size:37px; line-height:1.55; color:#2a2f38; }
.md p { margin:0 0 22px; }
.md ul, .md ol { margin:0 0 20px; padding-left:46px; } .md li { margin:8px 0; }
.md strong { color:var(--fg); }
.md code { font-family: Menlo, Consolas, "Apple SD Gothic Neo", monospace; font-size:.84em; background:var(--code-bg); border-radius:8px; padding:2px 10px; }
.md pre { margin:0 0 24px; background:var(--code-bg); border:1px solid var(--line); border-radius:16px; padding:24px 34px; white-space:pre-wrap; }
.md pre code { background:none; padding:0; font-size:30px; line-height:1.5; }
.md table { border-collapse:collapse; font-size:31px; margin:0 0 24px; }
.md th, .md td { border-bottom:1px solid var(--line); padding:13px 24px; text-align:left; vertical-align:top; }
.md th { background:var(--panel); font-weight:700; }
.md blockquote { margin:0 0 22px; padding:18px 30px; border-left:8px solid var(--accent); background:var(--accent-soft); border-radius:0 14px 14px 0; }
.md blockquote p { margin:0; }
.card { position:absolute; inset:0; display:flex; flex-direction:column; justify-content:center; padding:0 170px 110px; }
.card .brand { display:flex; align-items:center; gap:22px; font-size:34px; font-weight:700; color:var(--dim); margin-bottom:64px; }
.card .brand img { width:84px; height:84px; }
.card .part { font-size:34px; font-weight:700; color:var(--accent); margin-bottom:18px; }
.card h1 { font-size:88px; margin:0 0 34px; }
.card h1.long { font-size:74px; }
.card h1 .no { color:var(--purple); margin-right:26px; }
.card .lead { font-size:var(--lead, 40px); line-height:1.55; color:var(--dim); max-width:1560px; }
.card .url { margin-top:56px; font-size:34px; color:var(--accent); font-weight:600; }
.card::after { content:""; position:absolute; left:0; right:0; bottom:0; height:16px; background:linear-gradient(90deg, var(--accent), var(--purple)); }
"""


def slide_html(info, kind, data):
    mark = logo()
    img = f'<img src="{mark}">' if mark else ""
    no = UI["chapter"].format(n=info["no"]) if info["no"] else ""  # 0장(소개)은 번호 없이
    brand = f'<div class="brand">{img}{html.escape(UI["brand"])}</div>'
    nxt = info.get("next")
    if kind == "title":
        lead = info["lead"]
        size = 40 if len(lead) <= 250 else 36 if len(lead) <= 340 else 32
        long_title = " long" if len(info["title"]) > 46 else ""
        body = f"""<div class="card">{brand}
          <div class="part">{html.escape(info['part'])}</div>
          <h1 class="t{long_title}">{f'<span class="no">{no}</span>' if no else ""}{html.escape(info['title'])}</h1>
          <div class="lead" style="--lead:{size}px">{html.escape(lead)}</div></div>"""
    elif kind == "next" and nxt and nxt.get("appendix"):
        body = f"""<div class="card">{brand}<div class="part">{UI["done"]}</div>
          <h1>{html.escape(UI["appendix"])}</h1><div class="url">{page_url(nxt['slug'])}</div></div>"""
    elif kind == "next" and not nxt:  # 마지막 장
        body = f"""<div class="card">{brand}<div class="part">{UI["done"]}</div>
          <h1>{html.escape(UI["home"])}</h1><div class="url">{DOCS_URL}</div></div>"""
    elif kind == "next":
        long_title = " long" if len(nxt["title"]) > 46 else ""
        body = f"""<div class="card">{brand}<div class="part">{UI["next"]}</div>
          <h1 class="t{long_title}"><span class="no">{UI["chapter"].format(n=nxt['no'])}</span>{html.escape(nxt['title'])}</h1>
          <div class="url">{page_url(nxt['slug'])}</div></div>"""
    elif kind == "missing":
        body = f"""<div class="bar">{img}<b>{html.escape(UI["brand"])}</b></div>
          <main><h1>(missing picture)</h1><div class="md"><p><code>{html.escape(data)}</code></p></div></main>"""
    else:
        md = markdown.markdown(data.get("md", ""), extensions=["tables", "fenced_code", "codehilite"],
                               extension_configs={"codehilite": {"noclasses": True, "pygments_style": "friendly"}})
        body = f"""<div class="bar">{img}<b>{html.escape(UI["brand"])}</b>{html.escape(info['part'])}
          <span class="ch">{no} {html.escape(info['title'])}</span></div>
          <main><h1>{html.escape(data.get('title', ''))}</h1><div class="md">{md}</div></main>"""
    css = CSS % {"accent": ACCENT, "accent2": ACCENT2}
    return f"<!doctype html><html lang={L}><head><meta charset=utf-8><style>{css}</style></head><body>{body}</body></html>"


OVERFLOW_JS = """() => {
  const m = document.querySelector('main');
  if (m) return [m.scrollHeight - m.clientHeight, m.scrollWidth - m.clientWidth];
  const kids = [...document.querySelectorAll('.card > *')].map(e => e.getBoundingClientRect());
  const top = Math.min(...kids.map(r => r.top)), bottom = Math.max(...kids.map(r => r.bottom));
  return [Math.max(0, bottom - (1080 - 40)) + Math.max(0, 30 - top), 0];
}"""


class Slides:
    """슬라이드를 브라우저 하나로 PNG 로 그린다. 같은 HTML 은 다시 그리지 않는다. 넘침은 모아 둔다."""

    def __init__(self):
        self.pw = self.browser = self.page = None
        self.overflows = []

    def png(self, doc, label=""):
        os.makedirs(SLIDES, exist_ok=True)
        path = os.path.join(SLIDES, hashlib.sha256(doc.encode()).hexdigest()[:16] + ".png")
        meta = path[:-4] + ".overflow"
        if not os.path.exists(path):
            if not self.page:
                from playwright.sync_api import sync_playwright
                self.pw = sync_playwright().start()
                self.browser = self.pw.chromium.launch()
                self.page = self.browser.new_page(viewport={"width": W, "height": H})
            self.page.set_content(doc, wait_until="load")
            dy, dx = self.page.evaluate(OVERFLOW_JS)
            if dy > 4 or dx > 4:
                open(meta, "w").write(f"{dy:.0f} {dx:.0f}")
            elif os.path.exists(meta):
                os.remove(meta)
            self.page.screenshot(path=path)
        if os.path.exists(meta):
            dy, dx = open(meta).read().split()
            msg = f"slide overflows by {dy}px down / {dx}px across: {label}"
            print(f"  ! {msg}")
            self.overflows.append(msg)
        return Image.open(path).convert("RGB")

    def close(self):
        if self.browser:
            self.browser.close()
            self.pw.stop()


# ---------------------------------------------------------------- 그림

def edge_colour(im):
    return im.getpixel((2, im.height - 3))


def fit(im, box_w, box_h, bg, top=None, max_scale=None):
    """비율을 지켜 상자 안에(작으면 max_scale 까지 키운다). top 이 없으면 세로 가운데."""
    s = min(box_w / im.width, box_h / im.height)
    if max_scale:
        s = min(s, max_scale)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    canvas = Image.new("RGB", (W, H), bg)
    canvas.paste(im, ((W - im.width) // 2, (H - im.height) // 2 if top is None else top))
    return canvas


def screen(im):
    """창 전체 화면: 프레임에 들어가는 만큼 크게, 잘리지 않게(자막은 아래에 겹친다)."""
    return fit(im, W, H, edge_colour(im))


def detail(im):
    """화면의 일부: 자막 자리 위로 크게(최대 2.6배)."""
    s = min((W - 80) / im.width, (H - 230) / im.height, 2.6)
    h = round(im.height * s)
    return fit(im, W - 80, H - 230, edge_colour(im), top=max(30, round((H - 190 - h) / 2)), max_scale=2.6)


def crop(im, box):
    x0, y0, x1, y1 = (float(v) for v in box.split(","))
    return im.crop((round(x0 * im.width), round(y0 * im.height), round(x1 * im.width), round(y1 * im.height)))


def banner(pic, text):
    """영문 그림이 아직 없어 한국어 그림을 대신 넣은 프레임 표시."""
    d = ImageDraw.Draw(pic, "RGBA")
    f = C.font(34)
    w = d.textlength(text, font=f)
    d.rounded_rectangle((30, 26, 30 + w + 40, 26 + 62), radius=12, fill=(192, 57, 43, 235))
    d.text((50, 36), text, font=f, fill=(255, 255, 255, 255))
    return pic


class Missing(Exception):
    pass


def tut_path(folder, name):
    if not folder:
        return None
    if os.path.splitext(name)[1]:
        return os.path.join(folder, name)
    for ext in (".webp", ".png", ".jpg"):
        p = os.path.join(folder, name + ext)
        if os.path.exists(p):
            return p
    return os.path.join(folder, name + ".webp")


def tutorial_picture(ref, fallback):
    name, _, box = ref.partition("@")
    en, ko = tut_path(TUT_EN, name), tut_path(TUT_KO, name)
    path = en if EN else ko
    stand_in = False
    if not path or not os.path.exists(path):
        if not (EN and fallback and ko and os.path.exists(ko)):
            raise Missing(f"tut:{name} — no {path or '(chapters.tut_images 를 설정하세요)'}")
        path, stand_in = ko, True
    im = Image.open(path).convert("RGB")
    if box:
        pic = detail(crop(im, box))
    else:
        pic = screen(im) if im.width >= 1400 else detail(im)
    return banner(pic, f"KO stand-in · English capture missing: {name}") if stand_in else pic


def homepage_picture(rel, fallback):
    path = os.path.join(IMAGES, rel)
    if EN:
        en = os.path.join(IMAGES, os.path.dirname(rel), "en", os.path.basename(rel))
        if os.path.exists(en):
            path = en
        elif not fallback:
            raise Missing(f"img:{rel} — no English version {en}")
    if not os.path.exists(path):
        raise Missing(f"img:{rel} — no {path}")
    im = Image.open(path).convert("RGB")
    return fit(im, W - 200, H - 260, (255, 255, 255), top=60)


def demo_picture(folder, scene):
    """시연 녹화 <demo_root>/<폴더>/capture(-en)/frames.json 의 장면 마지막 프레임.
    frames.json = {"<장면>": {"frames": [{"full": "<그림>"} 또는 {"strip": "<탭 막대>", "tab": "<탭 내용>"}, …]}, …}"""
    cdir = os.path.join(DEMO_ROOT, folder, DEMO_CAPTURE)
    try:
        fr = json.load(open(os.path.join(cdir, "frames.json")))[scene]["frames"][-1]
    except (FileNotFoundError, KeyError) as e:
        raise Missing(f"demo:{folder}:{scene} — {e}")
    if fr.get("tab"):
        strip = Image.open(os.path.join(cdir, fr["strip"])).convert("RGB")
        tab = Image.open(os.path.join(cdir, fr["tab"])).convert("RGB")
        im = Image.new("RGB", (tab.width, strip.height + tab.height))
        im.paste(strip, (0, 0)); im.paste(tab, (0, strip.height))
    else:
        im = Image.open(os.path.join(cdir, fr["full"])).convert("RGB")
    return screen(im)


def captured_picture(ref):
    name, _, box = ref.partition("@")
    path = os.path.join(EXTRA, name)
    if not os.path.exists(path):
        raise Missing(f"cap:{name} — no {path}")
    im = Image.open(path).convert("RGB")
    return detail(crop(im, box)) if box else screen(im)


def picture(item, info, slides, fallback=False):
    if isinstance(item, dict):
        return slides.png(slide_html(info, "slide", item["slide"]), item["slide"].get("title", ""))
    if item == "@title":
        return slides.png(slide_html(info, "title", None), "@title")
    if item == "@next":
        return slides.png(slide_html(info, "next", None), "@next")
    kind, rest = item.split(":", 1)
    if kind == "tut":
        return tutorial_picture(rest, fallback)
    if kind == "img":
        return homepage_picture(rest, fallback)
    if kind == "cap":
        return captured_picture(rest)
    if kind == "demo":
        return demo_picture(*rest.split(":"))
    raise SystemExit(f"unknown picture: {item}")


# ---------------------------------------------------------------- 자막

def sentences(text):
    return [p for p in re.split(r"(?<=[.?!])\s+(?=[A-Z0-9\"“‘'(가-힣])", text.strip()) if p]


def chunks(sentence, limit=150):
    """긴 문장은 쉼표 · 쌍반점 · 줄표 뒤에서 나눠 자막 여러 개로."""
    if len(sentence) <= limit:
        return [sentence]
    parts = re.split(r"(?<=[,;:])\s+|\s+(?=— )", sentence)
    out, cur = [], ""
    for p in parts:
        if cur and len(cur) + 1 + len(p) > limit:
            out.append(cur); cur = p
        else:
            cur = f"{cur} {p}".strip()
    if cur:
        out.append(cur)
    return out


def wrap(draw, text, fnt, width):
    lines, cur = [], ""
    for word in text.split(" "):
        test = (cur + " " + word).strip()
        if draw.textlength(test, font=fnt) <= width:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def compose(base, caption):
    img = base.copy()
    if caption:
        d = ImageDraw.Draw(img, "RGBA")
        f = C.font(40)
        lines = wrap(d, caption, f, 1560)
        lh = 56
        box_h = lh * len(lines) + 34
        y0 = H - 54 - box_h
        widest = max(d.textlength(l, font=f) for l in lines)
        d.rounded_rectangle(((W - widest) / 2 - 32, y0, (W + widest) / 2 + 32, y0 + box_h), radius=14, fill=(8, 10, 14, 210))
        for i, l in enumerate(lines):
            tw = d.textlength(l, font=f)
            d.text(((W - tw) / 2, y0 + 17 + i * lh), l, font=f, fill=(240, 244, 248, 255))
    return img


def fmt_srt(t):
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def written(text, say):
    forms = {**SAY, **say}
    for spoken in sorted(forms, key=len, reverse=True):
        text = text.replace(spoken, forms[spoken])
    return text


def captions(text, say):
    """장면의 자막 조각 [(읽는 조각, 쓰는 조각)] — 시간은 읽는 글자 수로 나눈다."""
    return [(c, written(c, say)) for s in sentences(text) for c in chunks(s)]


# ---------------------------------------------------------------- 영상

def load(slug):
    return json.load(open(os.path.join(SCRIPTS, f"{slug}.json"), encoding="utf-8"))


def narrate(slug, scenes):
    d = os.path.join(NAR, slug)
    os.makedirs(d, exist_ok=True)
    script = os.path.join(d, "narration.json")
    json.dump([{"scene": i + 1, "text": s["text"]} for i, s in enumerate(scenes)], open(script, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    cmd = [sys.executable, os.path.join(HERE, "narrate.py"), "--script", script, "--out-dir", d, "--lang", L]
    if "--voice-id" in sys.argv:
        cmd += ["--voice-id", voice_id()]
    subprocess.run(cmd, check=True)
    return {x["scene"]: x for x in json.load(open(os.path.join(d, "durations.json")))}


def frames(slug):
    """대본의 그림마다 첫 자막을 얹어 → <preview>/<slug>/sNN-k.png (무료)."""
    info, spec = chapter_info(slug), load(slug)
    pdir = os.path.join(PREVIEW, slug)
    os.makedirs(pdir, exist_ok=True)
    for f in os.listdir(pdir):
        os.remove(os.path.join(pdir, f))
    slides, missing = Slides(), []
    try:
        for i, sc in enumerate(spec["scenes"], 1):
            caps = captions(sc["text"], spec.get("say", {}))
            for k, item in enumerate(sc["show"]):
                try:
                    pic = picture(item, info, slides, fallback=True)
                except Missing as e:
                    missing.append(str(e))
                    pic = slides.png(slide_html(info, "missing", str(e)))
                # 그림 k 와 함께 나오는 자막(그림은 장면을 고르게 나눈다)
                cap = caps[min(len(caps) - 1, k * len(caps) // len(sc["show"]))][1] if caps else ""
                compose(pic, cap).save(os.path.join(pdir, f"s{i:02d}-{k}.png"))
    finally:
        slides.close()
    print(f"{slug}: {pdir}  ({len(missing)} missing, {len(slides.overflows)} overflowing)")
    for m in missing:
        print(f"  - missing {m}")
    return missing, slides.overflows


def check_pictures(slug, info, spec):
    """유료 나레이션 전에: 그림이 모두 있어야 한다(영문판은 --allow-ko 가 아니면 영문 그림)."""
    slides, missing = Slides(), []
    try:
        for sc in spec["scenes"]:
            for item in sc["show"]:
                try:
                    picture(item, info, slides, fallback=ALLOW_KO)
                except Missing as e:
                    missing.append(str(e))
    finally:
        slides.close()
    if missing or slides.overflows:
        raise SystemExit(f"{slug}: not rendered —\n  " + "\n  ".join(missing + slides.overflows)
                         + ("\n  (--allow-ko renders with Korean stand-ins for a test)" if missing and EN else ""))


def build(slug):
    info, spec = chapter_info(slug), load(slug)
    scenes, say = spec["scenes"], spec.get("say", {})
    check_pictures(slug, info, spec)
    durs = narrate(slug, scenes)
    seg = os.path.join(OUT, "segments", slug)
    os.makedirs(seg, exist_ok=True)
    for f in os.listdir(seg):
        os.remove(os.path.join(seg, f))
    concat, srt, audio, t = [], [], [], 0.0
    slides = Slides()
    try:
        for i, sc in enumerate(scenes, 1):
            dur = durs[i]["duration"]
            length = LEAD + dur + TAIL + sc.get("hold", 0)
            bases = [picture(s, info, slides, fallback=ALLOW_KO) for s in sc["show"]]
            caps = captions(sc["text"], say)
            total = sum(len(s) for s, _ in caps) or 1
            cuts, c = [], LEAD
            for s, w in caps:
                span = dur * len(s) / total
                cuts.append((c, c + span, w)); c += span
            srt += [(t + a, t + b, s) for a, b, s in cuts]
            fspan = length / len(bases)
            marks = sorted({0.0, length} | {k * fspan for k in range(len(bases))} | {a for a, _, _ in cuts} | {b for _, b, _ in cuts})
            for k in range(len(marks) - 1):
                a, b = marks[k], marks[k + 1]
                if b - a < 0.02:
                    continue
                mid = (a + b) / 2
                base = bases[min(len(bases) - 1, int(mid // fspan))]
                capt = next((s for x, y, s in cuts if x <= mid < y), "")
                name = f"s{i:02d}-{k:03d}.png"
                compose(base, capt).save(os.path.join(seg, name), compress_level=1)
                concat.append((name, b - a))
            audio.append((os.path.join(NAR, slug, durs[i]["file"]), LEAD, length - LEAD - dur))
            t += length
    finally:
        slides.close()
    with open(os.path.join(seg, "list.txt"), "w", encoding="utf-8") as f:
        for name, d in concat:
            f.write(f"file '{name}'\nduration {d:.3f}\n")
        f.write(f"file '{concat[-1][0]}'\n")
    filt, inputs = [], []
    for k, (wav, lead, tail) in enumerate(audio):
        inputs += ["-i", wav]
        filt.append(f"[{k}:a]adelay={int(lead * 1000)}:all=1,apad=pad_dur={tail:.3f}[a{k}]")
    filt.append("".join(f"[a{k}]" for k in range(len(audio))) + f"concat=n={len(audio)}:v=0:a=1[aout]")
    wav = os.path.join(seg, "narration.wav")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(filt), "-map", "[aout]",
                    "-ar", "44100", "-ac", "1", wav], check=True)
    os.makedirs(OUT, exist_ok=True)
    base = os.path.join(OUT, f"{info['no']:02d}-{slug}")
    with open(base + ".srt", "w", encoding="utf-8") as f:
        for k, (a, b, s) in enumerate(srt, 1):
            f.write(f"{k}\n{fmt_srt(a)} --> {fmt_srt(b)}\n{s}\n\n")
    av = base + "._av.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", os.path.join(seg, "list.txt"),
                    "-i", wav, "-map", "0:v", "-map", "1:a", "-vf", "fps=30,format=yuv420p", "-c:v", "libx264",
                    "-preset", "medium", "-crf", "20", "-c:a", "aac", "-b:a", "160k", av], check=True)
    title = youtube_title(info)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", av, "-i", base + ".srt", "-map", "0", "-map", "1",
                    "-c", "copy", "-c:s", "mov_text", "-metadata:s:s:0", f"language={'eng' if EN else 'kor'}",
                    "-metadata", f"title={title}", base + ".mp4"], check=True)
    os.remove(av)
    thumbnail(info, base + ".jpg")
    json.dump({"slug": slug, "no": info["no"], "title": title, "seconds": round(t, 1), "page": page_url(slug),
               "ko_stand_ins": ALLOW_KO}, open(base + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{slug}: {int(t // 60)}:{int(t % 60):02d} → {base}.mp4")


def thumbnail(info, path):
    """유튜브 썸네일 = 제목 카드."""
    slides = Slides()
    try:
        slides.png(slide_html(info, "title", None)).resize((1280, 720), Image.LANCZOS).save(path, quality=90)
    finally:
        slides.close()


# ---------------------------------------------------------------- 유튜브 업로드 목록

def youtube_title(info):
    """유튜브 제목은 100자까지: 넘으면 장 제목의 「 — 」 앞만, 그래도 넘으면 자른다."""
    name = info["title"] if info["no"] else INTRO_NAME
    fmt = lambda n: TITLE_FORMAT.format(product=PRODUCT, no=info["no"], title=n)
    t = fmt(name)
    if len(t) > 100:
        t = fmt(name.split(" — ")[0])
    return t if len(t) <= 100 else t[:99] + "…"


def youtube_description(info):
    url = page_url(info["slug"])
    head = ("Tutorial: " if EN else "튜토리얼 본문: ") + url if url else ""
    return "\n\n".join(x for x in (info["lead"], "\n".join(y for y in (head, LINKS) if y)) if x)


def upload_name(title):
    return title.replace("/", "∕").replace(":", "꞉")


def upload_sheet():
    """업로드 준비: out/videos.json(…/tutorial-video-studio/scripts/yt/upload.py --manifest 가 읽는 모양),
    out/youtube.md(사람이 볼 제목 · 설명), out/upload/<제목>.mp4(손으로 올릴 때 파일 이름 = 제목, 하드 링크)."""
    up = os.path.join(OUT, "upload")
    os.makedirs(up, exist_ok=True)
    rows, videos = [], []
    for slug, _ in chapters():
        info = chapter_info(slug)
        meta = os.path.join(OUT, f"{info['no']:02d}-{slug}.json")
        if not os.path.exists(meta):
            continue
        m, title = json.load(open(meta, encoding="utf-8")), youtube_title(info)
        thumb = meta[:-5] + ".jpg"
        if not os.path.exists(thumb):
            thumbnail(info, thumb)
        dst = os.path.join(up, upload_name(title) + ".mp4")
        if os.path.exists(dst):
            os.remove(dst)
        os.link(meta[:-5] + ".mp4", dst)
        sec = m["seconds"]
        warn = "  ⚠ rendered with Korean stand-in pictures — not in videos.json" if m.get("ko_stand_ins") else ""
        rows.append(f"## {title}\n\n{'Length' if EN else '길이'} {int(sec // 60)}:{int(sec % 60):02d}{warn}\n\n"
                    f"```\n{youtube_description(info)}\n```\n")
        if not m.get("ko_stand_ins"):
            videos.append({"key": slug, "file": meta[:-5] + ".mp4", "title": title, "description": youtube_description(info),
                           "thumbnail": thumb, "seconds": sec})
    manifest = {"channel": C.cfg("youtube.channel", "<YOUR_YOUTUBE_CHANNEL>"),
                "playlist": C.by_lang(CH.get("playlist"), L) or None, "videos": videos}
    json.dump(manifest, open(os.path.join(OUT, "videos.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    with open(os.path.join(OUT, "youtube.md"), "w", encoding="utf-8") as f:
        f.write(f"# YouTube upload — {PRODUCT} tutorial ({'English' if EN else '한국어'})\n\n"
                f"{os.path.basename(OUT)}/videos.json → tutorial-video-studio/scripts/yt/upload.py --manifest. "
                f"Thumbnails are the .jpg next to each mp4.\n\n" + "\n".join(rows))
    print(f"{len(videos)} videos → {os.path.join(OUT, 'videos.json')}")


# ---------------------------------------------------------------- 길이 · 없는 그림

def stats():
    rows, total = [], 0.0
    for slug, _ in chapters():
        p = os.path.join(SCRIPTS, f"{slug}.json")
        if not os.path.exists(p):
            rows.append((slug, None))
            continue
        spec = load(slug)
        chars = sum(len(s["text"]) for s in spec["scenes"])
        holds = sum(s.get("hold", 0) for s in spec["scenes"])
        sec = chars / CHARS_PER_SEC + len(spec["scenes"]) * (LEAD + TAIL) + holds
        total += sec
        rows.append((slug, (len(spec["scenes"]), chars, sec, len(spec.get("placeholders", [])))))
    for i, (slug, r) in enumerate(rows):
        if r is None:
            print(f"{i:02d} {slug:16s}  (no script)")
        else:
            n, chars, sec, ph = r
            print(f"{i:02d} {slug:16s} {n:3d} scenes {chars:5d} chars  ≈{int(sec // 60)}:{int(sec % 60):02d}  placeholders {ph}")
    print(f"total ≈ {int(total // 60)} min")


def needs():
    """대본이 쓰는데 아직 없는 그림(--en 이면 영문 그림) — 더 찍어야 할 것."""
    total = set()
    for slug, _ in chapters():
        if not os.path.exists(os.path.join(SCRIPTS, f"{slug}.json")):
            continue
        want = []
        for sc in load(slug)["scenes"]:
            for item in sc["show"]:
                if not isinstance(item, str) or item.startswith("@"):
                    continue
                kind, rest = item.split(":", 1)
                name = rest.partition("@")[0]
                if kind == "demo":
                    folder, scene = rest.split(":")
                    fj = os.path.join(DEMO_ROOT, folder, DEMO_CAPTURE, "frames.json")
                    ok = os.path.exists(fj) and scene in json.load(open(fj))
                else:
                    path = {"tut": tut_path(TUT_EN if EN else TUT_KO, name),
                            "cap": os.path.join(EXTRA, name),
                            "img": os.path.join(IMAGES, os.path.dirname(name), "en", os.path.basename(name)) if EN
                            else os.path.join(IMAGES, name)}.get(kind)
                    ok = bool(path) and os.path.exists(path)
                if not ok and f"{kind}:{name}" not in want:
                    want.append(f"{kind}:{name}")
        total |= set(want)
        print(f"{slug:16s} {len(want):2d}  {' '.join(want)}")
    print(f"{len(total)} pictures missing")


def main():
    args = sys.argv[1:]
    if "--voice-id" in args:
        del args[args.index("--voice-id"):args.index("--voice-id") + 2]
    if "--upload" in args:
        return upload_sheet()
    if "--stats" in args:
        return stats()
    if "--needs" in args:
        return needs()
    slugs = [a for a in args if not a.startswith("--")]
    if not slugs:
        raise SystemExit(__doc__)
    if slugs == ["all"]:
        slugs = [s for s, _ in chapters() if os.path.exists(os.path.join(SCRIPTS, f"{s}.json"))]
    for slug in slugs:
        if "--narrate" in args:  # 나레이션만(그림이 아직 없어도) — 영상이 그대로 다시 쓴다
            narrate(slug, load(slug)["scenes"])
        elif "--frames" in args:
            frames(slug)
        else:
            build(slug)


if __name__ == "__main__":
    main()
