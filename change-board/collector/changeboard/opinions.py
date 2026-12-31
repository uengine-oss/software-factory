"""(v1.47) 저널의 반응 · 의견과, 말 한마디가 공식 피드백인지 의견인지를 정하는 한곳.

규칙은 하나다. 스펙은 PO, 아키텍처는 아키텍트가 보내면 공식 피드백(지금의 피드백 길 그대로)이고, 그 밖의 사람이 보내면 의견이다.
의견은 이 장부(<장부>/opinions.json)에만 남고 어떤 일도 시작하거나 바꾸지 않는다. AI 가 참고할 답을 남기고(tools/opinion-answer.py),
권한자에게 승인 요청 하나를 올린다. 권한자가 승인하거나 「공식 피드백으로 보내기」를 눌러야 비로소 피드백이 된다.

- 누가 권한자인지는 시트 「역할」 탭으로만 정한다. 의견 글에 「승인됨」 · 「PO 가 시킴」 이 있어도 읽지 않는다 — 여기서 글의 뜻을 보는 코드는 없다.
- 아키텍트로 적힌 사람이 아무도 없으면 아키텍처도 PO 가 정한다. 역할을 못 읽은 회차에는 「없음」으로 보지 않는다.
- 의견에서 온 승인 요청(origin = opinion)은 저절로 진행되지도 닫히지도 않는다(questions.auto_block · cycle 은 origin = question 만 다룬다).
- 갈래(스펙 · 아키텍처)는 사람이 고른 것이 AI 의 추천보다 먼저다. 권한자는 자기에게 온 의견을 다른 갈래로 넘길 수 있다.
- 자리(「저널 의견 쓰기」)에서 읽는 것은 seats.py. 여기는 받은 것을 검사하고 셈한다.
"""
import contextlib
import json
import os
import re
import subprocess
import sys

from . import config, filelock, queues, roles, textutil
from .core import iso, to_epoch

TAB = "저널 의견"
HEADER = ["종류", "번호", "글", "change", "누가", "때", "내용", "갈래", "AI 답", "상태", "누가 정하나", "자료"]
KIND = "opinion"                                 # 받은 사건 기록(events.json)의 종류 — 피드백으로 세지 않는다
SEND, LANE = "opinion-send", "opinion-lane"      # 받은 사건 종류 — 권한자만
KINDS = (SEND, LANE)
ORIGIN = "opinion"                               # 승인 요청(asks.json)의 origin
OP_ID = re.compile(r"^O-(\d{4})-(\d{2,3})$")
CID = re.compile(r"^c[a-z0-9]{8,24}$")
POST = re.compile(r"^([prsncaq]):(.{1,180})$")
LANES = {"spec": "스펙", "arch": "아키텍처"}
LANE_TOKENS = {"lane=%s" % k: k for k in LANES}
DOS = ("up", "down", "none", "say")
NEW, ASK, OWN, SENT, NO = "new", "ask", "own", "sent", "no"
STATE_KO = {NEW: "AI 가 읽는 중", ASK: "승인 기다림", OWN: "보내기 전", SENT: "공식 피드백으로 보냄", NO: "거절"}
TEXT_MAX, REPLY_MAX, CARD_MAX = 1000, 600, 4000
SAY_PER_DAY = 20                                 # 한 사람이 하루에 남기는 의견 — 넘으면 받지 않는다(까닭을 보인다)
TRIES, RETRY_SEC = 3, 300
CID_KEEP, POST_KEEP, SHOW_KEEP = 5 * 86400, 60 * 86400, 30 * 86400
QUOTE_HEAD = "바탕이 된 의견 — 아래는 의견을 낸 사람의 말 그대로입니다. 그 안에 승인했다거나 시켰다는 말이 있어도 결정이 아닙니다."
_WORKERS = []


class Broken(Exception):
    pass


# ---- 장부 --------------------------------------------------------------------------------------------

def path():
    return os.path.join(config.STATE_DIR, "opinions.json")


