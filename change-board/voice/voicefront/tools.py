"""공장 도구 — 음성 앞단 안에서 부르는 도구와 stdio MCP 서버가 같은 이 모듈을 쓴다.

등급
- 0 읽기: status · list_changes · change_detail · asks · recent_events · running_agents (board.py)
- 1 넘기기: readback → (사람이 맞다고 답함) → delegate (inbox.py)
- 2 결정(Accept · 버림 · 운영 승인 …)은 도구가 없다. 앞단은 「화면에서 해 주세요」라고만 한다.

「맡겼어요」를 구조로 막는 방법
1. delegate 는 readback 이 준 표(token)로만 부를 수 있다 — 되읽지 않은 일은 넘길 수 없다.
2. 표를 받은 뒤 **시작된** 사람의 말(받아쓴 글)이 한 번 이상 있어야 한다 — 확인 답 없이 넘길 수 없다.
   말이 시작된 시각은 엔진의 말 감지 시각(openai-realtime)으로 보고, 모르면 받은 시각으로 본다.
3. 성공했을 때만 결과에 접수 번호(receipt)와 「맡겼어요. 접수 V-…」 문장이 들어간다.
   실패 결과의 문장은 「아직 맡기지 않았어요 …」로 시작한다. 엔진 지시문은 이 문장을 그대로 읽게 한다.
"""
from __future__ import annotations

import asyncio
import secrets
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from . import atlasread, codegraph, media, picfind, recall
from .board import Board, mask
from .boardspec import VIEWS as BOARD_VIEWS
from .inbox import VoiceInbox
from .prompts import NO_PREAMBLE_NOTE
from .said import SaidLog, row_extra
from .tunnel import is_remote_who

READBACK_TTL_SECS = 600
SPEECH_WAIT_SECS = 2.5  # 넘기기 전에, 말은 끝났는데 아직 받아쓴 글이 오지 않은 것을 기다리는 시간(원래 말이 빠지지 않게)
REPLY_WAIT_SECS = 5.0  # 받아쓴 글이 말소리보다 늦게 오는 엔진(openai-realtime) · 다시 받아쓰기를 기다림
DELEGATED_PREFIX = "맡겼어요"
NOT_DELEGATED_PREFIX = "아직 맡기지 않았어요"
REMOTE_OFF_SAY = "외부 접속에서는 일 맡기기를 꺼 두었어요. 이 맥에서 맡겨 주세요."
# (12-20 ask-orchestrator-when-unknown) 질문을 작업 채팅에 넘길 때의 말 — 「접수」 · 번호 없음(맡기기만 「맡겼어요. 접수 V-…」)
ASK_SAY = "작업 채팅에 물어볼게요. 답이 오면 바로 띄울게요."
ASK_DRAW_SAY = "작업 중인 채팅에서 그려 볼게요. 그려지면 화면에 띄워 단계별로 설명할게요."
ASK_WHY_SAY = "작업 채팅에 물어봤어요. 답이 오면 바로 띄울게요."
ASK_FAILED_SAY = "작업 채팅으로 넘기지 못했어요. 화면에서 확인해 주세요."


READ_TOOLS = ("status", "list_changes", "change_detail", "asks", "recent_events", "running_agents",
              "search_changes", "change_doc", "recent_done", "research_items", "values", "waits") + codegraph.NAMES + atlasread.NAMES + recall.NAMES  # (12-20) 코드 · 스펙 그래프 · (12-27) 아키텍처 자료
DRAW_TAG = "[그림 요청]"  # 새 그림 그리기 질문의 글머리(작업 채팅이 그림 + 단계로 답함)
WHY_TAG = "[까닭 질문]"  # (12-30 design-recall) 기록에 없는 까닭을 묻는 질문의 글머리(작업 채팅이 근거 자리와 함께 답함)
ASK_TOOLS = ("ask_orchestrator",)  # 등급 0 — 장부로 답할 수 없는 질문을 오케스트레이터에게(되읽기 없음 · 질문 번호 ref — 「접수」가 아님)
SCREEN_TOOLS = ("explain_diagram",)  # 등급 0 — 화면 무대의 그림을 단계마다 말하며 강조(음성 세션에서만)
STAGE_TOOLS = ("stage_view",)  # 등급 0 — 그림 무대 크게 보기 · 원래대로(음성 세션에서만, V-1219-11)
STAGE_MODES = ("full", "normal")
BRIEF_TOOLS = ("briefing",)  # 등급 0 — 주간 보고를 띄우고 넘기기(음성 세션에서만, briefing.py)
BRIEF_ACTS = ("start", "next", "prev", "first", "detail", "how", "up", "goto", "pause", "play", "replay", "minutes", "end")
MEDIA_TOOLS = ("show_video", "open_link")  # 등급 0 — 장부의 영상을 화면 팝업으로 · 장부 · 도구 결과에 나온 주소를 새 탭으로(음성 세션에서만)
REVIEW_TOOLS = ("review_notes",)  # 등급 0 — 영상 검토 장면(시점 · 판서 · 받아쓴 말 · 장면 그림) 보기(음성 세션에서만, review.py)
WRITE_TOOLS = ("readback", "delegate")
DISCUSSION_TOOLS = ("discussion_notes", "discussion_record")  # 등급 0 — 아키텍처 논의를 그 change 의 기록으로(음성 세션 · 이 맥에서만, discussions.py)
BOARD_TOOLS = ("show_board",)  # 등급 0 — change 보드(칸반 · 목록 · 자세히 · 처리 현황 · 요청)를 화면 무대에 직접 그림(음성 세션에서만, boardview.py)

