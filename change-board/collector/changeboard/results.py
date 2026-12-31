"""검수 결과물 — record.md 의 「## 영상」 · 「## 결과물」(「## 결과」도) 절에 적힌 유튜브 · 드라이브 링크와 연구 보고서 (2026-12-30 review-results-visible).

카드 · 자세히의 「결과물」 자리(시트 「변경」의 「결과물」 칸 · 스냅숏 `results`)와 검수 요청 관문(tools/results.py)이 이 한 곳의 읽기를 같이 쓴다.
적는 꼴(글자 그대로 — verify-brief.md 「결과물」과 같게):

  ## 결과물
  - 고친 것 · <피드백을 받고 고친 것>            (재작업일 때)
  - 데모: <주소>  ·  - 사진 · <무엇인지>: <주소>  ·  - 문서 · <무엇인지>: <주소 또는 `research/<보고서>.md`>
  - 이전 버전: <주소>                             (밀려난 것 — 지우지 않음)
  - 결과물 없음 · <까닭>                          (볼 화면이나 문서가 원래 없는 일)

읽는 것은 정해진 자리와 낱말뿐이다. 글의 뜻은 읽지 않고, 드라이브에 묻지도 않는다(열리는지는 모른다). 종류를 잘못 알아도 링크는 드라이브에서 열린다.
"""
import json
import re

from . import textutil
from .textutil import _HEADING, _MD_DECOR, _YT, _last_kind, _strip_parens, mask

COL = "결과물"
SECTIONS = ("영상", "결과물", "결과")            # 「## 영상(유튜브 일부 공개)」 · 「## 결과 — …」도 — 괄호와 구분 표시 앞의 이름만 본다
OLD_MARKS = textutil.OLD_VIDEO_MARKS + ("첫 회차", "지난 회차", "지난 판", "옛판", "옛 판")
REWORK = "재작업"
FIXED = ("고친 것", "고친 내용")
NONE = ("결과물 없음", "영상 없음", "만들지 않음", "만들지 않았다", "만들지 않았습니다", "없음")   # 줄 머리에 이 말 + 까닭
VIDEO, IMAGE, DOC, FOLDER, FILE = "video", "image", "doc", "folder", "file"
KIND_KO = {VIDEO: "영상", IMAGE: "사진", DOC: "문서", FOLDER: "폴더", FILE: "파일"}
_WORDS = {VIDEO: ("영상", "데모", "설명", "녹화"), IMAGE: ("사진", "그림", "캡처", "스크린샷", "이미지"),
          DOC: ("문서", "보고서", "PDF", "슬라이드", "소개서", "제안서", "교재", "튜토리얼")}
_HEADS = {VIDEO: ("데모", "구현 설명", "설명", "영상"), IMAGE: ("사진",), DOC: ("문서",)}            # 약속한 줄 머리 — 「사진 · <무엇인지>: 주소」
_EXT = {VIDEO: "mp4 mov webm m4v", IMAGE: "png jpg jpeg gif webp avif bmp svg heic", DOC: "pdf pptx docx xlsx hwp hwpx md csv html"}
_EXT_KIND = {e: k for k, s in _EXT.items() for e in s.split()}
_EXT_RE = re.compile(r"\.([A-Za-z0-9]{2,4})\b")
_DRIVE = re.compile(r"https://(?:drive\.google\.com/(?:file/(?:u/\d+/)?d/|(?:open|uc|thumbnail)\?(?:[^\s)\]|]*&)?id=)(?P<file>[A-Za-z0-9_-]{10,})"
                    r"|drive\.google\.com/drive/(?:u/\d+/)?folders/(?P<folder>[A-Za-z0-9_-]{10,})"
                    r"|docs\.google\.com/(?P<app>document|presentation|spreadsheets)/(?:u/\d+/)?d/(?P<doc>[A-Za-z0-9_-]{10,}))[^\s)\]|>`]*")
_REPORT = re.compile(r"`(?:\./)?research/([^`/\s]+\.md)`|\]\((?:\./)?research/([^)/\s]+\.md)\)")   # 카드의 문서 탭에 실리는 보고서
_MD_OPEN = re.compile(r"\[([^\[\]]*)\]\(\s*<?$")
_SEP = " \t-–—:：·|,.→*"
_DATE = re.compile(r"^\d{4}-\d\d-\d\d")
MAX_ITEMS, MAX_FIXED, NAME_MAX, TEXT_MAX = 24, 6, 32, 300


def _cut(s, n):
    return s if len(s) <= n else s[:n - 1] + "…"


def _plain(s):
    return " ".join(_MD_DECOR.sub("", s).split()).strip(_SEP)


def _links(line):
    """한 줄의 링크 → [(시작, 끝, 어디(yt · drive · folder · document … · report), ID)] 차례대로."""
    out = [(m.start(), m.end(), "yt", m.group(1)) for m in _YT.finditer(line)]
    for m in _DRIVE.finditer(line):
        src = "drive" if m.group("file") else "folder" if m.group("folder") else m.group("app")
        out.append((m.start(), m.end(), src, m.group("file") or m.group("folder") or m.group("doc")))
    out += [(m.start(), m.end(), "report", m.group(1) or m.group(2)) for m in _REPORT.finditer(line)]
    return sorted(out)