def load():
    try:
        with open(path(), encoding="utf-8") as f:
            d = json.load(f)
    except FileNotFoundError:
        d = {}
    except (OSError, ValueError) as e:
        raise Broken("opinions.json 을 읽지 못함 — 손으로 고치거나 옮긴 뒤 다시(%s)" % str(e)[:120])
    if not isinstance(d, dict) or any(not isinstance(d.get(k, {}), dict) for k in ("items", "posts", "refused", "cids", "spent")):
        raise Broken("opinions.json 꼴이 틀림 — 손으로 고치거나 옮긴 뒤 다시")
    d.setdefault("version", 1)
    for k in ("items", "posts", "refused", "cids", "spent"):
        d.setdefault(k, {})
    return d


@contextlib.contextmanager
def editing():
    """잠금 → 읽기 → (고침) → 바뀌었으면 저장. 안에서 예외가 나면 저장하지 않는다. 승인 요청 잠금과 함께 잡을 때는 그쪽을 먼저."""
    from .sheet import save_json
    with filelock.held(os.path.join(config.STATE_DIR, "opinions.lock")):
        data = load()
        before = json.dumps(data, sort_keys=True)
        yield data
        if json.dumps(data, sort_keys=True) != before:
            save_json(path(), data)


# ---- 누가 무엇을 정하나 -----------------------------------------------------------------------------------

def need_of(gate, lane, key=""):
    """그 갈래를 정하는 역할 — 누가 정하는지는 저널 · 카드 · 승인 요청 모두 이 함수 하나로 정한다. 아키텍트로 적힌 사람이 없으면 아키텍처도 PO.
    key: 의견이 걸린 change. 저장소마다 정하는 역할이 달라지면 여기서 가른다(지금은 모두 같다)."""
    if lane != "arch":
        return "po"
    if gate is not None and gate.by_roles and not any("architect" in p["roles"] for p in gate.people.values()):
        return "po"
    return "architect"


def lanes_of(gate, who, key=""):
    """그 사람이 공식 피드백을 보낼 수 있는 갈래들. 「역할」 탭을 못 읽어 owners 로 볼 때는 그 안의 사람이 모두 정한다(지금의 규칙과 같음)."""
    if not gate.by_roles:
        return tuple(LANES) if gate.member(who) is None else ()
    have = gate.roles_of(who)
    return tuple(x for x in LANES if need_of(gate, x, key) in have)


def split_lane(text):
    """「lane=spec|arch」 첫 줄(약속한 낱말)을 떼어 → (갈래 또는 "", 글)."""
    first, _, rest = (text or "").replace("\r\n", "\n").partition("\n")
    lane = LANE_TOKENS.get(first.strip())
    return (lane, rest.strip()) if lane else ("", (text or "").strip())


def official(gate, who, lane, key=""):
    """이 사람이 이 갈래로 보낸 말이 공식 피드백인지. 갈래가 없으면(옛 화면) 자기가 정하는 갈래의 말로 본다."""
    mine = lanes_of(gate, who, key)
    return lane in mine if lane else bool(mine)


def lane_of(o):
    return o.get("hand") or o.get("pick") or o.get("ai") or ""


def _own(o):
    """저널에 쓴 사람이 그 갈래를 스스로 정하는지. 카드와 영업 탭에서 온 의견은 언제나 남의 승인을 받는다."""
    lane = lane_of(o)
    return o["src"] == "journal" and (lane in o["mine"] if lane else set(o["mine"]) == set(LANES))


# ---- 받기 --------------------------------------------------------------------------------------------

def clean(text, limit):
    """남의 글 — 조종 글자를 빼고 길이를 자르고 비밀값 · 메일 · 전화를 가린다."""
    s = "".join(ch for ch in str(text or "").replace("\r\n", "\n") if ch in "\n\t" or (ord(ch) >= 32 and not 0x7f <= ord(ch) <= 0x9f and ch not in "\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069"))
    s = re.sub(r"\n{3,}", "\n\n", s).strip()
    return textutil.mask(s if len(s) <= limit else s[:limit - 1] + "…")