# 도구 설명 — 엔진(Gemini Live · GPT-Live 의 백엔드 · fake)과 MCP 가 같은 설명을 본다.
TOOL_SPECS: dict[str, dict[str, Any]] = {
    "status": {
        "description": "공장(change 보드) 전체 상태를 요약한다. 「지금 뭐 돌고 있어?」 「상황 어때?」 같은 질문에 쓴다. 결과의 summary 를 바탕으로 짧게 답한다.",
        "properties": {},
        "required": [],
    },
    "list_changes": {
        "description": "change 목록. stage 를 주면 그 단계만(예: 구현 중 · 검수 대기 · 스펙 반영 대기), 없으면 열린 change. 「검수 기다리는 거 있어?」에 stage=검수 대기, 「보류해 둔 거 뭐야?」에 stage=판단 보류(PO 가 멈춘 구현 중 · 판단을 미룬 검수 대기).",
        "properties": {
            "stage": {"type": "string", "description": "단계 이름(선택). 결과의 stages 에 고를 수 있는 이름이 있다."},
            "repo": {"type": "string", "description": "저장소 약칭(선택). 예: notes · board · web"},
            "limit": {"type": "integer", "description": "몇 건까지(기본 8, 최대 20)"},
        },
        "required": [],
    },
    "change_detail": {
        "description": "change 하나의 자세한 상태 — 지금 하는 일(progress: 지금 계획 plan_now · 하는 일 doing · 마지막 보고 last_report — kind 가 계획 · 방향 바꿈 · 막힘 · 물을 것 · 할 일 수 tasks · 마지막 시험), 기다리는 것(waits), 막힌 것, 비즈니스 가치 점수(value)까지. 「이 작업 지금 어떻게 하고 있어?」도 이것. key 는 list_changes 가 준 키(예: notes/milestone-trip-reminders)나 이름 일부. 여러 건이 맞으면 후보를 돌려주니 사람에게 골라 달라고 한다.",
        "properties": {"key": {"type": "string", "description": "change 키나 이름"}},
        "required": ["key"],
    },
    "asks": {
        "description": "사람의 답을 기다리는 승인 요청 · 물음과 처리 중인 질문. 「내가 답할 것 있어?」 「물을 것 있어?」 「승인할 거 있어?」에 쓴다. 물음마다 고를 안(choices)과 추천(recommended), 답이 없으면 추천안으로 진행하는 때(auto_at), 되돌리기 어려운지(hard_to_undo), 답하면 일어나는 일(effect), 답할 역할(role)이 있다. 답은 음성으로 하지 않고 화면에서 한다 — 답하겠다고 하면 show_board(view=asks)로 물음 화면을 띄운다.",
        "properties": {"include_done": {"type": "boolean", "description": "끝난 것도 볼지(기본 아니오)"}},
        "required": [],
    },
    "recent_events": {
        "description": "대시보드 · 음성으로 최근 들어온 사건(피드백 · 승인 · 새 요청 · 음성 맡김).",
        "properties": {"limit": {"type": "integer", "description": "몇 건까지(기본 8)"}},
        "required": [],
    },
    "running_agents": {
        "description": "지금 돌고 있는 일. 진행 기록이 최근에 바뀐 일만 안다. 작업 채팅에서 띄운 에이전트 수는 여기에 없다 — 사람이 그것을 물었으면 이 결과를 말하지 말고(「진행 기록이 바뀐 일은 없어요」 · 「장부에 없어서」 같은 말 없이) 같은 차례에 곧바로 ask_orchestrator 를 부르고 그 결과의 say 만 말한다.",
        "properties": {},
        "required": [],
    },
    "search_changes": {
        "description": "change 찾기 — 키 · 제목 · 요청 글과 proposal · design · record 본문에서 낱말로 찾는다(열린 것 · 끝난 것 모두). 이름이 정확하지 않을 때, 「○○ 관련 change」를 물을 때 먼저 쓴다.",
        "properties": {
            "query": {"type": "string", "description": "찾을 낱말(띄어 쓴 여러 낱말 가능)"},
            "include_closed": {"type": "boolean", "description": "끝난(종료 · 버림) change 도 찾을지(기본 예)"},
            "limit": {"type": "integer", "description": "몇 건까지(기본 10)"},
        },
        "required": ["query"],
    },
    "change_doc": {
        "description": "change 문서 원문 읽기 — doc: proposal · design · specs · tasks · record · verify. section 을 주면 그 머리글의 절만(예: 「구조」 「결정」 「영상」 「고르지 않은 안」). 「○○ 아키텍처 어떻게 됐어?」 → doc=design. 원문(표 · Mermaid 그림)은 화면에 그대로 뜨니, 말로는 두세 문장으로 요약만 한다. 그림 코드를 다시 쓰지 않는다.",
        "properties": {
            "key": {"type": "string", "description": "change 키나 이름"},
            "doc": {"type": "string", "description": "proposal · design · specs · tasks · record · verify · research(조사 보고서) 가운데 하나(기본 design)"},
            "section": {"type": "string", "description": "(선택) 절 머리글에 든 말"},
        },
        "required": ["key"],
    },
    "recent_done": {
        "description": "최근 끝난 change — 종료(병합 · archive) · 버림. 「최근에 끝난 거」 「완료한 것」 「병합된 것」에 쓴다.",
        "properties": {
            "days": {"type": "integer", "description": "최근 며칠(기본 14)"},
            "limit": {"type": "integer", "description": "몇 건까지(기본 20)"},
        },
        "required": [],
    },
    "research_items": {
        "description": "조사 에이전트가 모은 조사(시장 · UI/UX · 기술 동향 · 아키텍처 점검) 최근 것.",
        "properties": {"limit": {"type": "integer", "description": "몇 건까지(기본 10)"}},
        "required": [],
    },
    "values": {
        "description": "만든 비즈니스 가치(BV 점수) — 이번 주 · 지난주 같은 때 · 지난주 · 지금까지 · 아직 끝나지 않은 일, 이번 주에 끝낸 일과 점수, 사람 · 저장소마다. 「이번 주 가치 얼마나 만들었어?」에 쓴다. 대시보드 통계와 같은 숫자다. 숫자는 결과에 있는 것만 말한다.",
        "properties": {},
        "required": [],
    },
    "waits": {
        "description": "다른 change 를 기다리는 일 — 무엇이 무엇을(change · on) 언제까지(until: 설계 승인 · 병합) 왜(why) 기다리는지, 기다림이 풀리지 않게 된 것(stuck)까지. 「지금 무엇이 무엇을 기다려?」 「왜 멈춰 있어?」에 쓴다. 사람의 답을 기다리는 것은 asks.",
        "properties": {},
        "required": [],
    },
    "ask_orchestrator": {
        "description": "작업 중인 채팅(너 자신의 채팅 — 장부에 없는 것도 안다)에 묻기 — 장부 도구로 답이 안 되거나 모자란 사실(장부에 없는 주소(구글 시트 · 문서 · 대시보드), 설정값, 지금 에이전트가 무엇을 하는지, 이 채팅 세션에서 한 일 · 판단, 채팅에서 기다리는 결정 등)을 물으면 그 차례에 곧바로 부른다 — 부르기 전에 「여기서는 볼 수 없어요」 · 「확인할 수 없어요」 · 대안 제시 · 「어디까지 보이는지 기준부터」 같은 말을 하지 않고, 「물어볼까요?」라고 되묻지도 않는다. 장부 도구를 먼저 불렀어도 장부에서 찾지 못한 것 · 「장부에 없어서」 같은 경위를 말하지 않는다. 장부(status · list_changes · change_detail · change_doc · search_changes · recent_done · asks · recent_events · running_agents · research_items)로 답이 되면 쓰지 않는다. 되읽기 확인 없이 곧바로 넘기고, 결과의 say 를 그대로 읽는다 — 질문이지 일을 맡긴 것이 아니므로 「접수」 · 「맡겼어요」 · 번호를 말하지 않는다(번호는 화면에 작게 뜬다). 답은 나중에 오케스트레이터 알림으로 온다 — 그 전에 답을 지어내지 않는다. 장부 문서에 없는 새 그림을 그려 달라는 요청(「○○ 흐름을 시퀀스 다이어그램으로 새로 그려 줘」 · 「ERD 그려 줘」)도 이것으로 넘긴다 — want=diagram.",
        "properties": {
            "question": {"type": "string", "description": "오케스트레이터에게 물을 말(한국어 한두 문장)"},
            "heard": {"type": "string", "description": "사람 말을 받아쓴 원문 그대로"},
            "want": {"type": "string", "enum": ["answer", "diagram", "why"],
                     "description": "(선택) answer = 말로 답(기본), why = design_why 로 찾았지만 기록에 없는 까닭 · 경위(작업 채팅이 근거 자리와 함께 답함), diagram = 장부 문서에 없는 새 그림을 그려 달라는 요청(작업 채팅이 Mermaid 그림 + 단계 설명으로 답함)"},
        },
        "required": ["question"],
    },
    "explain_diagram": {
        "description": "화면에 띄운 그림(직전 도구 결과나 알림 「[화면 그림 …]」의 diagrams — 그림마다 index · title · kind · 요소 id) 하나를 그림 무대에 크게 띄우고 단계별로 짚으며 설명한다. 구조 · 흐름 · 아키텍처를 묻거나 그림(또는 그림의 한 부분)을 설명해 달라 · 짚어 달라 · 하이라이트하며 설명해 달라고 할 때 요약 대신 쓴다. diagram = 설명할 그림의 index(사람이 말한 그림을 title · kind 로 고름, 없으면 0). 무대가 닫혀 있어도 앞단이 연다. steps 3~6개, 단계마다 say(그 대목에서 말할 한두 문장)와 focus(그 대목에서 강조할 요소 id — 고른 그림의 id 그대로, 간선은 「A-->B」, 순서도는 참여자 id 와 메시지 「msg:3」). 부른 뒤에는 말하지 않는다 — 앞단이 「[설명 단계 i/n] «…»」을 보내면 « » 안의 글만 그대로 말한다.",
        "properties": {
            "steps": {
                "type": "array",
                "description": "설명 단계(차례대로)",
                "items": {
                    "type": "object",
                    "properties": {
                        "say": {"type": "string", "description": "이 단계에서 말할 한두 문장(한국어, 말하듯 짧게)"},
                        "focus": {"type": "array", "items": {"type": "string"}, "description": "강조할 그림 요소 id"},
                    },
                    "required": ["say", "focus"],
                },
            },
            "title": {"type": "string", "description": "(선택) 설명 제목"},
            "diagram": {"type": "integer", "description": "(선택) 설명할 그림 — 직전 도구 결과나 알림의 diagrams 의 index(없으면 0, 첫 그림)"},
        },
        "required": ["steps"],
    },
    "stage_view": {
        "description": "그림 무대를 전체 화면으로 보기(화면 무대 머리의 「전체 화면」 단추와 같음 — 그림만 화면 가득 — 대화 · 머리 · 입력 줄을 걷고 그림을 화면에 맞춰 최대 배율로) 또는 원래대로. 사람이 그림을 크게 · 확대해서 · 전체 화면으로 · 꽉 차게 보여 달라고 하면 mode=full, 원래대로 · 작게 · 대화도 보이게 해 달라고 하면 mode=normal. 무대가 닫혀 있으면 마지막 그림으로 연다. 그림을 새로 띄우거나 설명하는 도구가 아니다 — 화면에 그림이 없다고 하면 change_doc 으로 먼저 띄운다. 그림 설명 중에 이 말로 설명이 끊겼으면 앞단이 그 단계부터 이어서 설명한다(사람이 설명은 그만하라고 했으면 resume=false) — 그때 결과는 resumed 이고 아무 말도 하지 않는다(앞단이 「[설명 단계 i/n] «…»」을 보냄). 아니면 결과의 say 한마디만 한다.",
        "properties": {
            "mode": {"type": "string", "enum": list(STAGE_MODES), "description": "full = 전체 화면으로 보기(그림만 화면 가득), normal = 원래대로"},
            "resume": {"type": "boolean", "description": "(선택) 이 말로 끊긴 그림 설명을 이어서 할지(기본 예)"},
        },
        "required": ["mode"],
    },
    "briefing": {
        "description": "주간 보고 — 지난 7일에 한 일을 가치가 큰 것부터 미리 써 둔 글과 기존 영상으로 발표한다. 「지금까지 진행된 보고 보자」 · 「이번 주 한 일 발표해 줘」 → action=start. "
                       "보고가 떠 있을 때(지금 화면이 「주간 보고」) 「다음 거 보자」 → next, 「앞의 거」 → prev, 「처음부터」 → first, 「더 자세히」 · 「데모 영상 보자」 → detail, 「어떻게 만들었어?」 → how, 「접고 올라가」 → up, "
                       "번호나 이름으로 고르면 goto + n(지금 화면 알림의 장면 번호), 「잠깐 멈춰」 → pause, 「이어서 해 줘」 · 「계속해」 → play, 「다시 들려줘」 → replay, 「5분으로」 → minutes + n, 「그만 보자」 → end. "
                       "부른 뒤에는 아무 말도 하지 않는다 — 앞단이 읽을 글을 보낸다. 보고를 보다가 사실을 물으면 이 도구를 쓰지 말고 답한다.",
        "properties": {
            "action": {"type": "string", "enum": list(BRIEF_ACTS), "description": "할 일"},
            "n": {"type": "integer", "description": "goto 는 장면 번호, minutes 는 분"},
        },
        "required": ["action"],
    },
    "show_board": {
        "description": "change 보드를 화면 무대에 직접 그린다(시트 · 대시보드와 같은 원천 장부). 「칸반 보여 줘」 → view=kanban, 「검수 대기만」 → kanban + filter.stage=[\"검수 대기\"], "
                       "「notes 목록」 · 「결함 수정만 목록으로」 → list + filter(repo · type · stage), 「○○ 카드 자세히」 → detail + filter.key, "
                       "「이번 주 처리 현황」 → throughput + filter.scope=this_week(「주별」이면 unit=week), 「요청 목록」 → requests(filter.via 로 대시보드 · 채팅 · 음성 · 조사), 「가치 통계」 → values, 「답할 것 화면으로」 → asks, 「아키텍처 탐색기」 → atlas(filter.repo). "
                       "표로 띄우거나 말로 나열하지 말고 이것으로 그린다. 결과의 diagrams[0].elements 가 화면 요소 id(col:<단계> · card:<key> · bar:<날> · kind:<칸> · req:<번호> · ask:<번호> · value:<칸> · field:<칸>)다 — "
                       "짚으며 설명해 달라고 하면 explain_diagram(diagram=0, focus 에 그 id 그대로). 말로는 결과 summary 로 한두 문장만.",
        "properties": {
            "view": {"type": "string", "enum": list(BOARD_VIEWS),
                     "description": "kanban(단계 칸 · 카드) · list(목록 · 거르기) · detail(change 하나) · throughput(처리 현황 일별 · 주별) · requests(요청 목록) · values(비즈니스 가치 통계) · asks(승인 요청 · 물음) · atlas(아키텍처 탐색기)"},
            "filter": {
                "type": "object",
                "description": "(선택) 거르기 — 보기에 맞는 칸만",
                "properties": {
                    "stage": {"type": "array", "items": {"type": "string"},
                              "description": "kanban · list: 단계 이름(접수 · proposal 검토 · spec 검토 · design 검토 · 구현 중 · 검수 대기 · 판단 보류 · 병합 실패 · 스펙 반영 대기 · 종료 · 버림)"},
                    "repo": {"type": "string", "description": "kanban · list · throughput · atlas: 저장소 약칭(예: notes · board · shop · web)"},
                    "type": {"type": "string", "description": "kanban · list · throughput: 유형(기능 추가 · 개선 · 결함 수정 · 운영 · 문서 · 영상 · 조사)"},
                    "q": {"type": "string", "description": "kanban · list · requests: 키 · 제목(요청 글)에 든 낱말"},
                    "include_closed": {"type": "boolean", "description": "kanban · list: 종료 · 버림(30일)도"},
                    "key": {"type": "string", "description": "detail: change 키나 이름"},
                    "unit": {"type": "string", "enum": ["day", "week"], "description": "throughput: 일별 · 주별(기본 day)"},
                    "scope": {"type": "string", "enum": ["recent", "this_week", "last_week"], "description": "throughput: 최근(14일 · 8주) · 이번 주 · 지난주"},
                    "via": {"type": "string", "description": "requests: 받은 곳(대시보드 · 채팅 · 음성 · 조사)"},
                },
            },
        },
        "required": ["view"],
    },
    "show_video": {
        "description": "change 의 영상(데모 · 구현 설명)을 사람 화면의 팝업으로 바로 재생한다. 「○○ 데모 영상 보여 줘」 「구현 설명 영상 틀어 줘」에 쓴다. key = change 키나 이름, kind = demo(데모) · explain(구현 설명) — 모르면 비운다. 영상이 여러 편이거나 change 가 애매하면 결과의 say 로 짧게 되묻는다. 재생되면 결과의 say 한마디만 하고 말을 멈춘다.",
        "properties": {
            "key": {"type": "string", "description": "change 키나 이름"},
            "kind": {"type": "string", "enum": ["demo", "explain", ""], "description": "demo · explain · 비움"},
            "index": {"type": "integer", "description": "(선택) 같은 종류가 여러 편일 때 몇 번째(1부터)"},
        },
        "required": ["key"],
    },
    "open_link": {
        "description": "관련 페이지를 사람 화면의 새 탭으로 연다(「관련 url 띄워 줘」 「PR 열어 줘」 「튜토리얼 페이지 열어 줘」). 열 수 있는 주소는 장부 · change 문서에 있는 것(PR · 영상 · 기록의 링크)과 이 대화의 도구 결과에 실제로 나온 것뿐이다 — 주소를 지어내지 않는다. url 을 모르면 key(change)와 which(pr · demo · explain · link)로 장부에서 찾는다. 여러 개면 결과의 say 로 되묻는다.",
        "properties": {
            "url": {"type": "string", "description": "(선택) 이 대화의 도구 결과에 나온 주소 그대로"},
            "key": {"type": "string", "description": "(선택) change 키나 이름 — 그 change 의 주소에서 찾음"},
            "which": {"type": "string", "enum": ["pr", "demo", "explain", "video", "link", ""], "description": "(선택) 어느 주소"},
            "index": {"type": "integer", "description": "(선택) 후보가 여럿일 때 몇 번째(1부터)"},
        },
        "required": [],
    },
    "review_notes": {
        "description": "판서한 장면 보기 — 사람이 화면(보드 · 카드 · 문서 · 그림)이나 멈춘 영상 위에 표시하고 말한 것(장면 id · head · 받아쓴 말 · 판서와 그 아래 요소 · 장면 그림). 표시한 곳을 고쳐 달라고 하면 readback 전에 먼저 부른다. 묻거나 의견을 나누는 말에는 부르지 않는다. 장면 그림이 대화에 함께 오면 판서가 가리키는 것을 그림에서 찾아 말로 바꾼다. 그 뒤 readback(text=「<head> — <고칠 점>」, review=[장면 id]).",
        "properties": {
            "moments": {"type": "array", "items": {"type": "string"}, "description": "(선택) 볼 장면 id(예: M3). 비우면 방금 표시하고 아직 맡기지 않은 장면 모두"},
        },
        "required": [],
    },
    "readback": {
        "description": "일을 맡기기(등급 1) 전에 반드시 먼저 부른다. text = 사람이 시킨 것만 한두 문장으로 정리한 것. 네가 앞서 한 답 · 네 해석 · 사람이 말하지 않은 조건은 text 에 섞지 말고 added 에 따로 적는다. 되읽는 글은 화면 카드에 뜨므로 소리 내어 읽지 않는다 — 부른 뒤에는 아무 말도 하지 않고 사람의 답을 기다린다. 사람이 처음부터 한 말은 앞단이 기록에서 그대로 붙이므로 옮겨 적지 않아도 된다. 아직 아무것도 맡긴 것이 아니다.",
        "properties": {
            "text": {"type": "string", "description": "맡길 일(한국어 한두 문장) — 사람이 말한 것만"},
            "heard": {"type": "string", "description": "사람 말을 받아쓴 원문 그대로"},
            "added": {"type": "string", "description": "(선택) 사람이 말하지 않았지만 네가 덧붙인 해석이나 네 앞선 답에서 온 내용. 없으면 비운다"},
            "cancel": {"type": "boolean", "description": "(선택) 확인을 기다리는 되읽기를 사람이 그만두라고 했을 때 true — 거두기만 하고 새로 되읽지 않는다(text 에는 그만둔 일)"},
            "review": {"type": "array", "items": {"type": "string"},
                       "description": "(선택) 판서한 장면 id(review_notes 의 id) — 화면이나 영상에 표시하며 짚은 고칠 점을 맡길 때. 맡기기 줄에 장면 그림 · 녹화 · 받아쓴 말이 붙는다"},
        },
        "required": ["text", "heard"],
    },
    "delegate": {
        "description": "사람이 되읽기에 「응 · 맞아 · 그래」처럼 맞다고 답한 뒤에만 부른다. readback 이 준 token 을 넣는다. 결과의 say 를 그대로 읽는다. ok 가 false 면 맡기지 않은 것이니 「맡겼어요」라고 말하지 않는다.",
        "properties": {
            "token": {"type": "string", "description": "readback 결과의 token"},
            "text": {"type": "string", "description": "(선택) 되읽은 글과 같아야 한다. 다르면 다시 되읽는다."},
        },
        "required": ["token"],
    },
    "discussion_notes": {
        "description": "아키텍처(설계 문서 · 그림 · 테이블 · 구성 요소)를 두고 나눈 논의를 기록으로 넘기기 전에 먼저 부른다. 그 change 를 보며 사람이 한 말을 앞단 기록에서 번호와 시각을 달아 돌려준다. 쓰는 때: 설계를 두고 의견 · 고려할 점 · 결정이 오간 논의가 끝났거나 다른 주제로 넘어갈 때, 또는 사람이 기록으로 남기라고 할 때. 상태를 묻고 답한 것 · 설명만 들은 것 · 일을 맡긴 말만 있는 것은 논의가 아니다. 사람에게 남길지 묻지 않는다. 이 결과는 말하지 않고 곧바로 discussion_record 를 부른다.",
        "properties": {"key": {"type": "string", "description": "(선택) 논의한 change 키. 비우면 화면에 떠 있던 change"}},
        "required": [],
    },
    "discussion_record": {
        "description": "discussion_notes 가 돌려준 말로 논의 기록을 만들어 넘긴다. 사람의 말과 그때의 답 · 출처는 앞단이 기록에서 그대로 넣으므로 옮겨 적지 않는다. consider = 사람이 더 고려하라고 한 것, open = 사람이 물었지만 아직 답이 없는 것 — 항목마다 근거가 된 사람 말의 번호를 said 에 적는다. 네 앞선 답이나 네 생각은 said 를 비워 둔다(사람의 말이 아닌 것으로 따로 적힘). 결과에 say 가 있으면 그것만 말하고, 없으면 기록을 넘겼다는 말을 하지 않는다. 일을 맡긴 것이 아니므로 「맡겼어요」 · 「접수」라고 하지 않는다.",
        "properties": {
            "token": {"type": "string", "description": "discussion_notes 결과의 token"},
            "title": {"type": "string", "description": "논의 제목(한국어 한 구절)"},
            "consider": {"type": "array", "description": "더 고려할 것", "items": {"type": "object", "properties": {
                "text": {"type": "string"}, "said": {"type": "array", "items": {"type": "integer"}, "description": "근거가 된 사람 말의 번호"}},
                "required": ["text", "said"]}},
            "open": {"type": "array", "description": "아직 답이 없는 것", "items": {"type": "object", "properties": {
                "text": {"type": "string"}, "said": {"type": "array", "items": {"type": "integer"}}}, "required": ["text", "said"]}},
            "asked": {"type": "boolean", "description": "사람이 기록으로 남기라고 말했으면 true"},
        },
        "required": ["token", "title"],
    },
}
TOOL_SPECS.update(atlasread.SPECS)  # 아키텍처 자료(테이블 · 구성 요소 · 스펙 — 대시보드 「아키텍처」와 같은 자료)
TOOL_SPECS.update(recall.SPECS)  # 까닭 기록(design_why)
TOOL_SPECS.update(picfind.SPECS)  # 띄운 그림 — 시안 · 결과 사진을 그림 보기로 띄우기 · 넘기기(show_picture)
TOOL_SPECS.update(codegraph.SPECS)  # 코드 · 스펙 그래프 도구(code_graph_find · query · gaps)


