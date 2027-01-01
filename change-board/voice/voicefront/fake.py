"""시험용 fake 엔진 — 받아쓴 글(대본)을 넣으면 소리 대신 글을 내보낸다.

실제 엔진이 하는 「무엇을 할지 판단」은 대본이 대신한다(대본 = 시험이 정한 모델의 판단).
fake 가 스스로 뜻을 읽지 않으므로 정규식 · 낱말 규칙이 없다. 대신 Pipecat 의 진짜 도구 호출 길
(register_function · run_function_calls · 비동기 도구 결과 · 문맥 집계)을 그대로 지나가게 해
도구 · say 큐 · 「맡겼어요」 막기 · 오래 걸리는 도구를 실제 엔진 없이 시험한다.

대본(JSON 객체): 사람 말(받아쓴 글 그대로) → 할 일
  {"지금 뭐 돌고 있어?": {"call": "status"},
   "밀스톤 영상 다시 찍어": {"call": "readback", "args": {"text": "밀스톤 change 영상 다시 찍기", "heard": "$heard"}},
   "응": {"call": "delegate", "args": {"token": "$last_token"}},
   "고마워": {"say": "네."}}
- "$heard" = 그 사람 말, "$last_token" = 문맥에서 가장 최근 되읽기 · 사례 초안 결과의 token(논의 표는 뺌).
- "$last_dn" = 가장 최근 discussion_notes 결과의 token.
- "$review_ids" = 가장 최근 review_notes 결과의 장면 id 목록, 글 안의 "$review_head" = 그 첫 장면의 head(영상 검토 — 대본이 정한 판단).
- 도구 결과를 받으면 결과의 say(없으면 summary)를 그대로 말한다(지시문을 따르는 엔진처럼).
- 「[오케스트레이터 알림 …]」 메시지를 받으면 그 내용을 말한다.
- 「[설명 단계 i/n] «…»」(그림 설명 — 앞단이 넣음)를 받으면 « » 안의 글을 말한다(지시문을 따르는 엔진처럼).
- 할 일에 "then" 이 있으면 앞 도구 결과를 받은 뒤 그 도구를 이어 부른다(예: change_doc → explain_diagram).
- {"look": true} = 가장 나중의 띄운 그림 알림을 보고, 그림이 왔으면 본다고 · 아니면 못 봤다고 말한다(aicto-sees-open-picture).
- 대본 파일이 바뀌면 다음 판단 때 다시 읽는다 — 음성 입력 화면 시험이 실제 로컬 받아쓰기가 낸 글을 열쇠로 더할 수 있게(local-dictation).
"""
from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

from pipecat.frames.frames import (
    Frame,
    LLMContextFrame,
    LLMFullResponseEndFrame,
    LLMFullResponseStartFrame,
    TTSAudioRawFrame,
    TTSStartedFrame,
    TTSStoppedFrame,
)
from pipecat.processors.aggregators.async_tool_messages import parse_message
from pipecat.processors.frame_processor import FrameDirection
from pipecat.services.llm_service import FunctionCallFromLLM, LLMService
from pipecat.services.settings import LLMSettings

from .prompts import NOTICE_MARK, PICTURE_MARK, REVIEW_MARK, STEP_MARK, step_body
from .screenctx import SCREEN_MARK

UNKNOWN_PREFIX = "(fake) 대본에 없는 말이에요: "
GREETING_MARK = "[접속 알림]"


def load_script(path: Path | None) -> dict:
    if not path:
        return dict(DEFAULT_SCRIPT)
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("fake 대본은 JSON 객체여야 합니다")
    return data