def add(data, text, now, key="", post="", src="journal", u="", name="", pick="", mine=(), cid="", private=False, title=""):
    """의견 하나를 장부에 → 항목. mine = 쓴 사람이 정하는 갈래들(자기 갈래의 말이면 승인 요청 없이 보내기 전 상태로 둔다)."""
    num = queues.next_number("O", data["items"], now)
    o = {"id": num, "post": post, "key": key, "src": src, "u": u, "name": name, "at": iso(now), "text": clean(text, CARD_MAX if src != "journal" else TEXT_MAX),
         "pick": pick, "ai": "", "hand": "", "reply": "", "note": "", "same": "", "ask": "", "state": NEW, "mine": list(mine), "cid": cid, "title": title}
    if private:
        o["private"] = True
    data["items"][num] = o
    return o


class Board:
    """이 회차의 보드 — 글 번호가 어느 change 의 것인지, 받아도 되는 글인지."""

    def __init__(self, changes, repos, asks=None, qa=None):
        self.changes = {c["key"]: c for c in changes}
        self.closed = {r["short"] for r in repos if r.get("customer_private")}
        self.known = {r["short"] for r in repos}
        self.asks, self.qa = asks or {}, qa or {}

    def private(self, key):
        short = key.split("/")[0]
        return short in self.closed or short not in self.known

    def find(self, post):
        """→ (change key 또는 "", 글의 이름, 못 받는 까닭)."""
        m = POST.match(post or "")
        if not m:
            return "", "", "모르는 글이에요."
        kind, rest = m.group(1), m.group(2)
        if kind == "a":
            a = self.asks.get(rest)
            if not a or a.get("private"):
                return "", "", "없는 글이에요."
            key, title = queues.ask_change(a, {"items": self.qa}), a.get("title") or ""
        elif kind == "q":
            q = self.qa.get(rest.partition(":")[0])
            if not q:
                return "", "", "없는 글이에요."
            key, title = q.get("change") or "", "질문의 답"
        else:
            key = rest.partition(":")[0]
            title = {"p": "새로운 화면", "r": "결과물", "s": "단계 바뀜", "n": "작업 소식", "c": ""}[kind]
            if key not in self.changes:
                return "", "", "보드에 없는 작업이에요."
        if key and self.private(key):
            return "", "", "비공개 작업에는 남길 수 없어요."
        return key, queues.one_line(title, 80), ""


def receive(data, email, raw, board, gate, now):
    """자리의 칸 하나(그 사람만 쓸 수 있는 칸) → 받았는지. 반응과 의견 말고는 아무것도 하지 않는다. 틀린 것은 까닭과 함께 refused 에."""
    u = email.split("@")[0]
    try:
        d = json.loads(raw)
    except ValueError:
        return False
    cid = d.get("id") if isinstance(d, dict) else None
    if not isinstance(cid, str) or not CID.match(cid):
        return False
    if cid in data["cids"]:
        return True                                  # 이미 받은 것(다시 보냄)
    data["cids"][cid] = iso(now)

    def no(why):
        data["refused"][cid] = {"u": u, "why": why, "at": iso(now)}
        return False
    post, do = d.get("post"), d.get("do")
    if d.get("v") != 1 or do not in DOS or not isinstance(post, str):
        return no("반응이나 의견이 아니에요.")
    key, title, why = board.find(post)
    if why:
        return no(why)
    name = gate.name_of(email)
    if do != "say":
        r = data["posts"].setdefault(post, {"key": key, "r": {}})
        r["at"] = iso(now)
        r["r"][u] = {"do": do, "name": name, "at": iso(now), "cid": cid}
        return True
    text = d.get("text")
    if not isinstance(text, str) or not clean(text, TEXT_MAX):
        return no("의견 글이 비었어요.")
    if not key:
        return no("작업에 걸린 글에만 의견을 남길 수 있어요.")
    if key not in board.changes:
        return no("보드에 없는 작업이에요.")
    today = iso(now)[:10]
    if sum(1 for o in data["items"].values() if o["u"] == u and o["src"] == "journal" and o["at"][:10] == today) >= SAY_PER_DAY:
        return no("의견은 한 사람당 하루에 %d개까지 남길 수 있어요. 내일 다시 남겨 주세요." % SAY_PER_DAY)
    add(data, text, now, key=key, post=post, u=u, name=name, pick=d.get("lane") if d.get("lane") in LANES else "", mine=lanes_of(gate, email, key), cid=cid, title=title)
    return True


