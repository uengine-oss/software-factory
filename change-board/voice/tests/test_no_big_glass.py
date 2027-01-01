"""화면 깜빡임 회귀(12-20) — 큰 면 · 말풍선에 backdrop-filter 를 두지 않는다(노트 앱 doc-panel-scroll-flicker 와 같은 원인:
macOS 크롬이 큰 흐림 층을 한 프레임씩 빠뜨려 화면 전체가 하늘만 남고 사라졌다 다시 그려짐). 실제 프레임 수 재기는 tests/e2e/context_flicker_flow.py."""
import re
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "web"


def rules(css: str):
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
        yield [s.strip() for s in m.group(1).split(",")], m.group(2)


def blur_on(selector_pred) -> list[str]:
    hits = []
    for f in ("style.css", "stage.css", "boardpanel.css", "boardview.css", "review.css", "media.css", "dictation.css", "remote.css", "desktop.css"):
        for sels, body in rules((WEB / f).read_text(encoding="utf-8")):
            if re.search(r"backdrop-filter:\s*blur", body) and any(selector_pred(s) for s in sels):
                hits.append(f"{f}: {sels}")
    return hits


def test_chat_bubbles_have_no_backdrop_blur():
    assert not blur_on(lambda s: s == ".line" or s.startswith(".line.")), "말풍선마다 흐림 층을 만들지 않는다"


def test_big_panels_override_glass_to_none():
    css = (WEB / "style.css").read_text(encoding="utf-8")
    m = re.search(r"\.glass\.bp,\s*\.glass\.stage\s*\{([^}]*)\}", css)
    assert m and "backdrop-filter: none" in m.group(1), "보드 패널 · 무대의 유리(.glass)를 끈다"
    assert not blur_on(lambda s: s in (".bp", ".stage", ".log", ".app"))


def test_stage_does_not_start_from_transparent():
    css = (WEB / "stage.css").read_text(encoding="utf-8")
    m = re.search(r"@keyframes stage-in\s*\{\s*from\s*\{([^}]*)\}", css)
    assert m and "opacity: 0;" not in m.group(1) and re.search(r"opacity:\s*\.[5-9]", m.group(1))
    assert "animation: stage-in" in css


def test_auto_refresh_does_not_dim_or_rebuild_board():
    """저절로 다시 읽기 — 받은 것이 앞과 같으면 다시 그리지 않는다(보드는 대시보드 화면 그대로라 그 화면의 지문 비교를 본다)."""
    js = (WEB.parents[1] / "dashboard" / "app.js").read_text(encoding="utf-8")
    assert "if (first || sig !== S.sig)" in js
    assert "loading" not in (WEB / "boardpanel.js").read_text(encoding="utf-8")  # 읽는 동안 흐리게 두지 않는다