# 이전 버전 표시는 한 조각의 첫머리에 이름처럼 적은 것만 — 「이전 버전: 」 · 「### 이전 버전 — 까닭」 · 「첫 회차 사진 · 」 · 「예전 두 편: 데모」. 「지난 회차와 견준 사진」은 새것이다
_OLD = re.compile(r"^(?:%s)(?:$|\s*[:：]|\s+(?:\S+ 편\s*[:：]\s*)?(?:데모|구현 설명|설명|영상|사진|그림|문서|녹화)\s*[:：]?$)" % "|".join(OLD_MARKS))
_PIECE = re.compile(r"https?://\S+|\s·\s|\s·$|[.。]\s+|\s[—–]\s|\|")


def _pieces(text):
    return [p for p in (_plain(x) for x in _PIECE.split(text)) if p]


def _is_old(text):
    """표시가 나온 뒤로는 그 줄 끝까지 이전 것(「이전 버전: <링크> · <링크>」)."""
    return any(_OLD.match(p) for p in _pieces(text))


def _kind(src, name, before, section):
    if src != "drive":
        return {"yt": VIDEO, "folder": FOLDER}.get(src, DOC)
    ext = [_EXT_KIND[e.lower()] for e in _EXT_RE.findall(name) if e.lower() in _EXT_KIND]
    if ext:
        return ext[-1]
    for p in reversed(_pieces(before)):
        for k, ws in _HEADS.items():
            if p in ws:
                return k
    best = max(((before.rfind(w) + len(w), k) for k, ws in _WORDS.items() for w in ws if w in before), default=None)
    return best[1] if best else VIDEO if section == "영상" else FILE


def _name(line, start, prev_end, prev):
    return _cut(mask(_raw_name(line, start, prev_end, prev)), NAME_MAX)      # 가린 뒤에 자른다 — 잘린 전화 · 비밀값은 꼴이 깨져 가려지지 않는다


def _raw_name(line, start, prev_end, prev):
    """링크 앞 글 → 이름. 마크다운 링크면 「앞 글 · 링크 글」, 앞 글이 없으면 같은 줄 앞 링크의 이름."""
    s = line.strip()
    if s.startswith("|"):
        return _plain(_strip_parens(s.strip("|").split("|")[0]))
    seg = line[prev_end:start]
    m = _MD_OPEN.search(seg)
    text = _plain(m.group(1)) if m else ""
    seg = _strip_parens((seg[:m.start()] if m else seg).replace("](", " "))
    parts = [p for p in (_plain(x) for x in seg.split(" · ")) if p]
    ctx = parts[-1].rsplit(". ", 1)[-1] if parts else ""      # 앞 링크를 설명한 문장은 이름이 아니다
    for w in OLD_MARKS:
        ctx = _plain(ctx.replace(w, ""))
    ctx = re.sub(r"^.*[:,]\s+(?=(?:데모|구현 설명)[^:,]*$)", "", _plain(ctx.rstrip("<")))      # 「두 편: 데모」 → 데모, 꺾쇠로 감싼 주소의 <
    if len(ctx) > NAME_MAX:
        ctx = _last_kind(ctx) or ""
    if text and not text.startswith("http"):
        return "%s · %s" % (ctx, text) if ctx and ctx not in text else text
    return ctx or prev


def _reason(line):
    """「결과물 없음 · 까닭」 꼴의 줄 → 까닭, 그 꼴이 아니거나 까닭이 비었으면(자리 글 <까닭> 그대로도) ''."""
    s = _MD_DECOR.sub("", line).strip(_SEP)
    for w in NONE:
        if s.startswith(w):
            rest = s[len(w):]
            if w == "없음" and rest[:1] and rest[:1] not in _SEP:
                return ""
            rest = " ".join(rest.split()).strip(_SEP)
            return "" if not rest or re.search(r"<[^<>]*>", line) and rest in ("까닭", "<까닭") else _cut(mask(rest), TEXT_MAX)
    return ""