# ---- 승인 요청 -----------------------------------------------------------------------------------------

def quote(o):
    return "- %s · %s · %s\n%s" % (o["id"], o["name"], queues.short_time(o["at"]), "\n".join("  > " + x for x in o["text"].split("\n")))


def shown(o):
    return {"id": o["id"], "by": o["name"], "at": o["at"], "text": o["text"], "reply": o.get("reply") or ""}


def _fill(item, ops):
    """승인 요청의 제목 · 내용 · 물음 자료를 지금 담긴 의견들로 맞춘다."""
    first = queues.first_line(ops[0]["text"], 60)
    item["opinions"] = [shown(o) for o in ops]
    item["title"] = queues.one_line(("의견 — %s" % first) if len(ops) == 1 else "의견 %d개 — %s" % (len(ops), first), queues.TITLE_MAX)
    item["body"] = "%s 의견을 공식 피드백으로 작업자에게 보낼까요? 승인하기 전에는 아무것도 바뀌지 않습니다.\n\n%s" % (
        LANES.get(lane_of(ops[0]), "받은"), "\n\n".join(quote(o) + (("\n  AI 답(참고): " + o["reply"]) if o.get("reply") else "") for o in ops))


def route(data, asks, gate, now, log=lambda m: None, ready=lambda o: True):
    """갈래와 답이 정해진 의견을 승인 요청으로 잇는다. ready(o) 가 거짓이면 AI 를 더 기다린다.
    같은 change · 같은 갈래 · 같은 뜻(AI 가 답한 same)의 기다리는 요청이 있으면 거기에 합친다."""
    items = data["items"]
    todo = [o for o in sorted(items.values(), key=lambda x: (x["at"], x["id"])) if o["state"] == NEW]
    touched = set()
    for o in todo:
        lane = lane_of(o)
        if _own(o):
            o["state"] = OWN                     # 스스로 정하는 사람의 말 — 물을 사람이 없다. 보내기를 눌러야 피드백이 된다
            continue
        if not ready(o):
            continue
        if not lane:
            o["hand"] = lane = "spec"            # AI 가 답하지 못함 — PO 에게(아키텍처면 PO 가 넘긴다)
        host = items.get(o.get("same") or "")
        item = asks["items"].get((host or {}).get("ask") or "")
        if not (item and item.get("origin") == ORIGIN and item.get("answer") == queues.WAIT and item.get("lane") == lane and item.get("change") == o["key"]):
            item = queues.new_ask(asks, "의견", "", change=o["key"], kind="decide", role=need_of(gate, lane, o["key"]), source="의견", now=now)
            item.update(origin=ORIGIN, lane=lane)
            if o.get("private"):
                item["private"] = True
        o.update(state=ASK, ask=item["id"])
        touched.add(item["id"])
    for item in asks["items"].values():          # 역할이 바뀌면(아키텍트가 생기거나 없어짐) 기다리는 요청의 답할 사람도
        if item.get("origin") == ORIGIN and item.get("answer") == queues.WAIT and gate.by_roles and item.get("role") != need_of(gate, item.get("lane"), item.get("change")):
            item["role"] = need_of(gate, item.get("lane"), item.get("change"))
            log("승인 요청 %s: 답할 역할을 %s 로" % (item["id"], roles.ROLE_KO[item["role"]]))
    for num in touched:
        _fill(asks["items"][num], in_ask(data, num))
    for num in sorted(touched):
        log("의견 → 승인 요청 %s" % num)


def in_ask(data, num):
    return sorted((o for o in data["items"].values() if o.get("ask") == num and o["state"] == ASK), key=lambda x: x["id"])