# 띄워 보기 · PWA 화면 시험용 기본 대본(시험은 자기 대본을 쓴다).
DEFAULT_SCRIPT: dict[str, Any] = {
    "지금 뭐 돌고 있어?": {"call": "status"},
    "검수 기다리는 거 있어?": {"call": "list_changes", "args": {"stage": "검수 대기"}},
    "물을 것 있어?": {"call": "asks"},
    "이번 주 가치 얼마나 만들었어?": {"call": "values"},
    "내가 답할 것 있어?": {"call": "asks"},
    "지금 무엇이 무엇을 기다려?": {"call": "waits"},
    "에이전트 몇 개 돌아?": {"call": "running_agents"},
    "최근에 뭐 들어왔어?": {"call": "recent_events"},
    "밀스톤 영상 다시 찍어": {"call": "readback", "args": {"text": "밀스톤 change 영상 다시 찍기", "heard": "$heard"}},
    "응": {"call": "delegate", "args": {"token": "$last_token"}},
    "그 change 버려": {"say": "그건 화면에서 해 주세요."},
    "voice-front 아키텍처 어떻게 됐어?": {"call": "change_doc", "args": {"key": "voice-front", "doc": "design", "section": "구조"}},
    "최근에 끝난 거 뭐 있어?": {"call": "recent_done"},
    # 영상 팝업 · 새 탭(장부의 것만) — 시험용 합성 장부(login-fix 영상 둘 · mobile-tabs PR)
    "로그인 수정 데모 영상 보여 줘": {"call": "show_video", "args": {"key": "login-fix", "kind": "demo"}},
    "로그인 수정 영상 보여 줘": {"call": "show_video", "args": {"key": "login-fix"}},
    "모바일 탭 PR 열어 줘": {"call": "open_link", "args": {"key": "mobile-tabs", "which": "pr"}},
    "(시험) 지어낸 주소 열어 줘": {"call": "open_link", "args": {"url": "https://evil.example/steal"}},
    # 그림 설명(무대 · 실시간 포커스) — 설계 「구조」 절을 띄운 뒤 단계 계획을 낸다(id 는 시험용 합성 설계의 그림)
    "voice-front 구조 그림으로 설명해 줘": {
        "call": "change_doc", "args": {"key": "voice-front", "doc": "design", "section": "구조"},
        "then": {"call": "explain_diagram", "args": {"title": "음성 앞단 구조", "steps": [
            {"say": "왼쪽의 PWA 음성 페이지가 웹RTC 로 이 맥의 음성 앞단에 붙어요.", "focus": ["PWA", "GW", "PWA-->GW"]},
            {"say": "음성 앞단은 오픈AI 리얼타임과 웹소켓 하나로 말을 주고받아요.", "focus": ["GW", "ENG", "GW-->ENG"]},
            {"say": "답에 필요한 건 공장 도구가 보드 장부에서 읽어 와요.", "focus": ["TOOLS", "BOARD", "GW-->TOOLS", "TOOLS-->BOARD"]},
            {"say": "일을 맡기면 보이스 인박스에 한 줄을 남겨 오케스트레이터에게 넘겨요.", "focus": ["VIN", "TOOLS-->VIN"]},
        ]}},
    },
    # V-1219-08 — 한 번 설명한 뒤 이어지는 그림 설명(같은 화면의 다른 그림 · 사람이 무대를 닫은 뒤 · 설명 중 새 설명)
    "voice-front 그림 절 설명해 줘": {
        "call": "change_doc", "args": {"key": "voice-front", "doc": "design", "section": "그림"},
        "then": {"call": "explain_diagram", "args": {"title": "소리 길", "diagram": 0, "steps": [
            {"say": "마이크 소리는 먼저 말 감지를 지나요.", "focus": ["MIC", "VAD", "MIC-->VAD"]},
            {"say": "말이 끝났다고 보면 엔진 마린에게 넘겨요.", "focus": ["VAD", "ENG", "VAD-->ENG"]},
            {"say": "엔진의 답은 스피커로 나가요.", "focus": ["ENG", "SPK", "ENG-->SPK"]},
            {"say": "그림이 든 답이면 그림 무대에도 떠요.", "focus": ["ENG", "STAGE", "ENG-->STAGE"]},
        ]}},
    },
    "그 순서도로 설명해 줘": {"call": "explain_diagram", "args": {"title": "말 한 차례", "diagram": 1, "steps": [
        {"say": "사람이 말하면 음성 앞단이 그 소리를 엔진에 보내요.", "focus": ["P", "G", "msg:1", "msg:2"]},
        {"say": "도구가 필요하면 엔진이 공장 도구를 불러 결과를 받아요.", "focus": ["E", "T", "msg:3", "msg:4"]},
        {"say": "그림이 든 답이면 무대에, 글만이면 말풍선에 보여요.", "focus": ["G", "P", "msg:5", "msg:6"]},
    ]}},
    "voice-front 말 한 차례 그림 띄워 줘": {"call": "change_doc", "args": {"key": "voice-front", "doc": "design", "section": "말 한 차례"}},
    "순서도 짚으면서 설명해 줘": {"call": "explain_diagram", "args": {"title": "말 한 차례 — 짚어 보기", "steps": [
        {"say": "첫 화살표 둘은 사람 말이 앞단을 거쳐 엔진에 닿는 길이에요.", "focus": ["P", "G", "E", "msg:1", "msg:2"]},
        {"say": "가운데 묶음은 엔진이 공장 도구를 부르는 대목이에요.", "focus": ["E", "T", "msg:3", "msg:4"]},
        {"say": "갈래 묶음은 그림이 든 답과 글만인 답을 나눠요.", "focus": ["G", "P", "msg:5", "msg:6"]},
        {"say": "마지막 두 화살표로 엔진의 답이 사람에게 들려요.", "focus": ["E", "G", "P", "msg:7", "msg:8"]},
    ]}},
    "잠깐": {"say": "네, 멈출게요."},
    # 그림 무대 크게 보기 · 원래대로(V-1219-11) — 뜻은 대본이 정한 모델의 판단(낱말로 가르지 않음)
    "크게 보여 줘": {"call": "stage_view", "args": {"mode": "full"}},
    "그림 확대해서 보여 줘": {"call": "stage_view", "args": {"mode": "full"}},
    "원래대로 보여 줘": {"call": "stage_view", "args": {"mode": "normal"}},
    "크게 보여 주고 설명은 그만해": {"call": "stage_view", "args": {"mode": "full", "resume": False}},
    # 새 그림 그리기(장부 문서에 없는 그림) — 작업 채팅에 그림 요청으로 넘김(V-1219-08)
    "길 안내 흐름을 순서도로 새로 그려 줘": {"call": "ask_orchestrator", "args": {
        "question": "길 안내 흐름을 순서도(시퀀스 다이어그램)로 새로 그려 단계별로 설명해 주세요", "heard": "$heard", "want": "diagram"}},
    # 대화 이어 붙이기 — 앞 연결의 요약이 지시문에 들어갔는지(엔진이 앞 대화를 기억)
    "아까 뭐 물어봤지?": {"recall": True},
    # 화면 맥락 — 지시문 끝의 「지금 대화 맥락」 줄 · 문맥의 화면 맥락 알림(가장 나중 것)에서 읽는다(convctx · 12-20)
    "지금 맥락이 뭐야?": {"context": True},
    "알림 관련 change 찾아 줘": {"call": "search_changes", "args": {"query": "알림"}},
    "지금 에이전트들이 뭐 하는지 오케스트레이터한테 물어봐 줘": {"call": "ask_orchestrator", "args": {"question": "지금 에이전트들이 무엇을 하고 있나요?", "heard": "$heard"}},
    "(시험) 받아쓰기 조각": {"transcribe": {"deltas": ["최근에", " 완료한", " 건들이", " 어떤", " 것", "들이", " 있어", "?"],
                                     "final": "최근에 완료한 건들이 어떤 것들이 있어?"}},
    "(시험) 빈 받아쓰기": {"transcribe": {"deltas": [], "final": ""}},
    # 영상 검토(판서 · 말 → 장면 보기 → 되읽기) — 시험용 합성 장부 login-fix 의 데모 영상
    "이 단추를 오른쪽으로 옮기고 글자를 크게 해 줘": {
        "call": "review_notes",
        "then": {"call": "readback", "args": {"text": "$review_head — 동그라미 친 단추를 오른쪽으로 · 글자를 크게",
                                               "heard": "$heard", "review": "$review_ids"}}},
    "(시험) 검토 장면 보기": {"call": "review_notes"},
}


