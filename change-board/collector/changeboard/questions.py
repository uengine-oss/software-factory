"""(v1.31) 작업자의 「물을 것」 — 승인 요청(asks.json)의 한 항목으로 올리고, 안을 골라 답하고, 답이 없으면 추천안으로 진행한다.

승인 요청 큐(queues.py)를 그대로 쓴다 — 저장 · 번호 · 잠금 · 답할 역할 · 시트 탭이 따로 생기지 않는다. 이 모듈이 더하는 것:
  - 고를 것 choices = [{"q": 정할 것, "options": [{"name", "pros", "cons", "recommended"}…]}…] · 설계 문서의 그 절(doc) · 누르면 일어나는 일(effect).
  - 답 「고름」: picks = 결정마다 고른 안의 차례(1부터 · 0 은 「글로 답함」). 뜻은 읽지 않는다.
  - 자동 진행: 올린 때부터 config.auto_answer_sec()(기본 1시간) 답이 없으면 수집기가 추천안으로 답한다(cycle). 대상은 auto_block() 하나가 정한다 —
    올릴 때 적은 종류 · 표시(되돌릴 수 있음 · 바깥에 닿는 것)만 보고 글을 읽지 않는다. 표시가 없으면 대상이 아니다(옛 요청에는 표시가 없다).
  - 자동으로 정한 것은 via "auto" · 답한 사람 「자동 · 추천안」. 사람이 나중에 바꾸면 changed 에 덧붙이고 그 change 의 피드백으로 보낸다.
알림(inbox · record.md)은 답과 함께 item["tell"] 로 먼저 저장하고 보낸 뒤 지운다 — 도중에 꺼져도 다음 회차가 한 번만 보낸다.
"""
import json
import os

from . import config, queues, textutil, waits
from .core import KST, iso, to_epoch

AUTO_BY = "자동 · 추천안"
AUTO_KINDS = ("decide",)                # 설계 · 범위의 결정만. push · 병합 · 배포 · 운영 SQL · 지우기 · 기타는 결코 자동으로 답하지 않는다
TOUCHES = {"public": "외부 공개", "money": "돈 드는 일", "customer": "실제 고객 자료"}
HARD_KINDS = ("push", "merge", "deploy", "sql", "delete")
MAX_Q, MAX_OPT, Q_MAX, NAME_MAX, NOTE_MAX, EFFECT_MAX, DOC_MAX = 8, 5, 200, 120, 240, 400, 6000
SHOWN_CHANGES = 5                       # 「물음 자료」 칸에 싣는 바꾼 이력(장부에는 모두 남음)
MIN_SHOWN_SEC = 600                     # 화면에 보인 지 이만큼은 지나야 진행(수집기가 꺼져 있던 사이에 마감이 지난 물음)
WORKING = "구현 중"
SOURCE = "작업자"
ADOPT_NOTE = "작업자가 고를 안을 함께 적지 않은 물음이에요 — 글로 답해 주세요."


class Bad(Exception):
    """받지 않는 꼴 — 까닭 글."""


# ---- 올리기 -------------------------------------------------------------------------------------------

def add_args(p):
    """progress_report.py question · ask.py new 가 함께 쓰는 인자."""
    p.add_argument("--option", action="append", default=[], metavar="'이름 | 장점 | 단점'", help="결정이 하나일 때 안 하나(여러 번)")
    p.add_argument("--recommend", type=int, metavar="N", help="--option 가운데 추천하는 것의 차례(1부터)")
    p.add_argument("--choices", metavar="파일.json", help='결정이 여럿일 때 — [{"q": "정할 것", "options": [{"name", "pros", "cons", "recommended": true}]}]')
    p.add_argument("--doc", metavar="파일[#절 제목 앞부분]", help="설계 문서 — 그 절의 글을 물음에서 바로 펼쳐 볼 수 있게 싣는다(change 폴더 기준 경로)")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--reversible", action="store_true", help="되돌릴 수 있음 — 추천안이 있으면 답이 없을 때 추천안으로 진행해도 된다는 표시")
    g.add_argument("--irreversible", action="store_true", help="되돌리기 어려움 — 보내기 전에 --effect 를 보여 준다")
    p.add_argument("--touches", action="append", default=[], choices=sorted(TOUCHES), help="닿는 것: public 외부 공개 · money 돈 · customer 실제 고객 자료")
    p.add_argument("--effect", help="고르면 무엇이 일어나는지 한 문장(되돌리기 어려운 물음은 꼭)")


