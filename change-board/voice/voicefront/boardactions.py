"""보드 카드의 결정 단추(Accept · 피드백 · 질문하기 · 보류 · 보류 풀기 · 버림 · 영상 만들기 · 물음 답) — AI CTO 의 보드에서 곧바로 결정한다.

배경: 사람이 AI CTO 에서 「승인합니다」라고 하면 「그건 화면에서 해 주세요」라고 답하는데, 그 화면(AI CTO 보드)에 단추가 없었다(12-20 녹화).
대시보드(dashboard/app.js)는 구글 로그인으로 시트 「받은 사건」에 한 줄을 덧붙인다. AI CTO 는 그 로그인을 쓸 수 없으므로
**로컬 사건 길**을 쓴다 — 수집기가 읽는 이 맥 파일(local-events.jsonl)에 같은 꼴의 줄(시각 · 누가 · key · 종류 · 글)을 덧붙이면
수집기가 다음 회차(1분 안)에 시트 줄과 같은 처리기로 처리한다(collector/changeboard/localevents.py · CONTRACT v1.22). 이 모듈은 그 파일에 덧붙이는 유일한 곳이다.

- (v1.33) 단추와 확인 창은 끼운 대시보드 화면(dash.py)의 것이다. 이 모듈은 보내기 전에 다시 막는다 — 종류(allowed_kinds) · 단계(actions_for) · 물음(submit_answer: PO 의 물음 · 아직 답하지 않음 · 고른 꼴 · 되돌리기 어려운 것은 확인한 표시).
- 권한: 이 맥(127.0.0.1 — 외부 전용 서버 · tailnet 머리글이 아닌 요청)은 모든 단추. 외부 접속(ngrok 접속 키)은 Accept · 버림 · 물음 답을 기본으로
  거부한다(VOICE_REMOTE_ACTIONS=accept,drop,answer 로 열 수 있다 — 되돌리기 어려운 물음은 열어도 거부). 피드백 · 보류 · 보류 풀기 · 영상 만들기는 외부에서도 된다.
- 누가: 접속 키 주인(PO) — 줄의 who 는 수집기가 LOCAL_WHO 로 정한다(이 길의 줄만 PO 로 본다).
- Accept 의 검수한 머리(`head=<sha>`)는 화면이 보내는 값이 아니라 **서버가 지금 스냅숏의 PR 머리**를 읽어 싣는다(대시보드가 스냅숏의 머리를 싣는 것과 같음 —
  검수 뒤 머리가 바뀌면 수집기가 멈춘다).
- 처리 결과: 수집기가 events.json 의 `local:<id>` 기록에 남긴 결과와 actions.json 의 Accept 진행을 읽어 카드에 보인다.
- 뜻을 판단하지 않는다. 결과 글의 갈래(처리 중 · 진행 · 막힘 · 됨)는 계약이 정한 앞머리 낱말(CONTRACT 「받은 사건」)로만 나눈다.
"""
from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse

from . import collector_path  # noqa: F401  (수집기 모듈 경로)
from .board import _load_json as _board_load, mask
from .tunnel import person_of
from changeboard import localevents, questions, queues  # noqa: E402