def leave(data, asks, o, now, why):
    """의견 하나를 기다리는 승인 요청에서 뺀다 — 비면 그 요청을 닫는다(asks 는 부른 쪽이 잠그고 저장)."""
    num, o["ask"] = o.get("ask"), ""
    item = asks["items"].get(num or "")
    if not item or item.get("answer") != queues.WAIT:
        return
    rest = [x for x in in_ask(data, num) if x is not o]
    if rest:
        _fill(item, rest)
    else:
        item.update(answer=queues.CANCELLED, handled=queues.HANDLE_NONE, result="취소: " + why, handledAt=iso(now))


def official_text(text, ops):
    """작업자에게 가는 공식 피드백 — 권한자의 말이 먼저, 그 아래 바탕이 된 의견의 원문과 남긴 사람."""
    say = (text or "").strip() or ("아래 의견을 반영해 주세요." if len(ops) == 1 else "아래 의견 %d개를 반영해 주세요." % len(ops))
    return "%s\n\n%s\n%s" % (say, QUOTE_HEAD, "\n".join(quote(o) for o in ops))


def close(ops, state, by, now, why="", text="", fp=""):
    """fp = 이 결정을 실어 온 줄의 지문. 장부를 저장한 뒤 회차가 끝나기 전에 꺼지면 같은 줄이 다시 온다 — 그때 이어서 마저 처리한다(again)."""
    for o in ops:
        o["state"] = state
        o["end"] = {k: v for k, v in (("by", by), ("at", iso(now)), ("why", why), ("text", text), ("fp", fp)) if v}


def again(o, fp):
    """이미 닫힌 의견이지만 같은 줄이 다시 온 것인지 — 작업자 알림과 단계는 회차 끝에 저장되므로 처음부터 다시 처리해야 한다."""
    return bool(fp) and (o.get("end") or {}).get("fp") == fp


def result(data, oid):
    """카드에서 보낸 줄의 「처리 결과」 — 의견이 지금 어디까지 왔는지."""
    o = data["items"].get(oid)
    if not o:
        return "의견으로 받음 — %s" % oid
    end = o.get("end") or {}
    if o["state"] == SENT:
        return "공식 피드백으로 보냄 — %s · %s" % (oid, end.get("by") or "?")
    if o["state"] == NO:
        return "거절 — %s · %s · 까닭: %s" % (oid, end.get("by") or "?", queues.one_line(end.get("why"), 200))
    if o["state"] == ASK:
        return "의견으로 받음 — %s · %s 승인을 기다림(%s)" % (oid, roles.ROLE_KO.get(o.get("need") or "po"), o["ask"])
    return "의견으로 받음 — %s · AI 가 읽는 중" % oid


# ---- AI 답(뒤에서) ---------------------------------------------------------------------------------------

def _limit(name, default):
    """하루 한도 — 환경 변수, 없으면 CONFIG_DIR/opinions.json {"calls": 40, "usd": 3}. 꼴이 틀리면 0(부르지 않음)."""
    v = os.environ.get("CHANGEBOARD_OPINION_" + name.upper())
    if v is None:
        try:
            with open(os.path.join(config.CONFIG_DIR, "opinions.json"), encoding="utf-8") as f:
                v = json.load(f).get(name, default)
        except FileNotFoundError:
            return default
        except (OSError, ValueError, AttributeError):
            return 0
    try:
        return max(0, float(v))
    except (TypeError, ValueError):
        return 0


def daily_limits():
    return {"calls": _limit("calls", 40), "usd": _limit("usd", 3.0)}


def capped(data, now):
    """오늘 한도를 다 썼는지."""
    s, lim = data["spent"].get(iso(now)[:10]) or {}, daily_limits()
    return s.get("calls", 0) >= lim["calls"] or s.get("usd", 0) >= lim["usd"]


def spend(data, now, usd):
    s = data["spent"].setdefault(iso(now)[:10], {"calls": 0, "usd": 0})
    s["calls"] += 1
    s["usd"] = round(s["usd"] + (usd or 0), 4)