def _text_of(msg: dict) -> str:
    content = msg.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(p.get("text", "") for p in content if isinstance(p, dict))
    return ""


def _result_speech(raw: Any) -> str | None:
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            return raw.strip() or None
    if isinstance(raw, dict):
        return raw.get("say") or raw.get("summary")
    return None


class ScriptedBrain:
    def __init__(self, script: dict, path: Path | None = None):
        self.script = script
        self.path = Path(path) if path else None  # (시험) 대본 파일 — 바뀌면 다시 읽음
        self._mtime = self._stat()
        self.carried = ""  # 지시문에 붙은 앞 연결 요약(대화 이어 붙이기) — recall 이 읽음
        self.then: dict | None = None  # 앞 도구 결과를 받은 뒤 이어 부를 도구(대본의 "then")
        self.heard = ""
        self.lead = ""  # 도구 결과를 말하기 전에 먼저 할 말(대본의 "lead") — 실제 엔진이 찾은 것을 말하고 도구를 부르는 모양

    def _stat(self):
        try:
            return self.path.stat().st_mtime_ns if self.path else None
        except OSError:
            return None

    def _fresh(self) -> None:
        m = self._stat()
        if self.path is not None and m != self._mtime:
            self._mtime = m
            try:
                self.script = load_script(self.path)
            except (OSError, ValueError):
                pass

    def decide(self, messages: list) -> dict | None:
        self._fresh()
        msgs = [m for m in messages if isinstance(m, dict)]
        # 영상 검토 메모(앞단이 대답 없이 넣음)는 대답할 말이 아니다 — 뒤에 붙어 있어도 건너뛴다
        # 지금 화면 알림(screenctx — system 줄)도 같다
        while msgs and _text_of(msgs[-1]).startswith(REVIEW_MARK if msgs[-1].get("role") == "user" else (SCREEN_MARK, PICTURE_MARK, REVIEW_MARK)):
            msgs.pop()
        if not msgs:
            return None
        last = msgs[-1]
        role = last.get("role")
        if role == "tool":
            payload = parse_message(last)
            if payload is not None and payload.kind == "started":
                return None  # 비동기 도구가 막 시작됨 — 아무 말 없이 다음 차례로
            if self.then is not None:
                return self._chain(msgs)
            return self._spoken(_result_speech(_text_of(last)))
        if role == "developer":
            payload = parse_message(last)
            if payload is not None:
                if payload.kind != "final":
                    return None
                if self.then is not None:
                    return self._chain(msgs)
                return self._spoken(_result_speech(payload.result))
            return None
        if role == "user":
            text = _text_of(last).strip()
            if text.startswith(GREETING_MARK):
                return {"say": "네, 듣고 있어요."}
            if text.startswith(STEP_MARK):
                return {"say": step_body(text)}
            if text.startswith(NOTICE_MARK):
                body = text.split("]", 1)[-1].strip()
                body = body.split(" 이 알림을", 1)[0].split(" 접속 전에 쌓인 알림", 1)[0].strip()
                return {"say": body}
            act = self.script.get(text)
            if act is None:
                return {"say": UNKNOWN_PREFIX + text}
            self.then, self.heard = act.get("then"), text
            return self._resolve(act, text, msgs)
        return None

    def _spoken(self, speech: str | None) -> dict | None:
        lead, self.lead = self.lead, ""
        return {"say": f"{lead} {speech or ''}".strip()} if lead or speech else None

    def _chain(self, msgs: list[dict]) -> dict:
        act, self.then = self.then, (self.then or {}).get("then")  # "then" 은 겹쳐도 된다(field_knowledge → field_open → explain_diagram)
        return self._resolve(act, self.heard, msgs)

    def _resolve(self, act: dict, heard: str, msgs: list[dict]) -> dict:
        if "say" in act:
            return {"say": act["say"]}
        if act.get("recall"):  # (시험) 지시문의 앞 연결 요약에서 사람이 마지막으로 한 말 — 엔진이 앞 대화를 기억하는지
            said = [ln[len("- 사람: "):] for ln in self.carried.splitlines() if ln.startswith("- 사람: ")]
            return {"say": f"앞 대화에서 「{said[-1]}」라고 하셨어요." if said else "앞 대화가 없어요."}
        if act.get("context"):  # (시험) 엔진이 고른 맥락을 아는지 — 가장 나중의 맥락 알림, 없으면 지시문 끝 줄
            return {"say": self._context_answer(msgs)}
        if act.get("look"):  # (시험) 가장 나중의 띄운 그림 알림 — 그림이 온 것이면 본 것, 아니면 못 본 것
            return {"say": self._look(msgs)}
        if "transcribe" in act:  # (시험) 받아쓰기 조각 흉내 — 도구를 부르지 않음
            return {"transcribe": act["transcribe"]}
        args = {}
        for k, v in (act.get("args") or {}).items():
            if v == "$heard":
                v = heard
            elif v == "$last_token":
                v = self._last_token(msgs)
            elif v == "$last_dn":
                v = self._last_token(msgs, "dn-")
            elif v == "$review_ids":
                v = [m.get("id") for m in self._last_review(msgs)]
            elif isinstance(v, str) and "$review_head" in v:
                ms = self._last_review(msgs)
                v = v.replace("$review_head", ms[0].get("head", "") if ms else "")
            args[k] = v
        self.lead = act.get("lead", "")
        return {"call": act["call"], "args": args}

    @staticmethod
    def _look(msgs: list[dict]) -> str:
        for m in reversed(msgs):
            t = _text_of(m)
            if m.get("role") == "system" and t.startswith(REVIEW_MARK):  # 판서 — 무엇 위에 그렸는지까지 되풀이
                on = t.split("표시한 것: ")[-1].split(". ")[0] if "표시한 것: " in t else ""
                return ("아니요, 그 그림은 못 봤어요. " if "까닭: " in t else "네, 보고 있어요. ") + on
            if m.get("role") == "system" and t.startswith(PICTURE_MARK):
                if m.get("picture"):
                    return f"네, 보고 있어요. {m['picture']} 크기의 그림이에요."
                return "아니요, 그 그림은 못 봤어요." if "까닭: " in t else "지금 띄워 둔 그림이 없어요." if "닫았다" in t else "네, 앞서 본 그림이에요."
        return "띄운 그림이 있는지 모르겠어요."

    def _context_answer(self, msgs: list[dict]) -> str:
        import re

        pat = re.compile(r"「([^「」]+?) — ([^「」]*)」")
        for m in reversed(msgs):
            t = _text_of(m)
            if m.get("role") == "system" and "화면 맥락]" in t:
                hit = pat.search(t)
                return f"지금 맥락은 {hit.group(1)} 이에요." if hit and "골랐다" in t else "고른 맥락 없이 공장 전체를 보고 있어요."
        hit = re.search(r"지금 대화 맥락\(화면에서 고른 change\): (\S+) — ", self.carried)
        return f"지금 맥락은 {hit.group(1)} 이에요." if hit else "고른 맥락이 없어요."

    @staticmethod
    def _last_review(msgs: list[dict]) -> list[dict]:
        """가장 최근 review_notes 결과의 장면들(도구 결과의 꼴만 읽음)."""
        for m in reversed(msgs):
            if m.get("role") not in ("tool", "developer"):
                continue
            raw = _text_of(m)
            payload = parse_message(m)
            if payload is not None and payload.result:
                raw = payload.result
            try:
                d = json.loads(raw)
            except ValueError:
                continue
            if isinstance(d, dict) and isinstance(d.get("moments"), list):
                return [x for x in d["moments"] if isinstance(x, dict)]
        return []

    @staticmethod
    def _last_token(msgs: list[dict], prefix: str = "") -> str:
        for m in reversed(msgs):
            if m.get("role") not in ("tool", "developer"):
                continue
            raw = _text_of(m)
            payload = parse_message(m)
            if payload is not None and payload.result:
                raw = payload.result
            try:
                d = json.loads(raw)
            except ValueError:
                continue
            token = str(d.get("token") or "") if isinstance(d, dict) else ""
            if token and (token.startswith(prefix) if prefix else not token.startswith("dn-")):
                return token
        return ""