# 단계 — 대시보드 STAGES 의 이름(수집기가 계산)
END_STAGES = ("종료", "버림")
VIDEO_STAGES = ("구현 중", "검수 대기", "병합 실패", "스펙 반영 대기")  # dashboard VIDEO_STAGES
ACCEPT_STAGES = ("검수 대기", "병합 실패")  # 병합 실패는 열린 PR 일 때만(v1.11)
# 이 화면이 보내는 종류 — 수집기가 로컬 사건으로 받는 종류가 늘어도(이 컴퓨터의 대시보드가 있는 설치판) 여기의 단추와 외부 접속의 허용은 그대로다
KINDS = tuple(k for k in ("accept", "feedback", "hold", "unhold", "drop", "video", "qa-ask", "answer") if k in localevents.LOCAL_KINDS)
REMOTE_DEFAULT = ("feedback", "qa-ask", "hold", "unhold", "video")  # 외부 접속에서 기본으로 되는 것(Accept · 버림은 설정으로)
REMOTE_OPENABLE = ("accept", "drop", "answer")  # answer 를 열어도 되돌리기 어려운 물음(questions.is_hard)은 이 맥 화면에서만
KIND_KO = {"accept": "Accept", "feedback": "피드백", "hold": "보류", "unhold": "보류 풀기", "drop": "버림", "video": "영상 만들기", "qa-ask": "질문하기", "answer": "답"}
DEPLOY_KIND_KO = {"sql": "운영 SQL", "homepage": "홈페이지", "dashboard": "대시보드", "k8s": "k8s PR", "check": "배포 확인"}
FB_PLACEHOLDER = "무엇을 고치면 좋을지 적어 주세요 — 그 change 의 작업자에게 그대로 전해져요."
FB_PLACEHOLDER_END = "무엇을 고치면 좋을지 적어 주세요 — 끝난 change 라 이 글로 후속 change(재작업)를 만들어요."
DROP_WARN = "이 change 의 작업 트리 · 로컬 가지 · 원격 가지를 지워요. PR 은 닫아요. 이 컴퓨터에 14일 동안 보관본이 남아요(그 뒤 자동으로 지움)."
# 결과 글의 앞머리(CONTRACT 「받은 사건」 — 대시보드 resultClass 와 같은 기준)
BAD_HEADS = ("실패", "거절", "먼저 병합 필요", "작업 트리에 미커밋", "이미 진행 중", "모르는", "병합 실패")
SHOW_RESULT_SEC = 24 * 3600  # 카드에는 처리 중이거나 하루 안에 처리된 사건만(대시보드와 같음)
MAX_EVENTS = 8
TERMINAL_STEPS = ("done", "stopped")


def is_local(request: Request) -> bool:
    """이 맥의 화면인가 — 외부 전용 서버(ngrok)로 온 요청 · tailnet 머리글(tailscale serve 가 붙임) · 루프백이 아닌 상대는 외부로 본다."""
    if request.scope.get("voice_remote"):
        return False
    if request.headers.get("tailscale-user-login") or request.headers.get("x-forwarded-for"):
        return False
    host = request.client.host if request.client else ""
    return host in ("127.0.0.1", "::1", "localhost")


REMOTE_OFF = "__remote_off__"  # extra 에 이 값이 있으면 외부 접속의 결정 단추를 모두 닫는다(VOICE_REMOTE_ALLOW_DELEGATE=0 — 「읽기 · 묻기만」)


def allowed_kinds(local: bool, extra: list[str] | tuple[str, ...] = ()) -> set[str]:
    if local:
        return set(KINDS)
    if REMOTE_OFF in extra:
        return set()
    return set(REMOTE_DEFAULT) | {k for k in extra if k in REMOTE_OPENABLE}


def result_status(result: str | None, done: bool) -> str:
    """pending(수집기가 아직) · progress · bad · ok."""
    r = str(result or "")
    if not done and not r:
        return "pending"
    if r.startswith("진행"):
        return "progress"
    if r.startswith(BAD_HEADS):
        return "bad"
    return "ok"