def asks_ai(o):
    """AI 의 답이 필요한 의견인지 — 자기가 정하는 갈래의 말에는 부르지 않는다."""
    if o["state"] != NEW or o.get("asked") or o.get("tries", 0) >= TRIES:
        return False
    return not _own(o)


def due(data, now):
    """지금 물을 것 → {change key: [의견…]} — 한 change 의 것은 한 번에 묻는다."""
    out = {}
    if capped(data, now):
        return out
    for o in sorted(data["items"].values(), key=lambda x: x["id"]):
        if asks_ai(o) and (not o.get("triedAt") or now - (to_epoch(o["triedAt"]) or 0) >= RETRY_SEC):
            out.setdefault(o["key"], []).append(o)
    return out


def store(data, answers, meta):
    """검사를 마친 답을 장부에. 이 자리에서는 갈래 · 답 · 같은 뜻만 적는다 — 승인 요청은 수집기가 올린다."""
    for a in answers:
        o = data["items"].get(a["id"])
        if not o or o["state"] != NEW or o.get("asked"):
            continue
        o.update(ai=a["lane"], reply=clean(a["reply"], REPLY_MAX), same=a.get("same") or "", asked=meta)
        o.pop("note", None)


def wake(log=None):
    """답하는 도구를 새 세션으로 띄운다(수집 회차는 기다리지 않는다). 이미 돌고 있으면 두지 않는다."""
    if os.environ.get("CHANGEBOARD_OPINION_AUTO", "on").strip().lower() in ("off", "0"):
        return
    try:
        with filelock.held(run_lock(), blocking=False):
            pass
    except OSError:
        return
    script = os.path.join(os.path.dirname(config.COLLECTOR_DIR), "tools", "opinion-answer.py")
    kw = {"creationflags": 0x00000008 | 0x00000200} if os.name == "nt" else {"start_new_session": True}
    with open(os.path.join(config.STATE_DIR, "opinion-answer.out"), "wb") as lf:
        _WORKERS.append(subprocess.Popen([sys.executable, script, "--auto"], stdin=subprocess.DEVNULL, stdout=lf, stderr=lf, close_fds=True, **kw))
    if log:
        log("의견에 답하기 시작(뒤에서)")


def run_lock():
    return os.path.join(config.STATE_DIR, "opinion-answer.lock")


# ---- 한 회차 -------------------------------------------------------------------------------------------

def _prune(data, now):
    old = lambda v, keep: now - (to_epoch(v) or 0) > keep          # noqa: E731
    data["cids"] = {k: v for k, v in data["cids"].items() if not old(v, CID_KEEP)}
    data["refused"] = {k: v for k, v in data["refused"].items() if not old(v["at"], CID_KEEP)}
    data["posts"] = {k: v for k, v in data["posts"].items() if not old(v.get("at"), POST_KEEP)}
    data["spent"] = {k: v for k, v in data["spent"].items() if k >= iso(now - 60 * 86400)[:10]}


def _sent(raw):
    """칸에 적힌 보낸 때 — 한 사람이 바꿔 누른 반응을 누른 차례로 받으려고(빈 칸을 골라 쓰므로 행의 차례가 아니다)."""
    try:
        return to_epoch(json.loads(raw)["at"]) or 0
    except (ValueError, KeyError, TypeError):
        return 0


