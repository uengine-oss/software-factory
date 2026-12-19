# -*- coding: utf-8 -*-
"""좌표 제어가 필요한 관계도·스윔레인용 SVG 헬퍼.
   생성한 SVG 문자열을 <div class="wrap"> 안에 넣어 render.py 로 PNG 화한다."""
FONT_G = "NanumGothic, Nanum Gothic, sans-serif"
FONT_M = "NanumMyeongjoExtraBold, Nanum Myeongjo, serif"

# 3계열 팔레트 (주색 · 강조 · 중립) — 이 밖의 색은 쓰지 않는다
SKY    = {"line":"#3E7CB1","bg":"#E7F0F8","tint":"#F4F8FC","soft":"#A9C4DC"}
PURPLE = {"line":"#6B5B95","bg":"#EDEAF4","tint":"#F6F4FA","soft":"#B5AACB"}
GRAY   = {"line":"#7E858C","bg":"#F1F2F3","tint":"#F7F8F9","soft":"#C4C9CE"}
STEEL  = {"line":"#5B7FA6","bg":"#E9F1F8","tint":"#F4F8FC","soft":"#A9C4DC"}
INK, SUB = "#12161A", "#525A62"

def head(w, h):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" font-family="{FONT_G}">'
            '<defs>'
            '<marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" '
            'orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#5F676E"/></marker>'
            '</defs><rect width="100%" height="100%" fill="#fff"/>')

def box(x, y, w, h, lines, pal=SKY, fill="#fff", fs=14.0, sw=1.6):
    """lines[0] 은 굵게, 나머지는 보조 텍스트."""
    s = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="{pal["line"]}" stroke-width="{sw}"/>'
    lh = fs + 4.5
    y0 = y + h/2 - (len(lines)*lh)/2 + lh*0.76
    for i, t in enumerate(lines):
        s += (f'<text x="{x+w/2}" y="{y0+i*lh}" font-size="{fs if i==0 else fs-1.6}" '
              f'font-weight="{"800" if i==0 else "600"}" fill="{INK if i==0 else SUB}" '
              f'text-anchor="middle">{t}</text>')
    return s

def arrow(x1, y1, x2, y2, col="#8A929A", dash="", lw=1.8):
    d = f' stroke-dasharray="{dash}"' if dash else ''
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{col}" '
            f'stroke-width="{lw}"{d} marker-end="url(#a)"/>')

def elbow(pts, col="#5F676E", dash="", lw=1.8):
    """pts = [(x,y), ...] 직각 경로."""
    d = " ".join(("M" if i == 0 else "L") + f" {x} {y}" for i, (x, y) in enumerate(pts))
    da = f' stroke-dasharray="{dash}"' if dash else ''
    return f'<path d="{d}" fill="none" stroke="{col}" stroke-width="{lw}"{da} marker-end="url(#a)"/>'

def text(x, y, t, fs=13, fw="800", col=INK, anchor="start", serif=False):
    ff = f' font-family="{FONT_M}"' if serif else ''
    return (f'<text x="{x}" y="{y}" font-size="{fs}" font-weight="{fw}" fill="{col}" '
            f'text-anchor="{anchor}"{ff}>{t}</text>')

def band(x, y, w, h, title, subtitle, pal=SKY):
    """계층 밴드 (제목은 명조)."""
    s = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{pal["tint"]}" stroke="{pal["line"]}" stroke-width="2"/>'
    s += text(x+14, y+26, title, 17, "800", pal["line"], serif=True)
    if subtitle:
        s += text(x+14+len(title)*17*0.95, y+26, "— "+subtitle, 14, "700", SUB)
    return s

def lane(x, y, w, h, name, sub, pal=SKY):
    """스윔레인 (세로 레인)."""
    s = (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{pal["bg"]}" '
         f'stroke="{pal["line"]}" stroke-width="1.8" opacity="0.6"/>')
    s += text(x+w/2, y+26, name, 16, "800", pal["line"], "middle")
    if sub: s += text(x+w/2, y+45, sub, 12.5, "700", pal["line"], "middle")
    return s

def wrap_html(title, subtitle, svg, css="_style.css"):
    return (f'<link rel="stylesheet" href="{css}"><div class="wrap">'
            f'<h1 class="t">{title}</h1><p class="s">{subtitle}</p>{svg}</div>')
