# -*- coding: utf-8 -*-
"""다크 테마 SVG 헬퍼 (원본 회사 홈페이지 애니메이션 톤에서 출발했다. 색은 아래 상수로 회사 톤에 맞춘다)"""
W, H = 1600, 900
FAM = "'Apple SD Gothic Neo','Pretendard','Noto Sans KR',sans-serif"

BG      = "#0B1522"
GRID    = "#123047"
TXT     = "#D7E6F2"
TXT2    = "#93AEC4"
TXT3    = "#5F7C93"
CYAN    = "#6FD4DC"
GREEN   = "#45B088"
GREEN_L = "#7DD4B8"
GOLD    = "#E0B563"
BLUE    = "#5FB0D0"
RED     = "#D9647A"
PURPLE  = "#A67FD4"
WHITE   = "#FFFFFF"

BANDS = {
    "process":  ("#123329", "#0C241D", "#3A9B7D", GREEN_L),
    "agent":    ("#122A3A", "#0D1E2A", "#4878B0", "#8FB8D9"),
    "tool":     ("#0F2A24", "#0A1D19", "#3A9B7D", GREEN_L),
    "ontology": ("#2A2210", "#1C1708", "#C9973E", GOLD),
    "data":     ("#171C2E", "#0D101C", "#5A6FA8", "#9FB3E0"),
    "ops":      ("#1E1830", "#140F22", "#7A5FA8", "#C9B3E0"),
}

def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

def A(frm=None, to=None):
    """빌드 스테이지 속성"""
    if frm is None:
        return ""
    return f' data-from="{frm}"' + (f' data-to="{to}"' if to is not None else "")

def T(x, y, s, size=14, w=400, fill=TXT, anchor="start", ls=None, op=None, frm=None, to=None, extra=""):
    a = f' text-anchor="{anchor}"' if anchor != "start" else ""
    l = f' letter-spacing="{ls}"' if ls is not None else ""
    o = f' opacity="{op}"' if op is not None else ""
    return (f'<text x="{x}" y="{y}" font-family="{FAM}" font-size="{size}" font-weight="{w}" '
            f'fill="{fill}"{a}{l}{o}{A(frm,to)}{extra}>{esc(s)}</text>')

def TL(x, y, arr, size=14, lh=22, w=400, fill=TXT, anchor="start", frm=None, to=None):
    return "".join(T(x, y + i * lh, s, size, w, fill, anchor, frm=frm, to=to) for i, s in enumerate(arr))

def R(x, y, w, h, fill="none", stroke=None, rx=0, sw=1.5, op=None, dash=None, frm=None, to=None, filt=None):
    s = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ""
    o = f' opacity="{op}"' if op is not None else ""
    d = f' stroke-dasharray="{dash}"' if dash else ""
    f = f' filter="url(#{filt})"' if filt else ""
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}"{s}{d}{o}{f}{A(frm,to)}/>'

def C(cx, cy, r, fill="none", stroke=None, sw=2, op=None, frm=None, to=None, filt=None):
    s = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ""
    o = f' opacity="{op}"' if op is not None else ""
    f = f' filter="url(#{filt})"' if filt else ""
    return f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}"{s}{o}{f}{A(frm,to)}/>'

def LN(x1, y1, x2, y2, stroke=TXT3, sw=1.6, dash=None, op=None, marker=None, frm=None, to=None):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    o = f' opacity="{op}"' if op is not None else ""
    m = f' marker-end="url(#{marker})"' if marker else ""
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke}" stroke-width="{sw}"'
            f'{d}{o}{m}{A(frm,to)}/>')

def P(d, stroke=TXT3, sw=1.8, fill="none", dash=None, marker=None, op=None, frm=None, to=None, filt=None, inner=""):
    ds = f' stroke-dasharray="{dash}"' if dash else ""
    m = f' marker-end="url(#{marker})"' if marker else ""
    o = f' opacity="{op}"' if op is not None else ""
    f = f' filter="url(#{filt})"' if filt else ""
    return (f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" stroke-linecap="round" '
            f'stroke-linejoin="round"{ds}{m}{o}{f}{A(frm,to)}>{inner}</path>')

def flow(d, stroke=CYAN, sw=3, dur="1.6s", op=0.9, frm=None, to=None):
    """홈페이지와 동일한 흐르는 점선 (직선에서도 글로우가 사라지지 않도록 halo 스트로크 사용)"""
    halo = P(d, stroke, sw * 3.4, op=op * 0.18, frm=frm, to=to)
    line = P(d, stroke, sw, dash="10 8", op=op, frm=frm, to=to,
             inner=f'<animate attributeName="stroke-dashoffset" values="0;-36" dur="{dur}" repeatCount="indefinite"/>')
    return halo + line

def band(x, y, w, h, kind, label, frm=None, to=None, rx=14):
    g1, g2, st, tc = BANDS[kind]
    s = [f'<g{A(frm,to)}>']
    s.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="url(#bg_{kind})" '
             f'stroke="{st}" stroke-width="1.5" filter="url(#bandShadow)"/>')
    s.append(T(x + 24, y + 26, label, 13, 700, tc, ls=1.5))
    s.append("</g>")
    return "".join(s)

def node(cx, cy, r, label, sub=None, col=BLUE, fillbg="#0E2233", strong=False, frm=None, to=None,
         labdy=None, size=13):
    filt = "glowStrong" if strong else "glowSoft"
    s = [f'<g{A(frm,to)}>']
    s.append(f'<g filter="url(#{filt})"><circle cx="{cx}" cy="{cy}" r="{r}" fill="{fillbg}" '
             f'stroke="{col}" stroke-width="{3 if strong else 2.5}"/></g>')
    dy = labdy if labdy is not None else (r + 20)
    s.append(T(cx, cy + dy, label, size, 700 if strong else 500, col, "middle"))
    if sub:
        s.append(T(cx, cy + dy + 16, sub, 10.5, 400, TXT3, "middle"))
    s.append("</g>")
    return "".join(s)