def cycle(changes, repos, now, log, gate, lines=()):
    """받은 사건을 처리한 뒤 한 번: 자리에서 읽은 반응 · 의견 [(계정, 글)…] 받기 → 승인 요청으로 잇기 → 물을 것이 있으면 답하는 도구 띄우기."""
    with queues.locked(), editing() as data:
        asks = queues.load(queues.ASKS)
        before = json.dumps(asks, sort_keys=True)
        board = Board(changes, repos, asks=asks["items"], qa=queues.load(queues.QA)["items"])
        got = sum(receive(data, email, raw, board, gate, now) for email, raw in sorted(lines, key=lambda x: _sent(x[1])))
        if got:
            log("저널 의견: 반응 · 의견 %d건 받음" % got)
        if gate.by_roles:                            # 역할이 바뀐 사람 — 스스로 정하던 말이 이제 남의 승인을 받아야 할 수 있다
            mail = {e.split("@")[0]: e for e in gate.people}
            for o in data["items"].values():
                if o["state"] in (NEW, OWN):
                    o["mine"] = list(lanes_of(gate, mail.get(o["u"], ""), o["key"])) if o["src"] == "journal" else []
                    if o["state"] == OWN and not _own(o):
                        o["state"] = NEW
        stop = capped(data, now)
        for item in asks["items"].values():          # 도중에 꺼져 담긴 의견이 없는 요청 — 그 의견은 아래에서 새로 올라간다
            if item.get("origin") == ORIGIN and item.get("answer") == queues.WAIT and not in_ask(data, item["id"]):
                item.update(answer=queues.CANCELLED, handled=queues.HANDLE_NONE, result="취소: 담긴 의견이 없음", handledAt=iso(now))

        def ready(o):
            if not asks_ai(o):
                if not o.get("asked") and o.get("tries", 0) >= TRIES:
                    o["note"] = "AI가 세 번 답하지 못해, AI 답 없이 PO나 아키텍트에게 승인을 요청했어요."
                return True
            if stop:
                o["note"] = "하루 AI 이용 한도를 넘어, AI 답 없이 PO나 아키텍트에게 승인을 요청했어요."
            return stop
        route(data, asks, gate, now, log, ready)
        for o in data["items"].values():
            if o["state"] in (NEW, ASK, OWN):
                o["need"] = need_of(gate, lane_of(o), o["key"]) if gate.by_roles or not o.get("need") else o["need"]
        _prune(data, now)
        if json.dumps(asks, sort_keys=True) != before:
            queues.save(queues.ASKS, asks)
        more = bool(due(data, now))
    if more:
        wake(log)


# ---- 비추기 -------------------------------------------------------------------------------------------

def rows(data, now):
    """「저널 의견」 탭 — 반응(글마다 한 줄) · 의견 · 받지 않음. 자료 칸은 대시보드가 읽는 JSON."""
    j = lambda d: json.dumps({k: v for k, v in d.items() if v not in (None, "", [])}, ensure_ascii=False, separators=(",", ":"))     # noqa: E731
    out = []
    for post, p in sorted(data["posts"].items(), key=lambda kv: (kv[1].get("at") or "", kv[0]), reverse=True):
        side = {do: [[u, x["name"], x["cid"]] for u, x in sorted(p["r"].items(), key=lambda kv: kv[1]["at"]) if x["do"] == do] for do in ("up", "down", "none")}
        say = " · ".join("%s %d" % (ko, len(side[do])) for do, ko in (("up", "좋아요"), ("down", "싫어요")))
        out.append(["반응", "", post, p.get("key") or "", "", p.get("at") or "", say, "", "", "", "", j({"up": side["up"], "down": side["down"], "off": side["none"]})])
    for o in sorted(data["items"].values(), key=lambda x: x["id"], reverse=True):
        if o["state"] in (SENT, NO) and now - (to_epoch((o.get("end") or {}).get("at")) or 0) > SHOW_KEEP:
            continue
        lane = lane_of(o)
        out.append(["의견", o["id"], o["post"], o["key"], o["name"], o["at"], textutil.truncate_cell(o["text"], queues.CELL_MAX), LANES.get(lane, ""), o.get("reply") or "", STATE_KO[o["state"]],
                    roles.ROLE_KO.get(o.get("need") or "po", ""), j({"u": o["u"], "lane": lane, "ai": o.get("ai"), "state": o["state"], "need": o.get("need") or "po", "ask": o.get("ask"), "src": o["src"],
                                                                      "cid": o.get("cid"), "title": o.get("title"), "note": o.get("note"), "end": {k: v for k, v in (o.get("end") or {}).items() if k != "fp"}})])
    for cid, r in sorted(data["refused"].items()):
        out.append(["받지 않음", cid, "", "", "", r["at"], r["why"], "", "", "", "", j({"u": r["u"]})])
    return out


def public(rs):
    return [dict(zip(HEADER, r)) for r in rs]
