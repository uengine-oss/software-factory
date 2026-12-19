"""영상 도구 공용 설정(Python 쪽) — 프로젝트 루트 · .env · video.config.json · 글꼴 · 영상 폴더.
edit.py · build.py · explain.py · narrate.py · upload.py 가 쓴다. 같은 규칙의 Node 판이 config.mjs 다(둘을 함께 고친다).

프로젝트 루트: $CLAUDE_PROJECT_DIR, 없으면 이 폴더에서 위로 올라가 .claude/ 를 가진 첫 폴더.
값: 프로세스 환경변수가 먼저, 다음이 <루트>/.env (VIDEO_ENV_FILE 로 바꿀 수 있다). 값은 출력하지 않는다.
설정: 이 폴더의 video.config.json (VIDEO_CONFIG 로 바꿀 수 있다). 없으면 기본값만 쓴다 — video.config.example.json 참고.
글꼴(자막 · 카드): 설정 font 또는 VIDEO_FONT → Pretendard(macOS 설치본) → Apple SD Gothic Neo → fc-match 가 고른 한국어 글꼴 →
흔한 리눅스 · 윈도 한국어 글꼴 → Pillow 기본 글꼴(한글이 안 나온다 — 경고를 낸다).
"""
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def _find_root():
    env = os.environ.get("CLAUDE_PROJECT_DIR")
    if env and os.path.isdir(env):
        return os.path.abspath(env)
    d = HERE
    while True:
        if os.path.isdir(os.path.join(d, ".claude")):
            return d
        up = os.path.dirname(d)
        if up == d:
            return os.getcwd()
        d = up


ROOT = _find_root()


def env_file():
    return os.environ.get("VIDEO_ENV_FILE") or os.path.join(ROOT, ".env")


def unset(v):
    """비었거나 아직 <자리표시자> 인 값."""
    return not v or bool(re.fullmatch(r"\s*<.*>\s*", str(v)))


_ENV = None


def _parse_env(path):
    out = {}
    with open(path, encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            m = re.match(r"^(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$", line)
            if not m:
                continue
            v = m.group(2).strip()
            if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
                v = v[1:-1]
            out[m.group(1)] = v
    return out


def env(name, default=None):
    """환경변수 → .env 순서로 읽는다. 비었거나 <자리표시자> 면 default. (값을 출력하지 말 것)"""
    global _ENV
    v = os.environ.get(name)
    if not unset(v):
        return v
    if _ENV is None:
        _ENV = _parse_env(env_file()) if os.path.exists(env_file()) else {}
    v = _ENV.get(name)
    return default if unset(v) else v


_CFG = None


def config():
    global _CFG
    if _CFG is None:
        f = os.environ.get("VIDEO_CONFIG") or os.path.join(HERE, "video.config.json")
        _CFG = json.load(open(f, encoding="utf-8")) if os.path.exists(f) else {}
    return _CFG


def cfg(key, default=None):
    """cfg("chapters.docs_url") — 점으로 나눈 경로. 없거나 null · "" 이면 default."""
    v = config()
    for k in key.split("."):
        if isinstance(v, dict) and k in v:
            v = v[k]
        else:
            return default
    return default if v is None or v == "" else v


def by_lang(v, lang, default=None):
    """{"ko": …, "en": …} 이면 그 언어 것(없으면 ko), 문자열이면 그대로."""
    if isinstance(v, dict):
        v = v.get(lang, v.get("ko"))
    return default if v is None or v == "" else v


def from_root(p):
    """프로젝트 루트 기준 경로(절대 경로 · ~ 는 그대로)."""
    if not p:
        return p
    p = os.path.expanduser(p)
    return p if os.path.isabs(p) else os.path.normpath(os.path.join(ROOT, p))


def videos_dir():
    return from_root(os.environ.get("VIDEO_DIR") or cfg("videos_dir", "demo/product"))


def video_dir(slug):
    """영상 폴더: 경로(절대 · ./ · ../ · / 가 든 것)면 그대로, 아니면 <videos_dir>/<slug>, 거기 없고 examples/<slug> 가 있으면 그것."""
    if os.path.isabs(slug) or slug.startswith((".", "~")) or "/" in slug:
        return os.path.abspath(os.path.expanduser(slug))
    d = os.path.join(videos_dir(), slug)
    if os.path.isdir(d):
        return d
    ex = os.path.join(HERE, "examples", slug)
    return ex if os.path.isdir(ex) else d


def rate(lang):
    """추정 나레이션 속도(글자/초). 목소리마다 다르니 한 번 재서 설정 rates 에 적는다."""
    return float((cfg("rates", {}) or {}).get(lang, {"ko": 8.5, "en": 14.9}.get(lang, 12.0)))


def voice_id(lang):
    """ElevenLabs 목소리 — EDIT_VOICE(한 번만 다른 목소리) → 영어면 ELEVENLABS_VOICE_ID_EN → ELEVENLABS_VOICE_ID."""
    return env("EDIT_VOICE") or (env("ELEVENLABS_VOICE_ID_EN") if lang == "en" else None) or env("ELEVENLABS_VOICE_ID")


# ---------------------------------------------------------------- 글꼴

_FONT_CANDIDATES = [
    "~/Library/Fonts/Pretendard-SemiBold.otf",
    "/Library/Fonts/Pretendard-SemiBold.otf",
    "/System/Library/Fonts/AppleSDGothicNeo.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf",
    "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
    "C:/Windows/Fonts/malgunbd.ttf",
    "C:/Windows/Fonts/malgun.ttf",
]
_FONT = None


def font_path():
    """자막 · 카드 글꼴 파일. 없으면 None(Pillow 기본 글꼴)."""
    global _FONT
    if _FONT is not None:
        return _FONT or None
    for p in [cfg("font"), env("VIDEO_FONT")] + _FONT_CANDIDATES[:3]:
        if p and os.path.exists(os.path.expanduser(p)):
            _FONT = os.path.expanduser(p)
            return _FONT
    if shutil.which("fc-match"):
        try:
            p = subprocess.run(["fc-match", "-f", "%{file}", "sans-serif:lang=ko"], capture_output=True, text=True, timeout=10).stdout.strip()
            if p and os.path.exists(p):
                _FONT = p
                return _FONT
        except Exception:  # noqa: BLE001
            pass
    for p in _FONT_CANDIDATES[3:]:
        if os.path.exists(p):
            _FONT = p
            return _FONT
    _FONT = ""
    print("  ! 한국어 글꼴을 찾지 못해 Pillow 기본 글꼴을 씁니다(한글 자막이 네모로 나온다) — video.config.json 의 font 에 글꼴 파일 경로를 적으세요",
          file=sys.stderr)
    return None


def font(size):
    from PIL import ImageFont
    p = font_path()
    if p:
        return ImageFont.truetype(p, size)
    try:
        return ImageFont.load_default(size=size)  # Pillow 10.1 이상
    except TypeError:
        return ImageFont.load_default()