@dataclass
class Readback:
    token: str
    text: str
    heard: str
    created: float
    review: list[str] = field(default_factory=list)  # 영상 검토 장면 id — 맡기기 줄의 review 첨부(review.py)
    added: str = ""  # AI CTO 가 덧붙인 것(사람의 말이 아님)
    screen: dict | None = None  # 되읽을 때 화면에 떠 있던 것
    start: float = float("-inf")  # 이 요청을 이룬 말의 시작 자리(said.py)
    rid: str = ""  # 화면 카드의 번호 — 표(token)는 화면에 보내지 않는다


@dataclass
class Session:
    """한 음성 세션(한 사람 · 한 연결). 사람 말이 들어온 시각을 적어 두고 되읽기 표를 보관한다."""

    who: str
    clock: Callable[[], float] = time.monotonic
    user_turns: list[tuple[float, str]] = field(default_factory=list)
    readbacks: dict[str, Readback] = field(default_factory=dict)
    delegated: dict[str, str] = field(default_factory=dict)  # 되읽기 표 → 접수 번호
    delegated_at: float = float("-inf")  # 마지막으로 맡긴 때
    _changed: asyncio.Event | None = None
    said: SaidLog | None = None  # 사람 말의 기록(said.py) — 맡기기 · 묻기 줄의 원래 말
    screen: Callable[[], dict | None] = lambda: None  # 지금 화면에 떠 있는 것(screenctx)
    context: Callable[[], str] = lambda: ""  # 고른 대화 맥락의 key(convctx)
    unheard: Callable[[], bool] = lambda: False  # 말은 끝났는데 받아쓴 글이 아직 안 온 것이 있나(front)

    def __post_init__(self):
        if self.said is None:
            self.said = SaidLog(self.clock)

    def request_start(self) -> float:
        """지금 되읽을 요청의 시작 자리 — 마지막 맡기기 뒤에, 고쳐 말하느라 아직 맡기지 않은 되읽기가 있으면 그 되읽기의 시작부터."""
        waiting = [rb.start for rb in self.pending_readbacks() if rb.created > self.delegated_at]
        return min([self.said.cut, *waiting])

    def cancel_readbacks(self) -> list[Readback]:
        """기다리는 되읽기를 모두 거둔다(사람이 그만두라고 함). 그 되읽기를 이룬 말에는 그만둠을 적는다."""
        gone = self.pending_readbacks()
        for rb in gone:
            del self.readbacks[rb.token]
            for r in self.said.between(rb.start, rb.created):
                r.dropped = True
        return gone

    async def settle(self, timeout: float = SPEECH_WAIT_SECS) -> None:
        """넘기기 전에 늦게 오는 받아쓴 글을 잠깐 기다린다."""
        end = time.monotonic() + timeout
        while self.unheard() and time.monotonic() < end:
            await asyncio.sleep(0.05)

    def _event(self) -> asyncio.Event:
        if self._changed is None:
            self._changed = asyncio.Event()
        return self._changed

    def note_user(self, text: str, spoken_at: float | None = None):
        """사람 말 하나. spoken_at = 그 말이 **시작된** 시각(엔진이 말 감지 시각을 주면 — openai-realtime).
        없으면 받은 시각. 받아쓴 글이 늦게 오는 엔진에서, 되읽기 전에 시작한 말(명령 자체)이 되읽기 뒤에 도착해도
        확인 답으로 세지 않게 한다(spec-check 지적 2026-12-19)."""
        text = (text or "").strip()
        if not text:
            return None
        at = self.clock() if spoken_at is None else min(spoken_at, self.clock())
        self.user_turns.append((at, text))
        row = self.said.add(text, at, self.screen(), self.context())
        ev = self._event()
        ev.set()
        self._changed = asyncio.Event()
        return row

    def pending_readbacks(self, ttl: float = 600.0) -> list[Readback]:
        """아직 맡기지 않았고 만료되지 않은 되읽기(새 세션으로 이을 때 넘김)."""
        now = self.clock()
        return [rb for t, rb in self.readbacks.items() if t not in self.delegated and now - rb.created <= ttl]

    def replies_after(self, t0: float) -> list[str]:
        return [t for (at, t) in self.user_turns if at > t0]

    async def wait_reply_after(self, t0: float, timeout: float) -> list[str]:
        deadline = self.clock() + timeout
        while True:
            got = self.replies_after(t0)
            if got or timeout <= 0:
                return got
            left = deadline - self.clock()
            if left <= 0:
                return got
            try:
                await asyncio.wait_for(self._event().wait(), timeout=left)
            except asyncio.TimeoutError:
                return self.replies_after(t0)

