"""(v1.22) 로컬 사건 길 — 시트 「받은 사건」과 같은 줄 꼴(시각 · 누가 · key · 종류 · 글)을 이 맥의 파일에 덧붙이는 길.

AI CTO(음성 앞단 voice/) 보드 화면은 대시보드의 구글 로그인 · 시트 쓰기를 쓸 수 없다. 그래서 앞단이 이 파일에 한 줄씩 덧붙이면
(`~/.claude/change-board/local-events.jsonl`, 덧붙이기만 · 한 줄 = JSON 하나) 수집기가 회차마다 시트 줄과 같은 처리기(events.Processor)로 읽는다.
- 같은 처리 · 같은 기록: 줄 꼴이 같고 종류 · key 확인 · 단계 확인 · 결과 글 · events.json 기록 · inbox 줄 · record.md 피드백이 시트 줄과 같다.
  다른 점은 둘뿐 — 시트 F · G 칸에 쓰지 않고(이 줄은 시트에 없다), 결과는 events.json 의 `local:<id>` 기록에 남는다(앞단이 읽어 카드에 보임).
- 중복 거름: 줄마다 `id` 가 있고 지문은 `local:<id>` — 한 번 처리한 줄은 다시 처리하지 않는다.
- 누가: 접속 키 주인(PO) = LOCAL_WHO 고정. 「역할」 탭 · owners.json 검사를 거치지 않고 PO 로 본다 — 그러나 이 길로 받는 종류는 LOCAL_KINDS 뿐이고
  (되돌릴 수 없는 승인 · 문서 승인 · 새 요청 · 조사는 시트 길만), 시트 줄이 LOCAL_WHO 를 써도 이 예외는 적용되지 않는다(지문이 `local:` 인 줄만).
- 오래된 줄: KEEP_DAYS 일이 지난 줄은 읽지 않고 파일에서 걷어 낸다(오래 묵은 Accept 가 뒤늦게 돌지 않게).
"""
import fcntl
import json
import os
import time
import uuid

from . import config
from .core import iso

LOCAL_WHO = "po@local.voice-front"
LOCAL_KINDS = ("accept", "feedback", "hold", "unhold", "drop", "video", "qa-ask")
KEEP_DAYS = 14
FP_PREFIX = "local:"
TEXT_MAX = 4000


def path(state_dir=None):
    """state_dir 를 받으면 그 폴더(음성 앞단은 자기 설정의 장부 폴더를 넘긴다 — 수집기 설정을 import 시점에 굳히지 않게)."""
    return os.path.join(state_dir or config.STATE_DIR, "local-events.jsonl")


def fp_of(entry):
    return FP_PREFIX + str(entry["id"])


def row_of(entry):
    """시트 줄과 같은 7칸(A~G) — 처리 시각 · 결과 칸은 비어 있다."""
    return [entry["at"], entry["who"], entry["key"], entry["kind"], entry["text"], "", ""]


def append(key, kind, text="", now=None, state_dir=None):
    """한 줄 덧붙이기 → 덧붙인 줄(dict). 종류 · key 꼴이 틀리면 ValueError(처리기가 다시 확인하지만 파일에 쓰레기를 남기지 않는다)."""
    if kind not in LOCAL_KINDS:
        raise ValueError("로컬 사건으로 받지 않는 종류: %s" % kind)
    key = str(key or "").strip()
    short, _, name = key.partition("/")
    if not short or not name or "/" in name or any(ch.isspace() for ch in key):
        raise ValueError("key 꼴이 틀림")
    text = str(text or "").strip()[:TEXT_MAX]
    entry = {"id": uuid.uuid4().hex[:12], "at": iso(now if now is not None else time.time()), "who": LOCAL_WHO,
             "key": key, "kind": kind, "text": text}
    os.makedirs(state_dir or config.STATE_DIR, exist_ok=True)
    line = (json.dumps(entry, ensure_ascii=False) + "\n").encode("utf-8")
    fd = os.open(path(state_dir), os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        os.write(fd, line)
    finally:
        os.close(fd)
    return entry


def _parse(raw):
    out = []
    for ln in raw.splitlines():
        try:
            d = json.loads(ln)
        except ValueError:
            continue
        if isinstance(d, dict) and all(isinstance(d.get(k), str) and d.get(k) for k in ("id", "at", "key", "kind")):
            d.setdefault("who", LOCAL_WHO)
            d["who"] = LOCAL_WHO       # 파일에 무엇이 적혀 있든 이 길의 사람은 접속 키 주인
            d["text"] = str(d.get("text") or "")
            out.append(d)
    return out


def _recent(entries, now):
    from .core import to_epoch
    cut = (now if now is not None else time.time()) - KEEP_DAYS * 86400
    out = []
    for d in entries:
        try:
            t = to_epoch(d["at"])
        except Exception:
            t = None
        if t is not None and t >= cut:
            out.append(d)
    return out


def read(now=None, state_dir=None):
    """처리할 후보 줄들(KEEP_DAYS 가 지난 줄 · 깨진 줄은 뺌)."""
    try:
        with open(path(state_dir), encoding="utf-8") as f:
            return _recent(_parse(f.read()), now)
    except OSError:
        return []


def prune(now=None, state_dir=None):
    """오래된 · 깨진 줄을 파일에서 걷어 낸다. 덧붙이는 쪽과 같은 잠금을 잡고 같은 파일(inode)을 그 자리에서 고쳐 쓴다(덧붙인 줄을 잃지 않게). → 걷어 낸 줄 수."""
    try:
        fd = os.open(path(state_dir), os.O_RDWR)
    except OSError:
        return 0
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        with os.fdopen(os.dup(fd), "r", encoding="utf-8") as f:
            raw = f.read()
        lines = [x for x in raw.splitlines() if x.strip()]
        keep = _recent(_parse(raw), now)
        if len(keep) == len(lines):
            return 0
        body = "".join(json.dumps(d, ensure_ascii=False) + "\n" for d in keep).encode("utf-8")
        os.ftruncate(fd, 0)
        os.lseek(fd, 0, os.SEEK_SET)
        os.write(fd, body)
        return len(lines) - len(keep)
    finally:
        os.close(fd)