def _one(v, limit, what, required=True):
    s = " ".join(str(v or "").split())
    if required and not s:
        raise Bad("%s 이(가) 비었음" % what)
    if len(s) > limit:
        raise Bad("%s 이(가) 너무 김(%d자 — %d자까지)" % (what, len(s), limit))
    return s


def clean_choices(raw):
    """고를 것의 꼴을 확인해 약속한 칸만 남긴다. 추천은 결정마다 하나까지."""
    if not isinstance(raw, list) or not raw:
        raise Bad("고를 것은 [{q, options}] 목록이어야 함")
    if len(raw) > MAX_Q:
        raise Bad("한 물음에 결정은 %d개까지" % MAX_Q)
    out = []
    for i, c in enumerate(raw, 1):
        opts = c.get("options") if isinstance(c, dict) else None
        if not isinstance(opts, list) or not 2 <= len(opts) <= MAX_OPT or not all(isinstance(o, dict) for o in opts):
            raise Bad("%d번째 결정의 안은 2~%d개" % (i, MAX_OPT))
        got = [{"name": _one(o.get("name"), NAME_MAX, "안 이름"), "pros": _one(o.get("pros"), NOTE_MAX, "장점", False),
                "cons": _one(o.get("cons"), NOTE_MAX, "단점", False), "recommended": o.get("recommended") is True} for o in opts]
        if sum(o["recommended"] for o in got) > 1:
            raise Bad("%d번째 결정의 추천이 둘 이상" % i)
        out.append({"q": _one(c.get("q"), Q_MAX, "정할 것"), "options": got})
    return out