def box(x, y, w, h, label, sub=None, col=CYAN, fill="#0E1C2C", rx=9, sw=2, frm=None, to=None,
        size=14, glow=False, bold=True):
    s = [f'<g{A(frm,to)}>']
    inner = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{col}" stroke-width="{sw}"/>'
    s.append(f'<g filter="url(#glowSoft)">{inner}</g>' if glow else inner)
    if sub:
        s.append(T(x + w / 2, y + h / 2 - 2, label, size, 700 if bold else 500, TXT, "middle"))
        s.append(T(x + w / 2, y + h / 2 + 16, sub, 10.5, 400, TXT2, "middle"))
    else:
        s.append(T(x + w / 2, y + h / 2 + size * 0.36, label, size, 700 if bold else 500, TXT, "middle"))
    s.append("</g>")
    return "".join(s)

def chip(x, y, text, col=CYAN, size=12, h=26, pad=13, fill="#0E1C2C", frm=None, to=None, weight=600):
    kw = sum(2 if ord(c) > 0x1100 else 1 for c in text)
    w = int(kw * size * 0.55) + pad * 2
    s = (f'<g{A(frm,to)}><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{h/2}" fill="{fill}" '
         f'stroke="{col}" stroke-width="1.4"/>')
    s += T(x + w / 2, y + h / 2 + size * 0.36, text, size, weight, col, "middle") + "</g>"
    return s, w

def agent_token(path, dur="14s", r=10, frm=None, to=None):
    return (f'<g filter="url(#glowStrong)"{A(frm,to)}>'
            f'<circle r="{r}" fill="#FFFFFF"><animateMotion dur="{dur}" repeatCount="indefinite" path="{path}"/></circle>'
            f'</g>'
            f'<g filter="url(#glowSoft)" opacity="0.85"{A(frm,to)}>'
            f'<circle r="{r*0.42}" fill="{CYAN}"><animateMotion dur="{dur}" repeatCount="indefinite" begin="-0.35s" path="{path}"/></circle>'
            f'</g>')

def callout(x, y, w, title, lines, col=CYAN, frm=None, to=None, tint="#0E1C2C"):
    h = 46 + len(lines) * 22
    s = [f'<g{A(frm,to)}>']
    s.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{tint}" stroke="{col}" '
             f'stroke-width="1.6" opacity="0.96"/>')
    s.append(f'<rect x="{x}" y="{y}" width="4" height="{h}" rx="2" fill="{col}"/>')
    s.append(T(x + 20, y + 28, title, 13.5, 700, col))
    for i, ln in enumerate(lines):
        s.append(T(x + 20, y + 52 + i * 22, ln, 12.5, 400, TXT2))
    s.append("</g>")
    return "".join(s), h

DEFS = f'''<defs>
<pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse">
  <path d="M 40 0 L 0 0 0 40" fill="none" stroke="{GRID}" stroke-width="1" opacity="0.32"/>
</pattern>
<filter id="glowSoft" x="-100%" y="-100%" width="300%" height="300%">
  <feGaussianBlur stdDeviation="4" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
</filter>
<filter id="glowStrong" x="-200%" y="-200%" width="500%" height="500%">
  <feGaussianBlur stdDeviation="7" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
</filter>
<filter id="bandShadow" x="-20%" y="-20%" width="140%" height="140%">
  <feDropShadow dx="0" dy="4" stdDeviation="6" flood-color="#000" flood-opacity="0.28"/>
</filter>
''' + "".join(
    f'<linearGradient id="bg_{k}" x1="0" y1="0" x2="0" y2="1">'
    f'<stop offset="0%" stop-color="{v[0]}"/><stop offset="100%" stop-color="{v[1]}"/></linearGradient>'
    for k, v in BANDS.items()
) + "".join(
    f'<marker id="ar{n}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5.5" markerHeight="5.5" '
    f'orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="{c}"/></marker>'
    for n, c in [("C", CYAN), ("G", GREEN_L), ("Y", GOLD), ("R", RED), ("B", BLUE), ("P", PURPLE), ("M", TXT3)]
) + '''
<linearGradient id="titleGrad" x1="0" y1="0" x2="1" y2="1">
  <stop offset="0%" stop-color="#0A1420"/><stop offset="60%" stop-color="#122A3E"/><stop offset="100%" stop-color="#0E2233"/>
</linearGradient>
</defs>'''


def head(title, sub, kicker=None, col=CYAN):
    s = [T(72, 74, kicker or "개념 설명", 13, 700, col, ls=2.2)]
    s.append(T(72, 126, title, 40, 800, TXT, ls=-1))
    if sub:
        s.append(T(72, 160, sub, 16, 400, TXT2))
    s.append(LN(72, 184, W - 72, 184, "#1E3A52", 1.4))
    return "".join(s)


def slide(sid, title, sub, body, stages, kicker=None, col=CYAN, note=None):
    """개념 슬라이드 1장 → HTML section"""
    inner = (f'<rect width="{W}" height="{H}" fill="{BG}"/>'
             f'<rect width="{W}" height="{H}" fill="url(#grid)"/>'
             f'{head(title, sub, kicker, col)}{body}')
    if note:
        inner += T(72, H - 34, note, 12, 400, TXT3)
    svg = (f'<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" '
           f'preserveAspectRatio="xMidYMid meet">{DEFS}{inner}</svg>')
    return (f'<section class="slide concept" id="{sid}" data-stages="{stages}" data-kind="concept" '
            f'data-title="{esc(title)}">{svg}</section>')