class FakeLLMService(LLMService):
    """글로 받고 글로 내보내는 LLM 서비스. 도구는 Pipecat 의 실제 함수 호출 길로 부른다."""

    def __init__(self, brain: ScriptedBrain, **kwargs):
        settings = LLMSettings(
            model="fake", system_instruction=None, temperature=None, max_tokens=None, top_p=None, top_k=None,
            frequency_penalty=None, presence_penalty=None, seed=None, filter_incomplete_user_turns=False,
            user_turn_completion_config=None,
        )
        super().__init__(settings=settings, **kwargs)
        # 소리가 없으므로 글은 「말하지 않을 글」로 내보낸다 → 화면(RTVI bot-output)에 곧바로 뜬다.
        self._skip_tts = True
        self.brain = brain
        self.spoken: list[str] = []
        self.voice_wav: Path | None = None  # (시험) 엔진이 직접 내는 「기존 목소리」 녹음
        self.said: list[str] = []  # 앞단이 바로 읽어 준 말(add_said) · 들은 데까지로 바꾼 답(trimmed)
        self.trimmed: list[str] = []
        self.fallback_wav: Path | None = None
        self.builtin: str = ""  # 목소리 서버 실패 뒤 바뀐 목소리(use_builtin_voice)
        self.renewed: list[str] = []
        self.pictures: list[dict] = []  # 받은 그림(띄운 그림 — pictures.py) {text, bytes, w, h}
        self.picture_sink = None  # 받은 그림을 적을 문맥(pictures.attach)
        self.picture_refuse = ""  # (시험) 그림을 거절하는 까닭
        self._last_seen: tuple | None = None
        # (시험) 응답마다 흘릴 가짜 usage — 실제 엔진(openai-realtime)의 response.done usage 와 같은 길로 앞단에 알린다(비용 칩)
        self.fake_usage: dict | None = None
        self.usage_log: list[dict] = []
        self.on_usage = None

    def service_metadata_frame(self):
        """실제 엔진(OpenAI Realtime — 서버 말 감지)처럼 사람 차례를 바깥 신호(Proposed…SpeakingFrame)로만 열고 닫는다.
        기본(받아쓴 글로 차례 시작 · 소리 분석으로 끝)이면 빈 끝 받아쓰기 뒤에 차례가 열린 채 남아 다음 답이 막혔다(12-19)."""
        from pipecat.frames.frames import LLMServiceMetadataFrame
        from pipecat.turns.user_stop import ExternalUserTurnStopStrategy
        from pipecat.turns.user_turn_strategies import ExternalUserTurnStrategies

        strategies = ExternalUserTurnStrategies()
        # 실제 엔진은 실시간 모드라 말 감지 끝에서 받아쓴 글을 기다리지 않고 차례를 닫는다(LLMContextAggregatorPair 가 바꿈).
        # fake 도 같게 — 받아쓴 글이 비어도 차례가 닫힌다.
        strategies.stop = [ExternalUserTurnStopStrategy(wait_for_transcript=False)]
        return LLMServiceMetadataFrame(service_name=self.name, user_turn_strategies=strategies)

    async def _simulate_transcript(self, spec: dict) -> None:
        """(시험) 받아쓰기 조각 흉내 — OpenAI Realtime 처럼 조각(Interim)들과 끝 받아쓰기를 위쪽으로 보낸다."""
        import asyncio as _aio

        from pipecat.frames.frames import (
            InterimTranscriptionFrame,
            ProposedUserStartedSpeakingFrame,
            ProposedUserStoppedSpeakingFrame,
            TranscriptionFrame,
        )
        from pipecat.utils.time import time_now_iso8601

        # 말 감지 시작 → 받아쓰기 조각 → 끝 받아쓰기 → 말 감지 끝. 차례는 말 감지 신호로만 열고 닫는다(위 service_metadata_frame).
        await self.broadcast_frame(ProposedUserStartedSpeakingFrame)
        for piece in spec.get("deltas") or []:
            await self.push_frame(InterimTranscriptionFrame(piece, "", time_now_iso8601()), FrameDirection.UPSTREAM)
            await _aio.sleep(0.05)
        await self.push_frame(TranscriptionFrame(spec.get("final", ""), "", time_now_iso8601()), FrameDirection.UPSTREAM)
        await _aio.sleep(0.05)
        await self.broadcast_frame(ProposedUserStoppedSpeakingFrame)

    async def _play_wav(self, text: str) -> None:
        """(시험) 기존 목소리 흉내 — 녹음을 글 길이만큼 낸다(초당 7글자)."""
        if self.voice_wav is None:
            return
        import wave

        with wave.open(str(self.voice_wav)) as w:
            rate, pcm = w.getframerate(), w.readframes(w.getnframes())
        need = int(max(0.6, len(text) / 7) * rate) * 2
        pcm = (pcm * (need // max(1, len(pcm)) + 1))[:need]
        await self.push_frame(TTSStartedFrame())
        for i in range(0, len(pcm), rate // 5):
            await self.push_frame(TTSAudioRawFrame(audio=pcm[i:i + rate // 5], sample_rate=rate, num_channels=1))
        await self.push_frame(TTSStoppedFrame())

    async def trim_items(self, items: list[str], heard: str) -> None:
        self.trimmed.append(heard)

    async def add_picture(self, text: str, jpeg: bytes, detail: str = "high", timeout: float = 8.0) -> tuple[bool, str]:
        """(시험) 그림 항목 — 실제 엔진처럼 받았는지 답하고, 문맥에 「무엇이 왔는지」만 적는다(내용은 읽지 않음)."""
        import io

        from PIL import Image

        if self.picture_refuse:
            return False, self.picture_refuse
        w, h = Image.open(io.BytesIO(jpeg)).size
        self.pictures.append({"text": text, "bytes": len(jpeg), "w": w, "h": h})
        if self.picture_sink is not None:
            self.picture_sink({"role": "system", "content": text, "picture": f"{w}×{h}"})
        return True, ""

    async def add_said(self, text: str) -> None:
        self.said.append(text)

    async def use_builtin_voice(self, voice: str) -> None:
        self.builtin = voice
        self.voice_wav = self.fallback_wav

    async def renew_session(self, summary: str) -> None:
        """새 세션으로 잇기(시험용) — 넘겨받은 요약만 적어 둔다."""
        self.renewed.append(summary)
        self.brain.carried = summary
        self._last_seen = None

    def carry_over(self, summary: str) -> None:
        """(시험) 앞 연결 요약을 지시문에 붙이는 자리 — 실제 엔진처럼 적어 두고, 대본의 recall 이 그것으로 답한다."""
        self.carried = summary
        self.brain.carried = summary

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if not isinstance(frame, LLMContextFrame):
            await self.push_frame(frame, direction)
            return
        messages = list(frame.context.get_messages())
        # 문맥 프레임은 같은 LLMContext 를 가리키므로, 앞 프레임이 늦게 처리되면 같은 문맥을 두 번 볼 수 있다.
        # 실제 엔진처럼 한 문맥 상태에는 한 번만 답한다.
        seen = (len(messages), json.dumps(messages[-1], ensure_ascii=False, default=str) if messages else "")
        if seen == self._last_seen:
            return
        self._last_seen = seen
        await self.push_frame(LLMFullResponseStartFrame())
        action = None
        try:
            action = self.brain.decide(messages)
            if action and action.get("say"):
                self.spoken.append(action["say"])
                # 실제 엔진(OpenAI Realtime · Pipecat 1.18)처럼 한 응답에 응답 시작 프레임이 두 번 온다 —
                # response.create 를 보낼 때 한 번, 답 말(assistant item)이 생길 때 또 한 번(conversation.item.added).
                # 앞단은 이것을 응답 하나로 세야 한다(V-1219-08: 두 번째를 「끼어든 응답」으로 세고 단계 말을 놓쳤음).
                await self.push_frame(LLMFullResponseStartFrame())
                await self._push_llm_text(action["say"])
                await self._play_wav(action["say"])
            elif action and action.get("transcribe"):
                # 따로 돌린다 — 조각이 위로 가면 user 집계가 「사람이 말을 시작함」으로 끼어들기를 알리고,
                # 그 끼어들기가 이 처리 자체를 취소해 끝 받아쓰기가 나가지 못했다(12-19 화면 시험에서 찾음).
                # 실제 엔진(OpenAI Realtime)도 받아쓰기를 수신 고리에서 따로 보낸다.
                self.create_task(self._simulate_transcript(action["transcribe"]), "fake-transcribe")
            elif action and action.get("call"):
                await self.run_function_calls([
                    FunctionCallFromLLM(
                        context=frame.context,
                        tool_call_id="fake-" + uuid.uuid4().hex[:8],
                        function_name=action["call"],
                        arguments=action.get("args") or {},
                    )
                ])
        finally:
            await self.push_frame(LLMFullResponseEndFrame())
            if self.fake_usage and action:  # 말하거나 도구를 부른 응답만(아무것도 안 한 문맥 처리는 세지 않음)
                self._emit_usage()

    def _emit_usage(self) -> None:
        import time as _t

        from .realtime_engine import usage_row

        row = usage_row(self.fake_usage)
        row.update({"t": round(_t.monotonic(), 3), "kind": "response", "modalities": ["audio"]})
        self.usage_log.append(row)
        if self.on_usage is not None:
            self.on_usage(row)
