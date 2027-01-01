"""띄운 그림 시험 자료 — 지어낸 시안 그림(PIL 로 그림)과 그것을 가리키는 장부. 시험 · 화면 시험 · 측정 스크립트가 함께 쓴다."""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

KEY = "board/voice-front-phase1"
MOCKS = [("mockpicture01", "01 주문 목록"), ("mockpicture02", "02 주문 자세히"), ("mockpicture03", "03 휴대폰 주문 목록")]
FONTS = ("/System/Library/Fonts/AppleSDGothicNeo.ttc", "/usr/share/fonts/truetype/nanum/NanumGothic.ttf")


def font(size: int):
    for f in FONTS:
        if Path(f).exists():
            return ImageFont.truetype(f, size)
    return ImageFont.load_default(size)


def screen(title: str, buttons: list[str], rows: list[str], size=(1440, 900), note: str = "") -> Image.Image:
    """앱 화면처럼 생긴 그림 — 왼쪽 위 제목, 오른쪽 위 단추, 가운데 표, 왼쪽 아래 안내."""
    w, h = size
    im = Image.new("RGB", size, "#f6f7f9")
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w, 64), fill="#ffffff", outline="#d9dde3")
    d.text((24, 18), title, font=font(24), fill="#1c2430")
    x = w - 24
    for b in reversed(buttons):
        bw = int(d.textlength(b, font=font(16))) + 32
        x -= bw
        d.rounded_rectangle((x, 14, x + bw, 50), 8, fill="#2457d6")
        d.text((x + 16, 22), b, font=font(16), fill="#ffffff")
        x -= 10
    y = 96
    for i, r in enumerate(rows):
        d.rounded_rectangle((24, y, w - 24, y + 56), 8, fill="#ffffff", outline="#e1e5ea")
        d.text((44, y + 18), r, font=font(15), fill="#333d4b")
        y += 68
    if note:
        d.text((24, h - 36), note, font=font(12), fill="#6b7684")
    return im


def draw_all() -> dict[str, Image.Image]:
    rows = ["A-1041 · 가나정밀 · 베어링 40개 · 출고 대기", "A-1042 · 다라전자 · 하우징 12개 · 검사 중", "A-1043 · 가나정밀 · 축 8개 · 출고 완료"]
    return {
        "mockpicture01": screen("주문 목록", ["새 주문", "내보내기"], rows, note="마지막 갱신 14:32"),
        "mockpicture02": screen("주문 A-1041", ["출고 승인", "되돌리기"], ["받는 곳 · 가나정밀 2공장", "품목 · 베어링 40개", "납기 · 1월 8일"], note="담당 윤가람"),
        "mockpicture03": screen("주문 목록", ["새 주문"], [r[:18] for r in rows], size=(390, 844), note="아래로 당겨 새로 고침"),
    }


def write_pictures(state: Path, folder: Path, key: str = KEY, small: tuple[str, ...] = ()) -> Path:
    """그림 폴더(VOICE_PICTURE_SOURCE)와 장부의 시안 자료(effort.json)를 쓴다. small 에 든 그림은 작은 사본만 둔다."""
    folder.mkdir(parents=True, exist_ok=True)
    for fid, im in draw_all().items():
        if fid in small:
            im.resize((im.width // 3, im.height // 3)).save(folder / f"{fid}.small.jpg", quality=70)
        else:
            im.save(folder / f"{fid}.png")
    p = state / "effort.json"
    eff = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    eff.setdefault("changes", {}).setdefault(key, {})["mock"] = {"at": "2026-12-30T10:00:00+09:00", "pics": [{"id": i, "name": f"{n}.png"} for i, n in MOCKS]}
    p.write_text(json.dumps(eff, ensure_ascii=False), encoding="utf-8")
    return folder