def find(record, reports=None):
    """record.md → {"items": [{kind, src, id, name[, old]}], "fixed": [고친 것…], "none": 까닭}. 새것이 먼저(재작업 제목 아래의 것이 맨 앞), 이전 버전은 뒤.
    reports 를 주면 그 이름들에 있는 연구 보고서만 결과물로 센다."""
    items, fixed, none = {}, [], ""
    section, level, old_head, rework, rework_here, topic, fence = "", 0, "", 0, False, "", False
    for line in (record or "").splitlines():
        s = line.strip()
        if s.startswith("```"):
            fence = not fence
            continue
        if fence:
            continue
        h = _HEADING.match(line)
        if h:
            depth, head = len(s) - len(s.lstrip("#")), _plain(_strip_parens(h.group(1)))
            if depth <= 2:
                section = next((x for x in SECTIONS if re.split(r"\s+[—–·-]\s+|[:：]", head)[0].strip() == x), "")
                old_head, rework_here = "", False
            if depth <= level or depth <= 2:
                old_head = ""
            level = depth
            if _is_old(head):
                old_head = head
            if (section or depth <= 2) and head.startswith(REWORK):
                rest = head[len(REWORK):]
                topic = rest.strip(_SEP) if rest[:1] in (" ", "") and rest.strip()[:1] in ("—", "–", "·", "-", ":") else ""
                topic = "" if _DATE.match(topic) else _cut(mask(topic), NAME_MAX)
                rework += 1
                rework_here = True
                if topic and not old_head:
                    fixed.append([topic, ""])
            elif depth <= 3:
                topic, rework_here = "", rework_here and depth > 2 and REWORK in head
            continue
        if not section and not (rework and rework_here):
            continue
        bare = _MD_DECOR.sub("", s).lstrip(_SEP)
        for w in FIXED:
            if bare.startswith(w) and bare[len(w):].strip()[:1] in ("·", ":", "：", "—") and not old_head:
                text = bare[len(w):].strip(_SEP)
                if text and not text.startswith("<"):
                    if topic and fixed and fixed[-1] == [topic, ""]:
                        fixed.pop()
                    fixed.append([topic, _cut(mask(" ".join(text.split())), TEXT_MAX)])
        if not section:
            continue
        found = _links(line)
        if not found and not none:
            none = _reason(line)
        end, name = 0, ""
        for start, stop, src, rid in found:
            before = _strip_parens(line[:start])
            name = _name(line, start, end, name)
            end = stop
            if src == "report":
                if reports is not None and rid not in reports:
                    continue
                name = name if name and line[start - 1:start] != "(" else "연구 보고서"
            it = {"kind": _kind(src, name, before, section), "src": src, "id": rid, "name": name}
            if old_head or _is_old(before):
                it["old"] = True
            was = items.get((src, rid))
            if was is None or was.get("old") and not it.get("old"):
                items[(src, rid)] = dict(it, _r=rework if rework and rework_here else 0)
    out = sorted(items.values(), key=lambda i: (bool(i.get("old")), -i["_r"]))[:MAX_ITEMS]
    for i in out:
        i.pop("_r")
    return {"items": out, "fixed": [" — ".join(x for x in f if x) for f in fixed][:MAX_FIXED], "none": none}


def current(r):
    return [i for i in (r or {}).get("items") or [] if not i.get("old")]


def reports_of(docs):
    """문서 탭에 실리는 연구 보고서 이름(근거 폴더 안의 것은 빼고)."""
    return {k for k in ((docs or {}).get("research") or {}) if "/" not in k}


def quiet(record, reports=None, log=None):
    """수집기가 쓰는 읽기 — 기록 하나를 읽다 틀려도 다른 카드와 회차를 세우지 않는다. 못 읽으면 None(화면은 「결과물 없음」이라 하지 않는다)."""
    try:
        return find(record, reports)
    except Exception as e:  # noqa: BLE001
        if log:
            log("결과물 읽기 실패: %s: %s" % (type(e).__name__, e))
        return None


def card(docs, videos=None, log=None):
    """수집기 — 스냅숏 `results`. 정해진 절 밖(예: 옛 기록 · proposal)의 유튜브 영상은 예전처럼 보이도록 새것 뒤에 붙인다."""
    r = quiet((docs or {}).get("record.md"), reports_of(docs), log)
    if r is None:
        return None
    have = {i["id"] for i in r["items"]}
    more = [{"kind": VIDEO, "src": "yt", "id": v["id"], "name": v.get("label") or ""} for v in videos or [] if v["id"] not in have]
    now = current(r)
    r["items"] = now + more + r["items"][len(now):]
    return r


def videos(c):
    """지금 판 영상(유튜브 · 드라이브) — 「영상 만들기」가 이미 있다고 볼 것과 통계의 영상 수."""
    r = c.get("results")
    return list(c.get("videos") or []) if r is None else [i for i in current(r) if i["kind"] == VIDEO]


def head(r):
    """사람이 읽는 한 줄 — 「영상 2 · 사진 2 · 이전 버전 4」."""
    now = current(r)
    parts = ["%s %d" % (ko, n) for k, ko in KIND_KO.items() for n in [sum(1 for i in now if i["kind"] == k)] if n]
    olds = len(r["items"]) - len(now)
    return " · ".join(parts or ["결과물 없음"]) + (" · 이전 버전 %d" % olds if olds else "")


def cell(c):
    """시트 「결과물」 칸 — 첫 줄은 사람이 읽는 글, 다음 줄은 화면이 읽는 JSON. 읽지 않은 change(옛 흔적 카드)는 빈칸.
    JSON 에 key 를 함께 둔다: 이 열을 모르는 옛 수집기로 되돌리면 열만 남고 줄이 밀리므로, 화면이 남의 줄을 읽지 않게 견준다."""
    r = c.get("results")
    return "" if r is None else head(r) + "\n" + json.dumps(dict(r, key=c["key"]), ensure_ascii=False, separators=(",", ":"))