def doc_section(root, spec):
    """`파일[#절]` → {"path", "section", "text"}. 절은 제목이 그 글로 시작하는 첫 제목부터 같은 깊이의 다음 제목 앞까지."""
    path, _, sec = spec.partition("#")
    base = os.path.realpath(root or os.getcwd())
    p = os.path.realpath(os.path.join(base, path))
    if not (p == base or p.startswith(base + os.sep)):
        raise Bad("--doc 은 change 폴더 안의 파일만")
    try:
        with open(p, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except (OSError, UnicodeDecodeError):
        raise Bad("--doc 파일을 읽지 못함: %s" % path)
    title = ""
    if sec.strip():
        depth, hits, fence = 0, [], False
        for i, ln in enumerate(lines):
            if ln.lstrip().startswith("```"):
                fence = not fence
            n = 0 if fence else len(ln) - len(ln.lstrip("#"))
            if not n or ln[n:n + 1] != " ":
                continue
            if hits and n <= depth:
                hits.append(i)
                break
            if not hits and ln[n:].strip().startswith(sec.strip()):
                depth, title = n, ln[n:].strip()
                hits.append(i)
        if not hits:
            raise Bad("--doc 의 절을 찾지 못함: %s" % sec)
        lines = lines[hits[0]:hits[1] if len(hits) > 1 else None]
    return {"path": os.path.relpath(p, base).replace(os.sep, "/"), "section": title,
            "text": textutil.truncate_cell(textutil.mask("\n".join(lines).strip()), DOC_MAX)}


def fields(a, kind, root=None, title=""):
    """인자(add_args) → 항목에 더할 칸. 받을 수 없는 꼴이면 Bad."""
    out = {}
    if a.option and a.choices:
        raise Bad("--option 과 --choices 는 함께 쓰지 않음")
    if a.choices:
        try:
            with open(os.path.expanduser(a.choices), encoding="utf-8") as f:
                raw = json.load(f)
        except (OSError, ValueError) as e:
            raise Bad("--choices 를 읽지 못함(%s)" % type(e).__name__)
        out["choices"] = clean_choices(raw)
    elif a.option:
        if a.recommend is not None and not 1 <= a.recommend <= len(a.option):
            raise Bad("--recommend 는 1~%d" % len(a.option))
        rows = [[x.strip() for x in o.split(" | ")] for o in a.option]
        if any(len(r) > 3 for r in rows):
            raise Bad("--option 은 '이름 | 장점 | 단점'")
        out["choices"] = clean_choices([{"q": title, "options": [dict(zip(("name", "pros", "cons"), r), recommended=i == a.recommend)
                                                                for i, r in enumerate(rows, 1)]}])
    elif a.recommend is not None:
        raise Bad("--recommend 는 --option 과 함께")
    if a.effect:
        out["effect"] = _one(a.effect, EFFECT_MAX, "--effect")
    if a.touches:
        out["touches"] = sorted(set(a.touches))
    if a.reversible or a.irreversible:
        out["reversible"] = bool(a.reversible)
    if (a.irreversible or a.touches or (out.get("choices") and kind in HARD_KINDS)) and not out.get("effect"):
        raise Bad("되돌리기 어려운 물음은 --effect 로 고르면 무엇이 일어나는지 함께 적어요")
    if a.doc:
        out["doc"] = doc_section(root, a.doc)
    refused = queues.refuse_sensitive(json.dumps([out.get("choices"), out.get("effect")], ensure_ascii=False))
    if refused:
        raise Bad(refused)
    return out


def same_waiting(data, change, title):
    """같은 change 에 같은 제목으로 아직 기다리는 항목(글자가 같을 때만 — 뜻을 견주지 않는다)."""
    t = queues.one_line(title, queues.TITLE_MAX)
    return next((x for x in data["items"].values() if x.get("answer") == queues.WAIT and x.get("change") == change and x.get("title") == t), None)


def post(data, title, body, change, extra, kind="decide", role="po", source=SOURCE, now=None):
    """물음 하나를 올린다 → (항목, 새로 만들었는지). 이미 기다리는 같은 물음이면 그것을 돌려준다(안이 다르면 Bad)."""
    old = same_waiting(data, change, title) if change else None
    if old:
        if kind != old.get("kind"):
            raise Bad("같은 물음이 다른 종류로 이미 기다림(%s · %s) — 바꾸려면 ask.py cancel 뒤 다시" % (old["id"], old.get("kind")))
        if extra.get("choices") and old.get("choices") and extra["choices"] != old["choices"]:
            raise Bad("같은 물음이 다른 안으로 이미 기다림(%s) — 바꾸려면 ask.py cancel 뒤 다시" % old["id"])
        # 다시 올리며 바뀐 표시는 더 조심하는 쪽으로만 합친다(반대로 풀려면 취소하고 다시)
        careful = {"touches": sorted(set(old.get("touches") or ()) | set(extra.get("touches") or ())),
                   "effect": extra.get("effect") or old.get("effect")}
        if False in (old.get("reversible"), extra.get("reversible")):
            careful["reversible"] = False
        if extra.get("choices") and not old.get("choices"):
            old.update(extra)               # 안 없이 올렸던 물음에 안을 더함
            for k in ("postedAt", "offeredAt", "paused", "pausedSec"):
                old.pop(k, None)
            old["at"] = iso(now)            # 기다리는 시간은 안이 보인 때부터
        old.update({k: v for k, v in careful.items() if v or v is False})
        return old, False
    item = queues.new_ask(data, title, body, change=change, kind=kind, role=role, source=source, now=now)
    item.update(extra, origin="question")
    return item, True


# ---- 자격 · 마감 --------------------------------------------------------------------------------------

def is_hard(item):
    """되돌리기 어려운 물음(누르기 전에 무엇이 일어나는지 보인다) — 종류와 표시로만."""
    return item.get("kind") in HARD_KINDS or item.get("reversible") is False or bool(item.get("touches"))


def recommended(item):
    """결정마다 추천안의 차례(1부터). 하나라도 추천이 없으면 None."""
    out = []
    for c in item.get("choices") or ():
        n = next((i for i, o in enumerate(c["options"], 1) if o.get("recommended")), 0)
        if not n:
            return None
        out.append(n)
    return out or None


def auto_block(item):
    """자동으로 진행하지 않는 까닭의 이름. 진행해도 되면 None."""
    if item.get("origin") != "question":
        return "old"
    if is_hard(item):
        return "hard"
    if item.get("kind") not in AUTO_KINDS:
        return "kind"
    if not recommended(item):
        return "none"
    if item.get("reversible") is not True:
        return "unmarked"
    if item.get("wait"):
        return "held"
    if not config.auto_answer_sec():
        return "off"
    return "paused" if item.get("paused") else None


def clock_at(item):
    """시계를 세기 시작한 때 — 올린 때, 보류했다가 재생했으면 재생한 때."""
    return item.get("clockAt") or item["at"]


def _restart(item, released):
    """보류가 풀린 때부터 새로 센다(한 번만). released = 그 change 의 보류가 풀린 때(없으면 None)."""
    t = to_epoch(released)
    if not t or t <= to_epoch(clock_at(item)):
        return
    item["clockAt"] = released
    item.pop("pausedSec", None)
    if item.get("paused") and to_epoch(item["paused"]) < t:
        item["paused"] = released


def due_at(item):
    """추천안으로 진행하는 때(초) — 올린 때(보류했다가 재생했으면 재생한 때) + 멈춰 있던 시간 + 설정값, 화면에 보인 지 10분(설정값이 더 짧으면 그만큼)은 지나야.
    진행하지 않거나 아직 비추지 않았으면 None. 시트에 실은 것을 확인하기 전(offeredAt 만 있음)의 값은 보이기만 한다."""
    shown_at = item.get("postedAt") or item.get("offeredAt")
    if item.get("answer") != queues.WAIT or auto_block(item) or not shown_at:
        return None
    sec = config.auto_answer_sec()
    return max(to_epoch(clock_at(item)) + (item.get("pausedSec") or 0) + sec, to_epoch(shown_at) + min(sec, MIN_SHOWN_SEC))


# ---- 답 ----------------------------------------------------------------------------------------------

def parse_picks(item, raw, text=""):
    """`1,2,0` → [1, 2, 0]. 모든 결정에 하나씩 — 0(글로 답함)이 있으면 글이 있어야 한다."""
    ch = item.get("choices") or []
    parts = [x.strip() for x in str(raw or "").split(",")]
    if not ch:
        raise Bad("고를 안이 없는 요청 — 글로 답함")
    if len(parts) != len(ch) or not all(x.isdigit() and len(x) < 3 for x in parts):
        raise Bad("결정 %d개에 하나씩 골라야 함" % len(ch))
    picks = [int(x) for x in parts]
    if any(p > len(c["options"]) for p, c in zip(picks, ch)):
        raise Bad("없는 안을 고름")
    if 0 in picks and not (text or "").strip():
        raise Bad("글로 답한다고 한 결정의 글이 없음")
    return picks


def picked_name(c, n):
    if not n:
        return "글로 답함"
    o = c["options"][n - 1]
    return o["name"] + ("(추천)" if o.get("recommended") else "")


def picked_lines(item, picks=None):
    """고른 것을 사람이 읽는 줄로 — 「1. 정할 것 → 안」."""
    picks = item.get("picks") if picks is None else picks
    ch = item.get("choices") or []
    head = (lambda i: "%d. " % i) if len(ch) > 1 else (lambda i: "")
    return ["%s%s → %s" % (head(i), c["q"], picked_name(c, n)) for i, (c, n) in enumerate(zip(ch, picks or []), 1)]


def current_picks(item):
    """지금 살아 있는 고른 것 — 사람이 바꿨으면 그것."""
    ch = item.get("changed") or []
    return ch[-1]["picks"] if ch else item.get("picks")


def choose(item, picks, text, by, via, when):
    queues.apply_answer(item, queues.PICKED, text, by, via, when)
    item["picks"] = picks


def change(item, picks, text, by, when):
    """자동으로 정한 것을 사람이 다른 안으로 → 그 change 에 보낼 피드백 글. 처음 답은 지우지 않는다."""
    if item.get("via") != "auto":
        raise Bad("자동으로 정한 것만 바꿀 수 있음")
    before = current_picks(item)
    if picks == before and not (text or "").strip():
        raise Bad("이미 그 안으로 정해져 있음")
    item.setdefault("changed", []).append({"at": when, "by": by, "picks": picks, "text": (text or "").strip()})
    out = ["자동으로 정한 것을 바꿈 — %s 「%s」" % (item["id"], item.get("title"))]
    for old, new in zip(picked_lines(item, before), picked_lines(item, picks)):
        out.append("- " + (new if old == new else "%s (전에는 %s)" % (new, old.rsplit(" → ", 1)[1])))
    return "\n".join(out + ([text.strip()] if (text or "").strip() else []))


# ---- 수집기 회차 ----------------------------------------------------------------------------------------

def _hm(t):
    import datetime as dt
    return dt.datetime.fromtimestamp(t, KST).strftime("%H:%M")


def _notice(item):
    return "%s#auto" % item["id"]


def _pause(c, held):
    """답을 기다리느라 늦어지는 구현이 없으면(검토 단계 · 보류 · 앞 작업을 기다림 · 보드에 없음) 시계를 멈춘다."""
    return not c or c.get("stage") != WORKING or held


def hold_lost(num, now):
    """보낸 답을 처리하지 못한 물음 — 자동 진행을 멈추고 다시 답하게 한다."""
    with queues.locked():
        data = queues.load(queues.ASKS)
        item = data["items"].get(num)
        if item and item.get("answer") == queues.WAIT and not item.get("wait"):
            item["wait"] = {"at": iso(now), "by": "", "lost": True}
            queues.save(queues.ASKS, data)


def _waiting_on_others():
    """앞 작업을 기다려 멈춘 change 들(v1.30). 기록을 못 읽으면 None — 누가 멈췄는지 모르는 회차에는 진행하지 않는다."""
    try:
        return {w["change"] for w in waits.open_of(waits.load(), mode="wait")}
    except waits.Broken:
        return None


def shown(seen):
    """「승인 요청」 탭 쓰기가 끝난 뒤 부른다 — 그때 실은 물음(seen)만 「화면에 보인 때」를 적는다.
    시트에 쓰지 못한 회차에는 부르지 않으므로, 아무도 못 본 물음은 저절로 정해지지 않는다."""
    fresh = {k: x["offeredAt"] for k, x in seen["items"].items() if x.get("offeredAt") and not x.get("postedAt")}
    if not fresh:
        return
    with queues.locked():
        data = queues.load(queues.ASKS)
        for k, at in fresh.items():
            x = data["items"].get(k)
            if x and x.get("answer") == queues.WAIT and x.get("offeredAt") == at:
                x["postedAt"] = at
        queues.save(queues.ASKS, data)


def cycle(changes, now, log=lambda m: None, holds=(), heard=True, released=None):
    """한 회차: 옛 보고의 물음 올리기 → 보인 때 적기 → 마감이 지난 것을 추천안으로 → 알림 보내기 → 진행 줄에 번호 달기.
    released = {key: 보류가 풀린 때} — 그 change 의 물음은 그때부터 새로 센다. heard = 이 회차에 사람의 답을 모두 읽고 처리했는지. 아니면 진행하지 않는다(답이 와 있을 수 있음)."""
    by = {c["key"]: c for c in changes}
    done, others = [], _waiting_on_others()
    heard = heard and others is not None
    holds = set(holds) | (others or set())
    with queues.locked():
        data = queues.load(queues.ASKS)
        before = json.dumps(data, ensure_ascii=False, sort_keys=True)
        _adopt(data, changes, now)
        for item in data["items"].values():
            if item.get("origin") != "question" or item.get("answer") != queues.WAIT:
                continue
            stage = (by.get(item.get("change")) or {}).get("stage")
            if stage in waits.ENDED:        # 끝난 change 의 물음은 더 답할 것이 없다 — 승인 요청 수에서 뺀다
                item.update(answer=queues.CANCELLED, handled=queues.HANDLE_NONE, result="취소: change 가 끝남(%s)" % stage, handledAt=iso(now))
                continue
            if auto_block(item) not in (None, "paused"):
                continue
            _restart(item, (released or {}).get(item.get("change")))
            paused = _pause(by.get(item.get("change")), item.get("change") in holds)
            if paused:
                item.setdefault("paused", iso(now))
                item.pop("postedAt", None)
                item.pop("offeredAt", None)
                continue
            if item.get("paused"):
                item["pausedSec"] = (item.get("pausedSec") or 0) + max(0, int(now - to_epoch(item.pop("paused"))))
            if not item.get("postedAt"):
                item["offeredAt"] = iso(now)        # 이 회차에 시트로 — 실린 것이 확인되면 shown() 이 postedAt 으로
                continue
            due = due_at(item)
            if heard and due and now >= due:
                waited = int((now - to_epoch(clock_at(item))) // 60)
                choose(item, recommended(item), "", AUTO_BY, "auto", iso(now))
                item.update(waitedMin=waited, tell=True)
                done.append(item["id"])
        if json.dumps(data, ensure_ascii=False, sort_keys=True) != before:
            queues.save(queues.ASKS, data)
    for num in done:
        log("승인 요청 %s: 답이 없어 추천안으로 진행" % num)
    _tell(by, now, log)
    link(changes, data)


def _tell(by, now, log):
    from . import people
    with queues.locked():
        data = queues.load(queues.ASKS)
        todo = [x for x in data["items"].values() if x.get("tell")]
        if not todo:
            return
        sent = {d.get("notice") for d in people.load_inbox() if d.get("kind") == "answer"}
        for item in todo:
            path = None
            try:
                path = queues.write_record_line(((by.get(item["change"]) or {}).get("where") or {}).get("worktree"), item["change"],
                                                queues.ask_record_line(item), once=True)
            except OSError as e:
                log("승인 요청 %s: record.md 에 쓰지 못함(%s)" % (item["id"], type(e).__name__))
            if _notice(item) not in sent:
                queues.append_inbox([queues.answer_inbox(item, now, "auto", path=path, notice=_notice(item), waitedMin=item.get("waitedMin"))])
            item.pop("tell")
        queues.save(queues.ASKS, data)


def _adopt(data, changes, now):
    """물음 번호 없이 남은 보고(옛 판 도구 · 큐에 못 쓴 것)를 올린다 — 카드에 지금 「물을 것」으로 보이는 것만.
    그 보고 뒤에 같은 change 로 손으로 올린 「결정」 요청이 있으면 그것이 이 물음이다(새로 만들지 않음)."""
    for c in changes:
        h = (((c.get("progress") or {}).get("plan")) or {}).get("last") or {}
        if c.get("stage") != WORKING or h.get("kind") != "question" or h.get("ask"):
            continue
        if _of_report(data, c["key"], h) or same_waiting(data, c["key"], h["text"]):
            continue
        body = "\n\n".join(x for x in ("왜 묻나: " + h["why"] if h.get("why") else "", ADOPT_NOTE) if x)
        item = queues.new_ask(data, h["text"], body, change=c["key"], kind="decide", source=SOURCE, now=now)
        item.update(origin="question", src=h["at"], at=h["at"])


def _of_report(data, key, h):
    """번호 없는 물음 보고의 승인 요청 — 그 보고에서 만든 것, 없으면 그 뒤에 손으로 올린 첫 「결정」 요청."""
    mine = [x for x in data["items"].values() if x.get("change") == key]
    made = next((x for x in mine if x.get("src") == h["at"]), None)
    late = [x for x in mine if x.get("kind") == "decide" and not x.get("src") and (to_epoch(x.get("at")) or 0) >= to_epoch(h["at"])]
    return made or min(late, key=lambda x: (x["at"], x["id"]), default=None)


def link(changes, data):
    """카드에 보이는 「물을 것」 줄에 승인 요청 번호를 단다(카드가 답할 자리와 답을 찾는 열쇠)."""
    for c in changes:
        h = (((c.get("progress") or {}).get("plan")) or {}).get("last") or {}
        if h.get("kind") == "question" and not h.get("ask"):
            x = _of_report(data, c["key"], h) or same_waiting(data, c["key"], h["text"])
            if x:
                h["ask"] = x["id"]


# ---- 비추기 -------------------------------------------------------------------------------------------

def picked_cell(item):
    lines = picked_lines(item, current_picks(item))
    return "\n".join(lines)


def auto_cell(item):
    """「자동 진행」 칸 — 사람이 읽는 한 줄."""
    if item.get("origin") != "question":
        return ""
    if item.get("via") == "auto":
        s = "추천안으로 진행함 · %d분 기다림" % (item.get("waitedMin") or 0)
        ch = item.get("changed") or []
        return s + (" · %s 에 %s 이(가) 바꿈" % (queues.short_time(ch[-1]["at"]), ch[-1]["by"]) if ch else "")
    due = due_at(item)
    if due:
        return "%s 에 추천안으로 진행" % queues.short_time(iso(due))
    return "사람이 멈춤" if item.get("wait") and item.get("answer") == queues.WAIT else ""


def data_cell(item):
    """「물음 자료」 칸 — 대시보드가 읽는 JSON. 옛 승인 요청은 빈칸."""
    if item.get("origin") == "opinion":      # (v1.47) 의견 원문 · 남긴 사람 · AI 답 — 저절로 진행하는 때가 없다
        d = dict({"v": 1, "opinions": item.get("opinions") or []}, **({"private": True} if item.get("private") else {}))
        while len(json.dumps(d, ensure_ascii=False)) > queues.CELL_MAX and len(d["opinions"]) > 1:
            d["opinions"] = d["opinions"][:-1]
        return json.dumps(d, ensure_ascii=False, separators=(",", ":"))
    if item.get("origin") != "question" and not item.get("choices"):
        return '{"v":1,"private":true}' if item.get("private") else ""       # 저널에 싣지 않는 물음(ask.py new --private)
    due = due_at(item)
    out = {"v": 1, "choices": item.get("choices"), "picks": item.get("picks"), "effect": item.get("effect"), "doc": item.get("doc"),
           "hard": is_hard(item) or None, "touches": [TOUCHES[t] for t in item.get("touches") or () if t in TOUCHES] or None,
           "due": iso(due) if due else None, "autoNo": auto_block(item) if item.get("answer") == queues.WAIT else None, "wait": item.get("wait"),
           "auto": {"waitedMin": item.get("waitedMin") or 0} if item.get("via") == "auto" else None, "changed": [dict(x, text=textutil.truncate_cell(x.get("text") or "", EFFECT_MAX)) for x in (item.get("changed") or [])[-SHOWN_CHANGES:]] or None,
           "private": True if item.get("private") else None}
    s = json.dumps({k: v for k, v in out.items() if v is not None}, ensure_ascii=False, separators=(",", ":"))
    if len(s) > queues.CELL_MAX and item.get("doc"):            # 칸보다 길면 문서 글부터 뺀다(고를 것은 상한이 있어 늘 들어간다)
        out["doc"] = dict(item["doc"], text="")
        s = json.dumps({k: v for k, v in out.items() if v is not None}, ensure_ascii=False, separators=(",", ":"))
    return s
