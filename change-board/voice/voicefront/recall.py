"""「왜 이렇게 만들었어?」 도구(등급 0 읽기) — 끝난 change 의 문서 · 커밋 · 까닭 기록에서 찾는다. 작업 채팅이 쓰는 `voice/bin/recall` 과 같은 함수라 결과가 같다.

모델을 부르지 않고 찾은 대목을 근거 자리와 함께 그대로 돌려준다. 대목마다 적힘(원문) · 정리(작업 대화를 모델이 정리, 원문 인용 있음) · 짐작이 갈려 있다.
까닭이 정말 적혀 있는지는 엔진이 읽고 정한다 — 없으면 없다고 말하고 작업 채팅에 묻는다(ask_orchestrator want=why).
작업 기록에는 비공개 저장소의 사정이 들어 있어 이 맥 화면의 접속에서만 연다(아키텍처 자료와 같은 규칙).
"""
from __future__ import annotations

from typing import Any

from . import collector_path  # noqa: F401
from .board import mask
from changeboard import config as cb_config  # noqa: E402
from changeboard import recall_index  # noqa: E402

LOCAL_ONLY_SAY = "만든 까닭과 시도 기록은 이 맥 화면에서만 볼 수 있어요."
FAILED_SAY = "기록을 읽지 못했어요."
DOC_CUT, STEP_CUT, STEPS = 650, 240, 24  # 엔진에 주는 글의 크기

SPECS: dict[str, dict[str, Any]] = {
    "design_why": {
        "description": "이미 만든 기능의 까닭과 경위를 기록에서 찾기 — 「왜 이렇게 만들었어?」 「다른 방법은 왜 안 썼어?」 「처음엔 어떻게 했다가 바꿨어?」 「무엇 때문에 막혔어?」 「몇 번 만에 됐어?」 「원인이 뭐였어?」처럼 지난 일의 이유 · 시도 · 방향 바꿈을 물으면 다른 도구보다 먼저 쓴다. question 에는 사람이 한 말을 그대로 넣는다. "
                       "결과의 found(질문에 가까운 대목)와 steps(그 일이 흘러온 차례)에 적힌 것만 말한다. basis 가 적힘이면 문서 · 커밋 · 보고의 원문, 정리면 작업 대화를 모델이 정리한 것이고, guess 는 짐작이다. "
                       "여러 change 가 나오면 changes 의 제목을 보고 질문이 가리키는 일의 대목만 쓴다. 찾은 change 가 질문이 가리키는 일이 아니면 more(그다음 후보)에서 골라 change 로 한 번 더 부르고, 거기에도 없으면 낱말을 바꿔 한 번 더 부른다.",
        "properties": {
            "question": {"type": "string", "description": "사람이 한 질문 그대로"},
            "change": {"type": "string", "description": "(선택) change 키나 이름 — 화면에서 고른 change 이거나 앞 결과에서 어느 일인지 알았을 때"},
            "about": {"type": "string", "description": "(선택) 파일 경로 · 파일:줄 · 스펙 이름 · 스펙#FR-001 — 코드나 스펙을 가리키며 까닭을 물을 때. 그것을 만들고 고친 change 에서만 찾는다"},
        },
        "required": ["question"],
    },
}
NAMES = tuple(SPECS)
NOTE = ("먼저 change 의 제목이 질문이 가리키는 일인지 본다 — 아니면 more 에서 골라 change 를 정해 다시 부른다. found · steps 에 적힌 것만으로 답한다. 값이나 규칙만 있고 그렇게 정한 까닭이 없으면 까닭을 만들지 않는다 — 적혀 있는 데까지만 한 문장으로 말하고 「그렇게 정한 까닭은 기록에 없어요」라고 밝힌 뒤 "
        "ask_orchestrator(want=why)로 작업 채팅에 묻는다. 질문이 가리키는 그 일이 대목에 없으면 비슷한 다른 일을 그 답으로 말하지 않고, 기록에 없다고 한다. 물은 것에만 답하고 곁가지를 덧붙이지 않는다. 두 대목을 「그래서」 「같은 이유로」로 잇는 것은 한 대목 안에 그렇게 적혀 있을 때만 한다. guess 를 말할 때는 「기록에는 없고 짐작으로는」이라고 밝힌다. 시도의 차례(nth)와 결과(end)는 적혀 있을 때만 말한다. 근거의 자리는 화면에 떴으니 소리로 읽지 않는다.")


def _row(r: dict) -> dict:
    out = {"change": r["change"], "kind": r["kind"], "basis": r["basis"], "at": r["at"][:10], "text": r["text"][:DOC_CUT if r["kind"] in ("문서", "커밋") else STEP_CUT]}
    if r.get("head"):
        out["section"] = r["head"]
    for k in ("why", "guess", "end", "nth", "answer"):
        if r.get(k):
            out[k] = r[k]
    if r.get("quote") and r["basis"] == "정리":
        out["quote"] = r["quote"]
    return out


def call(args: dict) -> dict:
    q = str(args.get("question") or "").strip()
    if not q:
        return {"ok": False, "summary": "무엇이 궁금한지 다시 말해 주세요."}
    try:
        got = recall_index.Index(cb_config.load_repos()).why(q, str(args.get("change") or "").strip(), str(args.get("about") or "").strip())
    except Exception as e:  # noqa: BLE001 — 색인을 읽지 못해도 대화는 이어 간다
        return {"ok": False, "error": type(e).__name__, "summary": FAILED_SAY, "note": "까닭을 짐작해 말하지 않는다. 같은 차례에 ask_orchestrator(want=why)로 묻는다."}
    if not got["ok"]:
        return mask({"ok": False, "summary": got["say"], "note": "까닭을 짐작해 말하지 않는다. 같은 차례에 ask_orchestrator(want=why)로 묻는다."})
    first = got["changes"][0]
    return mask({"ok": True, "summary": f"「{first['title']}」에서 {len(got['found'])}대목을 찾았어요.", "changes": got["changes"],
                 "found": [_row(r) for r in got["found"]], "steps": [_row(r) for r in got["steps"][:STEPS]], **({"linked_by": got["linked_by"]} if got.get("linked_by") else {}),
                 "more": [f"{c['key']} — {c['title']}" for c in got["more"]], "note": NOTE, "source_label": "까닭 기록 · " + " · ".join(c["key"] for c in got["changes"][:2]),
                 "screen": {"title": "왜 이렇게 만들었나 — 찾은 기록", "md": recall_index.to_md(got), "ref": {"change": first["key"]}}})