def _load(path: Path) -> Any:
    try:
        with path.open(encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def find_exact(state_dir: Path, key: str) -> dict | None:
    """key 가 딱 맞는 change 하나(상태를 바꾸는 일이라 비슷한 이름 찾기를 쓰지 않는다)."""
    snap = _load(state_dir / "snapshot.json")
    for c in (snap or {}).get("changes") or []:
        if isinstance(c, dict) and c.get("key") == key:
            return c
    return None


def _events_of(state_dir: Path, key: str, now: float | None = None) -> list[dict]:
    """이 change 에 이 화면이 보낸 사건 — 줄(파일) + 수집기 결과(events.json). 오래된 순."""
    processed = (_load(state_dir / "events.json") or {}).get("processed") or {}
    out = []
    for e in localevents.read(now, state_dir=str(state_dir)):
        if e.get("key") != key:
            continue
        rec = processed.get(localevents.fp_of(e))
        result = (rec or {}).get("result") or ""
        out.append({"id": e["id"], "kind": e["kind"], "at": e["at"], "text": e.get("text") or "",
                    "done": rec is not None, "doneAt": (rec or {}).get("at"), "result": result,
                    "status": result_status(result, rec is not None)})
    out.sort(key=lambda x: x["at"])
    return out


def _accept_progress(state_dir: Path, key: str) -> dict | None:
    a = ((_load(state_dir / "actions.json") or {}).get("actions") or {}).get(key)
    if not isinstance(a, dict):
        return None
    return {"step": a.get("step"), "result": a.get("result") or "", "busy": a.get("step") not in TERMINAL_STEPS}


def _held(c: dict, evs: list[dict]) -> bool:
    """보류 — 스냅숏 칸 · 아직 처리되지 않은 보낸 보류/풀기가 있으면 그쪽(누르자마자 바뀌어 보이게 — 대시보드 isHeld)."""
    held = bool(c.get("hold"))
    pend = [e for e in evs if e["kind"] in ("hold", "unhold") and e["status"] == "pending"]
    if pend:
        held = pend[-1]["kind"] == "hold"
    return held


def _pr_open(c: dict) -> dict | None:
    pr = c.get("pr") if isinstance(c.get("pr"), dict) else None
    return pr if pr and pr.get("number") and pr.get("state") == "OPEN" else None


def waiting_on(c: dict) -> list[dict]:
    """(약속 v1.30) 앞 change 를 기다리는 줄 — 스냅숏 waits 가운데 멈춘 것만(알리기만 하는 영향은 막지 않는다)."""
    return [w for w in c.get("waits") or [] if isinstance(w, dict) and w.get("mode") == "wait"]


def accept_why(c: dict, evs: list[dict], progress: dict | None) -> str:
    """Accept 를 못 받는 까닭(빈 글이면 받는다) — 대시보드 acceptWhy 의 뜻(같은 까닭 글)."""
    stage = c.get("stage")
    pr = _pr_open(c)
    for w in waiting_on(c):
        return (f"대기 중이에요 — {w.get('on')} 의 {'설계 승인' if w.get('until') == 'design' else '병합'}을 기다림(까닭: {w.get('why')}). "
                "조건이 이뤄지거나 대시보드 「기다림」에서 풀면 열려요")
    if stage == "병합 실패":
        if not pr:
            return "열린 PR 이 없어요"
    elif c.get("returned"):
        return "피드백을 받아 고치는 중이에요 — 작업자가 고친 뒤 다시 검수를 요청하면 Accept 를 누를 수 있어요"
    elif stage != "검수 대기":
        return f"검수 대기에서만 보낼 수 있어요(지금: {stage})"
    dep = c.get("deploy") if isinstance(c.get("deploy"), dict) else None
    if dep and dep.get("error"):
        return f"deploy.json 꼴이 틀려요({dep['error']}) — 작업자가 고치면 열려요"
    if _held(c, evs) and stage != "검수 대기":  # (v1.41) 판단 보류의 Accept 는 수집기가 보류를 풀고 이어서 처리한다
        return "보류 중이에요 — 먼저 보류를 풀어 주세요"
    if (progress and progress["busy"]) or any(e["kind"] == "accept" and e["status"] in ("pending", "progress") for e in evs):
        return "보낸 Accept 를 처리하는 중이에요"
    spr = c.get("pr") if isinstance(c.get("pr"), dict) else None
    if pr:
        if pr.get("draft"):
            return "PR 이 초안이에요"
        if pr.get("mergeable") == "CONFLICTING" and stage != "병합 실패":
            return "PR 이 충돌해요"
        if not pr.get("head"):
            return "PR 의 지금 커밋(head)을 아직 몰라요 — 수집기가 5분 안에 시트에 적어요"
    elif spr and spr.get("number") and spr.get("state") == "MERGED":
        return "PR 이 이미 병합됐어요"
    return ""


def _deploy_items(c: dict) -> list[dict]:
    dep = c.get("deploy") if isinstance(c.get("deploy"), dict) else None
    return list((dep or {}).get("items") or []) if dep and not dep.get("error") else []


def _deploy_label(x: dict) -> str:
    kind = x.get("kind")
    target = str(x.get("target") or "")
    if kind == "sql":
        i = target.rfind("(확인 ")  # 대상 글 끝의 「(확인 …)」 꼬리표를 떼는 서식 정리 — 뜻 판단 아님(대시보드 deployLabel 과 같음)
        t = (target[:i] if i >= 0 and target.endswith(")") else target).split("/")[-1]
    elif kind == "dashboard":
        t = ""
    else:
        t = target
    return f"{DEPLOY_KIND_KO.get(kind, kind)} {t}".strip()


def _confirm(kind: str, c: dict) -> dict | None:
    """확인 창 글(대시보드 act() 의 confirmBox 와 같은 글)."""
    key = c.get("key")
    pr = _pr_open(c)
    if kind == "accept":
        dep = _deploy_items(c)
        blocked = c.get("stage") == "병합 실패" or bool(pr and pr.get("mergeable") == "CONFLICTING")
        if pr and blocked:
            body = (f"{key} — PR #{pr['number']} 의 지금 커밋 {str(pr.get('head') or '')[:7]} 을 검수 통과로 보냅니다. 지금은 병합 실패(충돌 · CI 실패)라 바로 병합하지 않고 기다려요 — "
                    "작업자가 main 을 합치거나 CI 를 다시 돌려 풀면, 다시 검수하지 않고 이어서 병합해요(main 합치기 말고 다른 커밋이 오면 멈추고 다시 검수를 받아요). 기다리는 동안 카드는 병합 실패 칸에 있어요.")
        elif pr:
            body = (f"{key} — PR #{pr['number']} 의 지금 커밋 {str(pr.get('head') or '')[:7]} 을 검수 통과로 보냅니다. 수집기가 change 를 archive 하고 CI 를 기다려 그 커밋을 병합해요"
                    "(그 사이 PR 에 새 커밋이 오면 멈춰요). 걸음마다 이 카드에 보여 줘요.")
        else:
            body = f"{key} — PR 이 없는 change 예요. 수집기가 change 를 archive 하고 main 에 합친 뒤 결과를 이 카드에 보여 줘요."
        warn = None
        if dep:
            warn = "Accept 하면 운영에 나가요 — " + " · ".join(("(병합 전) " if x.get("phase") == "pre" else "") + _deploy_label(x) for x in dep) + ". 따로 묻지 않아요."
        return {"title": "Accept — 검수 통과 · 운영 반영" if dep else "Accept — 검수 통과",
                "ok": "Accept · 운영 반영 보내기" if dep else "Accept 보내기", "warn": warn, "body": body}
    if kind == "drop":
        return {"title": "버림 — 병합하지 않음", "ok": "버리고 지우기", "danger": True, "input": "까닭(선택 — 작업자에게 전해져요)", "warn": DROP_WARN,
                "body": f"{key} 를 병합하지 않고 버립니다. 수집기가 " + (f"PR #{pr['number']} 을 닫고 " if pr else "") + "지운 뒤 결과를 이 카드에 보여 줘요."}
    if kind == "video":
        return {"title": "영상 만들기", "ok": "영상 만들기 보내기", "input": "덧붙일 말(선택 — 보여 줄 장면 · 휴대폰 화면 등)",
                "body": f"{key} 의 시험을 돌리며 화면을 찍고, 데모 영상과 구현 설명 영상(유튜브 일부 공개)을 만들어 「영상」에 채워요. 보통 한두 시간 걸려요."}
    if kind == "qa-ask":   # (v1.25) 단순 질문 — 작업 지시가 아니다(대시보드 askQuestion 과 같은 글)
        return {"title": f"질문하기 — {key}", "ok": "질문 보내기", "input": "묻고 싶은 것", "required": True,
                "body": f"{key} 에 대해 물어요. 오케스트레이터가 답하고, 답은 이 카드와 대시보드 「질문 · 단순 작업」 칸에 보여요. 질문은 작업 지시가 아니에요 — 고치게 하려면 「피드백 보내기」를 쓰세요."}
    return None


def actions_for(c: dict, evs: list[dict], progress: dict | None, local: bool, extra: list[str] | tuple[str, ...] = ()) -> list[dict]:
    """이 카드에 보일 단추(단계 · 권한 · 까닭까지) — 화면 그리기와 POST 확인이 같이 쓴다.
    단추마다 {kind, label, sub, cls, enabled, why, confirm?} — enabled 가 거짓이면 why 가 까닭(없으면 아예 안 보임)."""
    stage = c.get("stage")
    allowed = allowed_kinds(local, extra)
    pend = lambda k: any(e["kind"] == k and e["status"] == "pending" for e in evs)  # noqa: E731
    out: list[dict] = []

    def add(kind, label, sub, cls="", why="", hide_if_blocked=False):
        if kind not in allowed:
            out.append({"kind": kind, "label": label, "sub": sub, "cls": cls, "enabled": False, "hidden": True,
                        "why": "외부 접속에서는 이 단추를 쓸 수 없어요 — 이 맥 화면에서 눌러 주세요", "confirm": _confirm(kind, c)})
            return
        out.append({"kind": kind, "label": label, "sub": sub, "cls": cls, "enabled": not why, "hidden": False, "why": why, "confirm": _confirm(kind, c)})

    ask_why = "보낸 질문을 처리하는 중이에요" if pend("qa-ask") else ""
    if stage in END_STAGES:  # 끝난 change — 피드백(후속 change · 재작업으로) · 질문(답만)(v1.19 · v1.25)
        add("feedback", "피드백 보내기", "후속 change(재작업)로")
        add("qa-ask", "질문하기", "답만 받아요 · 재작업 아님", "", ask_why)
        return out
    held = _held(c, evs)
    if stage in ACCEPT_STAGES:
        why = accept_why(c, evs, progress)
        dep = _deploy_items(c)
        add("accept", "Accept", f"검수 통과 → 병합 · 운영 반영 {len(dep)}가지" if dep else "검수 통과 → 병합 · archive", "primary", why)
    review = stage == "검수 대기"  # (v1.41) 같은 feedback 사건을 검수 대기에서는 「반려」라 부른다(대시보드와 같음)
    add("feedback", "반려" if review else "피드백 보내기", "고칠 것을 작업자에게 글로" if review else "작업자에게 글로")
    add("qa-ask", "질문하기", "답만 받아요 · 재작업 아님", "", ask_why)
    impl = stage == "구현 중"  # 구현 중의 보류는 「멈춤」 · 「재생」이라 부른다(사건은 같은 hold · unhold)
    if held:
        add("unhold", "재생" if impl else "보류 풀기", "검수 대기로 되돌림" if review else "구현 중으로 돌려 이어서 함" if impl else "다시 병합할 수 있게", "on", "보낸 보류 풀기를 처리하는 중이에요" if pend("unhold") else "")
    else:
        add("hold", "멈춤" if impl else "보류", "판단 보류로 옮겨 둠" if review else "작업을 멈추고 판단 보류로 옮김" if impl else "병합을 멈춰 둠", "", "보낸 보류를 처리하는 중이에요" if pend("hold") else "")
    add("drop", "버림", "병합 안 함 · PR 닫고 지움", "danger", "보낸 버림을 처리하는 중이에요" if pend("drop") else "")
    if stage in VIDEO_STAGES and not (c.get("videos") or []):
        vr = c.get("videoReq") if isinstance(c.get("videoReq"), dict) else None
        if vr is None or vr.get("state") == "못 만듦":
            add("video", "영상 다시 만들기" if vr else "영상 만들기", "시험 화면을 찍어 영상 두 편",
                "", "보낸 영상 만들기를 처리하는 중이에요" if pend("video") else "")
    return out


def _questions(state_dir: Path, key: str) -> list[dict]:
    """이 change 에 한 질문(질문 큐 qa.json — 분류 「질문」 · change 칸이 이 key) — 새것 먼저. 답은 오케스트레이터가 qa.py answer 로 남긴다."""
    items = ((_board_load(state_dir / "qa.json") or {}).get("items") or {}).values()   # board.py 와 같은 읽기
    mine = [q for q in items if isinstance(q, dict) and q.get("class") == "질문" and q.get("change") == key and q.get("status") != "change 로 옮김"]
    mine.sort(key=lambda q: (q.get("at") or "", q.get("id") or ""), reverse=True)
    return [{"id": q.get("id"), "status": q.get("status"), "text": mask(str(q.get("text") or ""))[:400],
             "answer": mask(str(q.get("answer") or ""))[:3000], "answeredAt": q.get("answeredAt"), "at": q.get("at"),
             "wait": q.get("status") in ("접수", "답하는 중")} for q in mine[:6]]


def card_state(state_dir: Path, c: dict, local: bool, extra=(), now: float | None = None) -> dict:
    evs = _events_of(state_dir, c["key"], now)
    prog = _accept_progress(state_dir, c["key"])
    btns = actions_for(c, evs, prog, local, extra)
    shown = [e for e in evs if e["status"] in ("pending", "progress") or _recent(e, now)]
    return {
        "ok": True, "key": c["key"], "stage": c.get("stage"), "mode": "local" if local else "remote",
        "held": _held(c, evs), "ended": c.get("stage") in END_STAGES,
        "placeholder": FB_PLACEHOLDER_END if c.get("stage") in END_STAGES else FB_PLACEHOLDER,
        "buttons": [b for b in btns if not b.get("hidden")],
        "hidden_kinds": [b["kind"] for b in btns if b.get("hidden")],
        "hidden_labels": [b["label"] for b in btns if b.get("hidden")],
        "remote_off": REMOTE_OFF in extra,
        "events": [{"id": e["id"], "kind": e["kind"], "label": KIND_KO.get(e["kind"], e["kind"]), "at": e["at"],
                    "status": e["status"], "result": mask(e["result"]),
                    "text": ("커밋 " + e["text"][5:12]) if e["kind"] == "accept" and e["text"].startswith("head=") else mask(e["text"])[:300]}
                   for e in shown[-MAX_EVENTS:]],
        "questions": _questions(state_dir, c["key"]),
        "progress": mask(prog["result"]) if prog and (prog["busy"] or shown) else None,
    }


def _recent(e: dict, now: float | None) -> bool:
    import time as _t
    from changeboard.core import to_epoch
    try:
        at = to_epoch(e.get("doneAt") or e["at"])
    except Exception:
        return True
    return ((now if now is not None else _t.time()) - at) < SHOW_RESULT_SEC


def submit(state_dir: Path, c: dict, kind: str, text: str, local: bool, extra=(), now: float | None = None) -> tuple[dict, int]:
    """한 사건을 로컬 사건 파일에 덧붙인다 → (결과, HTTP 상태). 단추 목록과 같은 판정(서버가 다시 막는다)."""
    if kind not in KINDS:
        return {"ok": False, "summary": f"모르는 종류예요: {kind}"}, 400
    if kind not in allowed_kinds(local, extra):
        return {"ok": False, "code": "remote-forbidden", "summary": f"외부 접속에서는 「{KIND_KO[kind]}」을(를) 보낼 수 없어요 — 이 맥 화면에서 눌러 주세요."}, 403
    evs = _events_of(state_dir, c["key"], now)
    prog = _accept_progress(state_dir, c["key"])
    btn = next((b for b in actions_for(c, evs, prog, local, extra) if b["kind"] == kind and not b.get("hidden")), None)
    if btn is None:
        return {"ok": False, "code": "not-in-stage", "summary": f"지금 단계(「{c.get('stage')}」)에서는 「{KIND_KO[kind]}」을(를) 보낼 수 없어요."}, 409
    if not btn["enabled"]:
        return {"ok": False, "code": "blocked", "summary": btn["why"]}, 409
    text = str(text or "").strip()
    if kind == "feedback" and not text:
        return {"ok": False, "code": "empty", "summary": "피드백 글이 비었어요."}, 400
    if kind == "qa-ask" and not text:
        return {"ok": False, "code": "empty", "summary": "질문 글이 비었어요."}, 400
    if kind == "accept":  # 검수한 머리 — 서버가 지금 스냅숏에서(열린 PR 일 때)
        pr = _pr_open(c)
        text = f"head={pr['head']}" if pr else ""
    elif kind in ("hold", "unhold"):
        text = text if kind == "hold" else ""
    entry = localevents.append(c["key"], kind, text, now=now, state_dir=str(state_dir))
    return {"ok": True, "id": entry["id"], "kind": kind, "at": entry["at"], "row": localevents.row_of(entry),
            "summary": f"「{KIND_KO[kind]}」 보냈어요 — 수집기가 1분 안에 처리하고 결과를 여기에 보여 줘요."}, 200


HARD_REMOTE_WHY = "되돌리기 어려운 물음은 이 맥 화면이나 대시보드에서만 답할 수 있어요"


def _bad(code: str, summary: str, status: int = 409) -> tuple[dict, int]:
    return {"ok": False, "code": code, "summary": summary}, status


def submit_answer(state_dir: Path, num: str, text: str, confirmed: bool, local: bool, extra=(), now: float | None = None) -> tuple[dict, int]:
    """승인 요청 · 물음의 답 하나를 로컬 사건으로(약속 v1.33) → (결과, HTTP 상태). 처리는 수집기의 answer 처리기가 하고, 여기서는 보내기 전에 막을 것만 막는다.
    글의 꼴은 대시보드와 같다: `decision=approve|reject|comment|choose|change|wait`, 고르기는 둘째 줄 `picks=1,2`."""
    if "answer" not in allowed_kinds(local, extra):
        return _bad("remote-forbidden", "외부 접속에서는 물음에 답할 수 없어요 — 이 맥 화면이나 대시보드에서 해 주세요.", 403)
    a = ((_load(state_dir / "asks.json") or {}).get("items") or {}).get(num)
    if not isinstance(a, dict):
        return _bad("not-found", f"「{num[:40]}」 물음을 찾지 못했어요.", 404)
    if (a.get("role") or "po") != "po":
        return _bad("role", "PO 에게 온 물음이 아니에요 — 그 역할의 사람이 대시보드에서 답해요.", 403)
    text = str(text or "").replace("\r\n", "\n").strip()
    head, _, rest = text.partition("\n")
    verb = head.strip().removeprefix("decision=") if head.startswith("decision=") else ""
    if verb not in ("choose", "change", "wait") and verb not in queues.DECISIONS:
        return _bad("shape", "답의 꼴이 틀려요.", 400)
    refusal = queues.answer_refusal(a)
    if refusal and not (a.get("via") == "auto" and verb in ("choose", "change")):  # 저절로 정한 것은 바꿀 수 있다
        return _bad("answered", refusal.replace("거절: ", ""))
    if any(e["status"] == "pending" for e in _events_of(state_dir, num, now)):
        return _bad("pending", "보낸 답을 처리하는 중이에요.")
    if verb in ("choose", "change"):
        line, _, body = rest.partition("\n")
        try:
            questions.parse_picks(a, line.strip().removeprefix("picks="), body)
        except questions.Bad as e:
            return _bad("shape", str(e), 400)
    elif queues.DECISIONS.get(verb) == "의견" and not rest.strip():
        return _bad("empty", "의견 글이 비었어요.", 400)
    if questions.is_hard(a):
        if not local:
            return _bad("remote-forbidden", HARD_REMOTE_WHY + ".", 403)
        if verb in ("choose", "approve") and confirmed is not True:
            q = a.get("effect") or a.get("title")
            return _bad("confirm", f"되돌리기 어려운 일이에요 — 확인을 거쳐야 보내요. 누르면: {mask(str(q or ''))}")
    entry = localevents.append(num, "answer", text, now=now, state_dir=str(state_dir))
    return {"ok": True, "id": entry["id"], "kind": "answer", "at": entry["at"], "row": localevents.row_of(entry),
            "summary": "답을 보냈어요 — 수집기가 1분 안에 작업자에게 전해요."}, 200


def extra_of(front, who: str = "") -> list[str]:
    """이 접속에 더 열거나(VOICE_REMOTE_ACTIONS) 모두 닫는(REMOTE_OFF) 표시 — 단추 목록 · 보내기 · 대시보드 화면(dash.py)이 같은 것을 쓴다."""
    out = list(getattr(front.cfg, "remote_actions", []) or [])
    if person_of(who):  # 이름 붙은 현장 키(CS · 영업)는 공장 change 의 결정 단추가 없다 — 서버가 403 으로도 막는다
        out.append(REMOTE_OFF)
    elif not getattr(getattr(front.tunnel, "settings", None), "allow_delegate", True):
        out.append(REMOTE_OFF)  # 외부 일 맡기기를 껐으면(읽기 · 묻기만) 결정 단추도 같이 닫는다
    return out


def install(app, front) -> None:
    """GET /api/board/actions?key= · POST /api/board/action — 접속 키(외부 키 포함). 쓰는 곳은 로컬 사건 파일 하나."""

    def extra(who: str = "") -> list[str]:
        return extra_of(front, who)

    @app.get("/api/board/actions")
    async def actions_api(request: Request):
        who = front.identify(request)
        key = (request.query_params.get("key") or "").strip()
        c = await asyncio.to_thread(find_exact, front.cfg.state_dir, key)
        if c is None:
            return JSONResponse({"ok": False, "summary": f"「{key[:60]}」 change 를 보드에서 찾지 못했어요."}, status_code=404)
        out = await asyncio.to_thread(card_state, front.cfg.state_dir, c, is_local(request), extra(who))
        return JSONResponse(out, headers={"Cache-Control": "no-store"})

    @app.post("/api/board/action")
    async def action_api(request: Request):
        who = front.identify(request)
        try:
            body = await request.json()
        except ValueError:
            body = None
        if not isinstance(body, dict):
            return JSONResponse({"ok": False, "summary": "요청 꼴이 틀려요."}, status_code=400)
        key, kind = str(body.get("key") or "").strip(), str(body.get("kind") or "").strip()
        if kind == "answer":
            res, code = await asyncio.to_thread(submit_answer, front.cfg.state_dir, key, body.get("text"), body.get("confirmed"), is_local(request), extra(who))
            return JSONResponse(res, status_code=code, headers={"Cache-Control": "no-store"})
        c = await asyncio.to_thread(find_exact, front.cfg.state_dir, key)
        if c is None:
            return JSONResponse({"ok": False, "summary": f"「{key[:60]}」 change 를 보드에서 찾지 못했어요."}, status_code=404)
        res, code = await asyncio.to_thread(submit, front.cfg.state_dir, c, kind, body.get("text"), is_local(request), extra(who))
        if res.get("ok"):
            res["state"] = await asyncio.to_thread(card_state, front.cfg.state_dir, c, is_local(request), extra(who))
        return JSONResponse(res, status_code=code, headers={"Cache-Control": "no-store"})