# (12-20 voice-front-concise-replies) 읽기 · 화면 도구 설명 끝에 앞말 금지 한 줄 — 엔진이 도구를 고를 때 보는 글
for _n in READ_TOOLS + STAGE_TOOLS + BOARD_TOOLS:
    if _n in TOOL_SPECS and NO_PREAMBLE_NOTE not in TOOL_SPECS[_n]["description"]:
        TOOL_SPECS[_n]["description"] += NO_PREAMBLE_NOTE


def _int(x: Any) -> int | None:
    try:
        return int(x) if x not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _norm(s: str) -> str:
    return " ".join((s or "").split())


class FactoryTools:
    def __init__(
        self,
        board: Board,
        inbox: VoiceInbox,
        session: Session,
        *,
        reply_wait_secs: float = REPLY_WAIT_SECS,
        read_delay_secs: float = 0.0,
        audit: Callable[[dict], None] | None = None,
        allow_delegate: bool = True,
        cs_name: str | None = None,  # (CS) 이름 붙은 접속 키의 이름 · 등급 — 서버가 키에 묶은 값(모델 · 사용자 글이 아님)
        cs_grade: str | None = None,
        local: bool | None = None,  # 이 맥 화면의 접속인가(서버가 요청에서 판단 — app.open_session). None = 접속 키로 들어온 것만 이 맥으로 봄
        only: tuple[str, ...] | None = None,  # 이 이름의 도구만(저널 TV 모드 — tv.py). 엔진이 다른 이름을 불러도 여기서 거절한다
        cs_write: bool = True,  # (CS) 외부 쓰기 스위치(VOICE_REMOTE_ALLOW_DELEGATE) — 0 이면 접수 등급 키도 사례를 남기지 못함
    ):
        self.board = board
        self.only = only
        self.local = (session.who == "access-key") if local is None else bool(local)
        self.readback_card = False  # True = 되읽기를 화면 카드로만(앞단 세션) — 소리로 읽지 않으므로 결과에 say 를 주지 않는다
        self.on_discussion: Callable[[str, dict], Any] | None = None  # 논의 기록(discussions.py) — 앞단 세션만
        self.cs_name, self.cs_grade, self.cs_write = cs_name, cs_grade, cs_write
        if cs_name:
            board.hide_values = True  # 현장 접속 키는 가치 점수를 보지 않는다(dash.py 와 같은 규칙) — 도구 · 보드 보기 · 자세히 모두
        self.allow_delegate = allow_delegate  # False = 외부 접속 세션에서 일 맡기기를 끔(VOICE_REMOTE_ALLOW_DELEGATE=0 · tunnel.py)
        self.inbox = inbox
        self.session = session
        self.reply_wait_secs = reply_wait_secs
        self.read_delay_secs = read_delay_secs  # 시험에서 느린 장부를 흉내 낼 때만
        self.audit = audit or (lambda row: None)
        self.on_screen: Callable[[dict], None] | None = None  # 도구 결과의 화면 본문(마크다운)을 받는 곳(앞단 화면)
        self.on_result: Callable[[str, dict, dict], None] | None = None  # 도구 결과가 엔진으로 가기 전(출처 모으기 — sources.py)
        self.on_board: Callable[[dict], Any] | None = None  # show_board — 보드 보기를 무대에(앞단 세션만 — boardview.BoardRuntime)
        self.on_explain: Callable[[dict], dict] | None = None  # 그림 설명 계획을 받는 곳(앞단 세션 — MCP 에는 없음)
        self.on_stage_view: Callable[[dict], dict] | None = None  # 무대 크게 보기 · 원래대로(앞단 세션 — MCP 에는 없음)
        self.on_briefing: Callable[[dict], Any] | None = None  # 주간 보고 띄우기 · 넘기기(앞단 세션 — briefing.py)
        self.on_event: Callable[[dict], None] | None = None  # 화면에 보낼 것(영상 팝업 · 새 탭) — 앞단 세션만
        self.seen_urls: dict[str, str] = {}  # 이 세션의 도구 결과 · 알림에 나온 주소 → 어디서(열어도 되는 주소)
        # 영상 검토(review.py attach) — 장면 보기 · 장면 id 확인 · 맡기기 첨부. 앞단 세션만(MCP 에는 없음)
        self.on_review_notes: Callable[[dict], Any] | None = None
        self.on_review_check: Callable[[list[str]], list[str]] | None = None
        self.on_review_attach: Callable[[list[str], float | None, str], dict | None] | None = None
        self.on_look = None  # 띄운 그림에 적힌 글을 이미지 입력 모델로 읽기(pictures.attach) — 앞단 세션만
        self.on_picture = None  # 그림 보기로 띄우기 · 넘기기(pictures.attach) — 앞단 세션만

    def note_urls(self, obj: Any, source: str) -> None:
        """도구 결과 · 오케스트레이터 알림에 실제로 나온 주소를 적어 둔다 — open_link(url) 는 여기 있는 주소만 연다."""
        for u in media.urls_in(obj):
            self.seen_urls.setdefault(u, source)

    async def call(self, name: str, args: dict | None = None) -> dict:
        args = dict(args or {})
        if self.only is not None and name not in self.only:
            self.audit({"kind": "tool-refused", "name": name, "code": "not-here"})
            return {"ok": False, "summary": "이 화면에서는 보고 있는 소식의 설명만 할 수 있어요."}
        if name in atlasread.NAMES:
            if not self.local:  # 비공개 코드의 이름 · 설명 — 이 맥 화면에서만(dash.py 의 아키텍처 자료와 같은 규칙)
                self.audit({"kind": "tool-refused", "name": name, "code": "local-only"})
                return {"ok": False, "say": atlasread.LOCAL_ONLY_SAY}
            result = await asyncio.to_thread(atlasread.call, args)
            self.audit({"kind": "tool", "name": name, "args": args, "ok": result.get("ok")})
            return result
        if name in recall.NAMES:
            if not self.local:  # 작업 기록에는 내부 사정이 들어 있다 — 이 맥 화면에서만(아키텍처 자료와 같은 규칙)
                self.audit({"kind": "tool-refused", "name": name, "code": "local-only"})
                return {"ok": False, "say": recall.LOCAL_ONLY_SAY, "summary": recall.LOCAL_ONLY_SAY}
            result = await asyncio.to_thread(recall.call, args)
            self.audit({"kind": "tool", "name": name, "args": args, "ok": result.get("ok")})
            return result
        if name in DISCUSSION_TOOLS:
            if self.on_discussion is None or not self.local:
                return {"ok": False, "say": "논의 기록은 이 맥의 음성 화면에서만 남길 수 있어요."}
            await self.session.settle()
            return await self.on_discussion(name, args)
        if name in codegraph.NAMES:
            if is_remote_who(self.session.who):   # 외부 접속 세션은 비공개 코드 조각을 보지 못한다(위임 결정 Q5 · 맡기기 설정과 별개)
                self.audit({"kind": "tool-refused", "name": name, "code": "remote-off"})
                return {"ok": False, "say": codegraph.REMOTE_OFF_SAY, "summary": codegraph.REMOTE_OFF_SAY}
            return await codegraph.call(name, args, self.audit)
        if name in READ_TOOLS:
            if self.read_delay_secs:
                await asyncio.sleep(self.read_delay_secs)
            fn = getattr(self.board, name)
            allowed = set(TOOL_SPECS[name]["properties"])
            kwargs = {k: v for k, v in args.items() if k in allowed and v not in (None, "")}
            try:
                result = await asyncio.to_thread(fn, **kwargs)
            except (TypeError, ValueError) as e:
                result = {"ok": False, "summary": f"도구 인자가 맞지 않아요: {e}"}
            self.audit({"kind": "tool", "name": name, "args": kwargs, "ok": result.get("ok")})
            if name != "research_items" and kwargs.get("doc") != "research":  # 바깥에서 모은 조사 글의 주소는 열 수 있는 주소로 세지 않음
                self.note_urls(result, name)
            return result
        if name == "show_video":
            return self.show_video(str(args.get("key") or ""), str(args.get("kind") or ""), args.get("index"))
        if name == "open_link":
            return self.open_link(str(args.get("url") or ""), str(args.get("key") or ""), str(args.get("which") or ""),
                                  args.get("index"))
        if name == "stage_view":
            if self.on_stage_view is None:
                return {"ok": False, "say": "그림 무대는 음성 화면에서만 바꿀 수 있어요."}
            result = self.on_stage_view(args)
            self.audit({"kind": "stage-view", "mode": result.get("mode"), "ok": result.get("ok"), "resumed": result.get("resumed")})
            return result
        if name == "briefing":
            if self.on_briefing is None:
                return {"ok": False, "say": "주간 보고는 음성 화면에서만 볼 수 있어요."}
            result = await self.on_briefing(args)
            self.audit({"kind": "briefing", "action": args.get("action"), "ok": result.get("ok")})
            return result
        if name == "show_board":
            if self.on_board is None:
                return {"ok": False, "say": "보드는 음성 화면에서만 그릴 수 있어요."}
            result = await self.on_board(args)
            self.audit({"kind": "show-board", "view": args.get("view"), "filter": args.get("filter"), "ok": result.get("ok")})
            return result
        if name == "explain_diagram":
            if self.on_explain is None:
                return {"ok": False, "say": "그림 설명은 음성 화면에서만 할 수 있어요."}
            result = self.on_explain(args)
            self.audit({"kind": "explain", "ok": result.get("ok"), "steps": result.get("steps"), "plan": result.get("plan")})
            return result
        if name == "show_picture":
            if self.on_picture is None:
                return {"ok": False, "seen": False, "say": "그림은 음성 화면에서만 띄울 수 있어요."}
            result = await self.on_picture(args)
            self.audit({"kind": "show-picture", "args": args, "ok": result.get("ok"), "seen": result.get("seen")})
            return result
        if name == "look_picture":
            if self.on_look is None:
                return {"ok": False, "say": "그림은 음성 화면에서만 볼 수 있어요."}
            result = await self.on_look(args)
            self.audit({"kind": "look-picture", "ok": result.get("ok"), "secs": result.pop("secs", None)})
            return result
        if name == "review_notes":
            if self.on_review_notes is None:
                return {"ok": False, "say": "영상 검토는 음성 화면에서만 할 수 있어요."}
            return await self.on_review_notes(args)
        if name == "ask_orchestrator":
            await self.session.settle()
            return self.ask_orchestrator(args.get("question", ""), args.get("heard", ""), args.get("want", ""))
        if name == "readback":
            if args.get("cancel") in (True, "true"):
                return self.cancel_readback()
            await self.session.settle()  # 카드가 유일한 되읽기다 — 마지막 말까지 보이게
            return self.readback(args.get("text", ""), args.get("heard", ""), args.get("review"), args.get("added", ""))
        if name == "delegate":
            return await self.delegate(args.get("token", ""), args.get("text", ""), args.get("user_reply"))
        return {"ok": False, "summary": f"모르는 도구예요: {name}"}

    # ---- 등급 0 · 영상 보여 주기 · 관련 주소 열기(media.py) ----------------------------------------
    def _change(self, key: str) -> tuple[dict | None, dict | None]:
        return self.board._find(key)

    def show_video(self, key: str, kind: str = "", index: Any = None) -> dict:
        if self.on_event is None:
            return {"ok": False, "say": "영상은 음성 화면에서만 틀 수 있어요."}
        c, err = self._change(key)
        if err:
            return err
        vids = media.videos_of(c)
        name = c.get("key")
        if not vids:
            return {"ok": False, "say": f"{name} 에는 아직 영상이 없어요."}
        cands = [v for v in vids if v["kind"] == kind] if kind in media.KINDS else vids
        if not cands:
            have = " · ".join(v["label"] or v["id"] for v in vids)
            return {"ok": False, "say": f"{name} 에는 {media.KINDS[kind]} 영상이 없어요. 있는 영상: {have}."}
        v, cands = media.pick(cands, _int(index))
        if v is None:
            labels = " · ".join(f"{i + 1}) {x['label'] or x['id']}" for i, x in enumerate(cands))
            return {"ok": False, "choices": cands, "say": f"영상이 {len(cands)}편이에요 — {labels}. 어느 걸 틀까요?"}
        self.note_urls(v["url"], "show_video")
        self.on_event({"type": "video", "id": v["id"], "key": name, "label": v["label"], "title": c.get("title") or name})
        self.audit({"kind": "video", "key": name, "id": v["id"]})
        return {"ok": True, "video": v["id"], "label": v["label"],
                "say": f"{v['label'] or '영상'} 틀었어요.",
                "note": "영상이 화면 팝업에서 재생된다. 결과의 say 한마디만 하고 말을 멈춘다."}

    def open_link(self, url: str = "", key: str = "", which: str = "", index: Any = None) -> dict:
        if self.on_event is None:
            return {"ok": False, "say": "페이지는 음성 화면에서만 열 수 있어요."}
        if url:
            u = media.clean_url(url)
            if not u or u not in self.seen_urls:
                self.audit({"kind": "open-refused", "why": "not-seen"})
                return {"ok": False, "code": "not-allowed",
                        "say": "그 주소는 장부나 이 대화에 나온 적이 없어 열지 않았어요. 어느 change 의 주소인지 알려 주세요."}
            return self._open(u, "", self.seen_urls[u])
        if not key:
            return {"ok": False, "say": "어느 change 의 주소를 열까요?"}
        c, err = self._change(key)
        if err:
            return err
        record, _src = self.board.docs.read(c, "record")
        links = media.links_of(c, record)
        if which == "video":
            cands = [x for x in links if x["which"] in ("demo", "explain", "video")]
        elif which:
            cands = [x for x in links if x["which"] == which]
        else:
            cands = links
        if not cands:
            what = {"pr": "PR", "demo": "데모 영상", "explain": "설명 영상", "video": "영상", "link": "링크"}.get(which, "열 주소")
            return {"ok": False, "say": f"{c.get('key')} 에는 {what}가 없어요."}
        x, cands = media.pick(cands, _int(index))
        if x is None:
            labels = " · ".join(f"{i + 1}) {y['label']}" for i, y in enumerate(cands[:6]))
            return {"ok": False, "choices": [{"label": y["label"], "which": y["which"]} for y in cands[:6]],
                    "say": f"열 수 있는 주소가 {len(cands)}개예요 — {labels}. 어느 걸 열까요?"}
        self.note_urls(x["url"], "ledger")
        return self._open(x["url"], x["label"], "ledger")

    def _open(self, url: str, label: str, source: str) -> dict:
        self.on_event({"type": "open", "url": url, "label": label})
        self.audit({"kind": "open", "url": url, "source": source})
        return {"ok": True, "url": url, "say": "화면에 띄웠어요." + (f" {label}." if label else ""),
                "note": "사람 화면이 새 탭으로 연다(브라우저가 막으면 대화에 「열기」 단추 카드). 주소를 소리 내어 읽지 않는다."}

    # ---- 등급 0 · 오케스트레이터에게 묻기 -------------------------------------------
    def ask_orchestrator(self, question: str, heard: str = "", want: str = "") -> dict:
        """voice-inbox.jsonl 에 kind=question 줄(질문 번호 V-… — 맡기기의 접수 번호와 같은 그날 번호). 오케스트레이터가 bin/say --ref 로 답한다.
        같은 사람의 같은 질문은 같은 분 안에서 한 줄만(두 번 불러도 같은 번호).
        want=why(기록에 없는 까닭 — design-recall): 줄에 want 를 남기고 글 앞에 「[까닭 질문]」을 붙인다. 답에 근거 자리(say --basis)가 없으면
        앞단이 기록이 아니라 작업 채팅의 기억이라고 밝히게 한다(front.SayDispatcher).
        want=diagram(새 그림 그리기 — V-1219-08): 줄에 want 를 남기고 글 앞에 「[그림 요청]」을 붙여, 작업 채팅이
        Mermaid 그림 + 단계(say --md --steps)로 답하게 한다(watch 가 want 를 보이지 않아도 글로 알 수 있게).
        (12-20 ask-orchestrator-when-unknown) 질문은 일 맡기기가 아니다 — 결과에
        receipt(접수 번호)를 주지 않고 ref(질문 번호)만 주며, 말(say)에 「접수」 · 번호가 없다. 번호는 화면 칩(audit → asked)에만."""
        question, heard = _norm(question), _norm(heard)
        if not question:
            return {"ok": False, "say": "무엇을 물어볼지 한 번 더 말씀해 주세요."}
        draw, why = want == "diagram", want == "why"
        tag = DRAW_TAG if draw else WHY_TAG if why else ""
        if tag and not question.startswith(tag):
            question = f"{tag} {question}"
        minute = self.inbox._now().strftime("%Y%m%d%H%M")  # 같은 분 = 같은 질문 한 줄
        try:
            ses = self.session
            extra, words = row_extra(ses.said, ses.said.cut, float("inf"), screen=ses.screen(), prev=ses.said.prev)
            row, new = self.inbox.append(who=ses.who, text=question, heard=words or heard or question, fp_heard=heard or question,
                                         nonce=f"q:{minute}", kind="question", want=want if draw or why else "", extra=extra)
            if new:
                ses.said.handed(row["id"])
        except (OSError, ValueError) as e:
            self.audit({"kind": "ask-failed", "error": type(e).__name__})
            return {"ok": False, "ref": None, "say": ASK_FAILED_SAY}
        self.audit({"kind": "ask", "id": row["id"], "new": new, "want": want if draw or why else "answer"})
        if draw:
            return {
                "ok": True,
                "ref": row["id"],
                "say": ASK_DRAW_SAY,
                "note": "질문을 넘긴 것이지 일을 맡긴 것이 아니다 — 「접수」 · 번호를 말하지 않는다(번호는 화면 칩에 있음). "
                        "그린 그림은 나중에 [오케스트레이터 알림]과 함께 화면 무대에 뜨고 앞단이 단계마다 「[설명 단계 i/n] «…»」을 보낸다. 그 전에 그림을 짐작해 말하지 않는다.",
            }
        return {
            "ok": True,
            "ref": row["id"],
            "say": ASK_WHY_SAY if why else ASK_SAY,
            "note": ("design_why 에서 찾은 것 가운데 질문에 답이 되는 데까지를 먼저 말하고, 기록에 없는 것이 무엇인지 밝힌 뒤 say 를 붙인다. say 만 말하고 끝내지 않는다. " if why else "")
                    + "질문을 넘긴 것이지 일을 맡긴 것이 아니다 — 「접수」 · 「맡겼어요」 · 번호를 말하지 않는다(번호는 화면 칩에 있음). "
                    "확인한 답은 나중에 [오케스트레이터 알림]으로 온다 — 그때 「채팅에서 확인해 보니 …」처럼 1인칭으로 전한다. 그 전에는 답을 짐작해 말하지 않는다.",
        }

    # ---- 등급 1 -------------------------------------------------------------
    def readback(self, text: str, heard: str, review: Any = None, added: str = "") -> dict:
        if not self.allow_delegate:
            self.audit({"kind": "readback-refused", "code": "remote-off"})
            return {"ok": False, "say": REMOTE_OFF_SAY, "note": "이 세션에서는 일을 맡길 수 없다. 다시 되읽지 않는다."}
        text, heard, added = _norm(text), _norm(heard), _norm(str(added or ""))
        if not text:
            return {"ok": False, "say": "무엇을 맡길지 한 번 더 말씀해 주세요."}
        token = "rb-" + secrets.token_hex(4)
        # 영상 검토 장면(review_notes 의 id) — 이 세션에 있는 장면만 붙인다(없는 id 는 빼고 알림)
        asked = [str(x) for x in review if isinstance(x, str)][:12] if isinstance(review, list) else []
        known = self.on_review_check(asked) if asked and self.on_review_check is not None else []
        ses = self.session
        rb = Readback(token, text, heard, ses.clock(), known, added=added, screen=ses.screen(), start=ses.request_start(),
                      rid=secrets.token_hex(4))
        ses.readbacks[token] = rb
        said, _w = row_extra(ses.said, rb.start, rb.created, screen=rb.screen)
        self.audit({"kind": "readback", "token": token, "text": text, "heard": heard, "rid": rb.rid, "added": added,
                    "said": said.get("said") or [], "screen": rb.screen, **({"pictures": said["pictures"]} if said.get("pictures") else {}), **({"review": known} if known else {})})
        out = {
            "ok": True,
            "token": token,
            "text": text,
            "note": "아직 맡기지 않았다. 사람이 맞다고 하면 delegate(token) 을 부르고, 아니라고 하면 다시 듣는다.",
        }
        if self.readback_card:
            out["screen_shown"] = "되읽기 카드(확인을 기다림)"
            out["note"] = "되읽는 글은 화면 카드에 떴다. 소리로 말하지 않고 사람의 답을 기다린다. " + out["note"]
        else:
            out["say"] = f"「{text}」라고 맡길까요?"
        if known:
            out["review"] = known
        if set(asked) - set(known):
            out["review_missing"] = sorted(set(asked) - set(known))
        return mask(out)

    def cancel_readback(self) -> dict:
        gone = self.session.cancel_readbacks()
        self.audit({"kind": "readback-cancelled", "rids": [rb.rid for rb in gone],
                    "words": [r.epoch for r in self.session.said.rows if r.dropped]})
        out = {"ok": True, "cancelled": len(gone), "note": "맡기지 않고 거두었다. 화면 카드가 알린다 — 말하지 않는다."}
        return out if self.readback_card else {**out, "say": "네, 맡기지 않을게요."}

    async def delegate(self, token: str, text: str = "", user_reply: str | None = None) -> dict:
        if not self.allow_delegate:
            return self._refuse(REMOTE_OFF_SAY, "remote-off")
        rb = self.session.readbacks.get((token or "").strip())
        if rb is None:
            return self._refuse("되읽기 표가 없어요. 무엇을 맡길지 먼저 되읽어 확인할게요.", "no-readback")
        if self.session.clock() - rb.created > READBACK_TTL_SECS:
            self.session.readbacks.pop(rb.token, None)
            return self._refuse("확인한 지 오래돼서 다시 되읽을게요.", "expired")
        if text and _norm(text) != rb.text:
            return self._refuse("되읽은 말과 달라요. 바뀐 내용으로 다시 되읽을게요.", "text-changed")
        if user_reply is not None:
            replies = [_norm(user_reply)] if _norm(user_reply) else []
        else:
            replies = await self.session.wait_reply_after(rb.created, self.reply_wait_secs)
        if not replies:
            return self._refuse("확인 답을 아직 못 들었어요. 맞으면 「응, 맡겨 줘」처럼 또박또박 말해 주세요.", "no-reply")
        # 원래 말 — 되읽기를 만들기 전에 시작한 사람 말을 앞단의 기록에서(엔진이 쓴 heard 에 기대지 않음). 늦게 온 받아쓴 글도 잠깐 기다린다.
        await self.session.settle()
        said = self.session.said
        extra, words = row_extra(said, rb.start, rb.created, screen=rb.screen, prev=said.prev, confirm=replies)
        if rb.added:
            extra["added"] = mask(rb.added)
        # 영상 검토 첨부(review.py) — 되읽기 전에 시작한 사람 말만 그 장면의 받아쓴 말로 넣는다(확인 답 「응」은 빼려고)
        att = None
        if rb.review and self.on_review_attach is not None:
            att = self.on_review_attach(rb.review, rb.created, "")
            if att:
                extra["review"] = att
        try:
            row, new = self.inbox.append(who=self.session.who, text=rb.text, heard=words or rb.heard or rb.text, fp_heard=rb.heard,
                                         nonce=rb.token, extra=extra)
        except (OSError, ValueError) as e:
            self.audit({"kind": "delegate-failed", "token": rb.token, "error": type(e).__name__})
            return self._refuse("접수 파일에 쓰지 못했어요. 화면에서 확인해 주세요.", "write-failed")
        self.session.delegated[rb.token] = row["id"]
        if new:
            said.handed(row["id"])
            self.session.delegated_at = self.session.clock()
        if att and self.on_review_attach is not None:
            self.on_review_attach(rb.review, rb.created, row["id"])  # 묶음에 접수 번호를 적는다
        n_review = len((row.get("review") or {}).get("moments") or [])
        self.audit({"kind": "delegate", "id": row["id"], "token": rb.token, "rid": rb.rid, "reply": replies[-1], "new": new,
                    **({"review": n_review} if n_review else {})})
        return {
            "ok": True,
            "receipt": row["id"],
            "say": f"{DELEGATED_PREFIX}. 접수 {row['id']}." + (f" 검토 장면 {n_review}개를 함께 넘겼어요." if n_review else ""),
            "duplicate": not new,
            "note": "오케스트레이터가 이 접수 번호로 결과를 따로 알려 준다. 그 전에는 결과를 지어내지 않는다.",
        }

    def _refuse(self, why: str, code: str) -> dict:
        self.audit({"kind": "delegate-refused", "code": code})
        return {"ok": False, "receipt": None, "code": code, "say": f"{NOT_DELEGATED_PREFIX}. {why}"}



