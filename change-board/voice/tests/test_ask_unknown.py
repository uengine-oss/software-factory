"""(12-20 voice-front-ask-orchestrator-when-unknown) 모르는 사실은 곧바로 작업 채팅에 묻고 · 질문을 「접수」라 부르지 않고 ·
지적에는 짧게 인정한다. PO 녹화 2026-12-20 21:51 — 「오케스트레이터한테 물어보면 URL이 다 나오지」 · 「물어보는 걸 접수로 할 필요는 없어」.
뜻 판단(질문인지 맡기기인지 · 지적인지)은 엔진(모델)이 한다 — 여기서는 지시문 · 도구 결과 · 알림 · 화면 신호의 꼴만 본다."""
import asyncio
import json

from voicefront.board import Board
from voicefront.front import VoiceRuntime
from voicefront.history import ConversationLog, ConversationStore
from voicefront.inbox import VoiceInbox
from voicefront.prompts import BACKEND_INSTRUCTIONS, CORRECTION_STYLE, FRONT_INSTRUCTIONS, notice_text
from voicefront.sayq import make_item
from voicefront.tools import ASK_SAY, TOOL_SPECS, FactoryTools, Session

SCRIPT = {"구글 시트 URL 좀 알려 줘.": {"call": "ask_orchestrator", "args": {"question": "구글 시트 주소가 무엇인가요?", "heard": "$heard"}}}


# ---- 지시문 · 도구 설명 -----------------------------------------------------------------------------------
def test_instructions_ask_at_once_without_cannot_or_receipt():
    # 장부에 없는 사실 → 그 차례에 곧바로 ask_orchestrator, 「볼 수 없다」 · 대안 · 「기준부터」 · 되묻기 없음
    assert "모르는 사실은 곧바로 작업 채팅에 묻는다" in FRONT_INSTRUCTIONS and "그 차례 안에서 곧바로" in FRONT_INSTRUCTIONS
    for said in ("「여기서는 볼 수 없어요」", "대안 제시", "기준부터", "「물어볼까요?」"):
        assert said in FRONT_INSTRUCTIONS
    # 「접수」는 맡기기만 — 질문 · 그 답 알림에는 쓰지 않음
    assert "「접수」라는 말과 접수 번호는 일을 맡길 때(delegate)만 쓴다" in FRONT_INSTRUCTIONS
    # 모른다고 말하는 것은 묻지 못했거나 답도 모를 때만 — 예전 「그건 여기서는 확인할 수 없어요」 지시는 없어짐
    assert "그건 여기서는 확인할 수 없어요" not in FRONT_INSTRUCTIONS
    desc = TOOL_SPECS["ask_orchestrator"]["description"]
    assert "그 차례에 곧바로 부른다" in desc and "「접수」 · 「맡겼어요」 · 번호를 말하지 않는다" in desc and "구글 시트" in desc
    assert "ask_orchestrator" in BACKEND_INSTRUCTIONS and "「접수」 · 번호를 쓰지 않는다" in BACKEND_INSTRUCTIONS
    # (12-20 실제 엔진 A4) 장부 도구를 먼저 불러 모자랐어도 넘기는 차례에는 경위(「장부에 없어서」)를 말하지 않고 say 만
    assert "넘기는 차례에는 결과의 say" in FRONT_INSTRUCTIONS and "「장부에 없어서」" in FRONT_INSTRUCTIONS
    assert "경위를 말하지 않는다" in desc
    assert "이 결과를 말하지 말고" in TOOL_SPECS["running_agents"]["description"]


def test_instructions_on_corrections_no_excuse():
    assert CORRECTION_STYLE in FRONT_INSTRUCTIONS
    assert "한 문장으로 받아들이고 곧바로 그대로 한다" in CORRECTION_STYLE and "「다만 …」" in CORRECTION_STYLE
    assert "변명을 붙이지 않는다" in BACKEND_INSTRUCTIONS


def test_concise_exception_uses_the_new_ask_say():
    # 앞말 금지(concise-replies)의 예외 목록 — 질문 넘김 말은 결과다(「접수」 · 번호 없이)
    assert "ask_orchestrator 결과의 say(「작업 채팅에 물어볼게요 …」 — 「접수」 · 번호 없이)" in FRONT_INSTRUCTIONS
    assert ASK_SAY == "작업 채팅에 물어볼게요. 답이 오면 바로 띄울게요." and "접수" not in ASK_SAY


# ---- 질문 번호 · 알림 머리 ---------------------------------------------------------------------------------
def test_inbox_tells_question_numbers_from_receipts(tmp_path, now):
    inbox = VoiceInbox(tmp_path / "voice-inbox.jsonl", now=now)
    q, _ = inbox.append(who="me", text="시트 주소?", heard="시트 주소?", nonce="q:1", kind="question")
    d, _ = inbox.append(who="me", text="README 에 적기", heard="적어 줘", nonce="rb-1")
    raw, _ = inbox.append(who="me", text="[글 그대로] 적어 줘", heard="적어 줘", nonce="s1", kind="question", extra={"raw": True})
    assert inbox.is_question(q["id"]) and not inbox.is_question(d["id"])
    assert not inbox.is_question(raw["id"])  # 음성 입력의 원문 그대로 줄은 일일 수도 있어 질문 번호로 보지 않음
    assert inbox.find("V-0000-00") is None and VoiceInbox(tmp_path / "없음.jsonl").find(q["id"]) is None


def test_notice_header_for_question_answer_has_no_receipt():
    assert notice_text("주소는 화면에 띄웠어요", "V-1220-11", asked=True).startswith("[오케스트레이터 알림 · 물어본 것의 답] 주소는")
    assert "접수" not in notice_text("x", "V-1220-11", asked=True) and "V-1220-11" not in notice_text("x", "V-1220-11", asked=True)
    assert notice_text("x", "V-1220-12").startswith("[오케스트레이터 알림 · 접수 V-1220-12]")  # 맡긴 일의 소식은 그대로


# ---- 세션(fake 엔진 · 실제 Pipecat 파이프라인) ---------------------------------------------------------------
async def started(cfg, **kw):
    rt = VoiceRuntime(cfg, "me@example.invalid", **kw)
    sent = []
    rt.rtvi_on = True

    async def capture(data):
        rt.history.record(data)
        sent.append(data)

    rt.emit = capture
    rt.start()
    for _ in range(50):
        if rt.alive:
            break
        await asyncio.sleep(0.02)
    await asyncio.sleep(0.2)
    await rt.kickoff()
    return rt, sent


async def wait_for(cond, timeout=8.0):
    t = 0.0
    while not cond() and t < timeout:
        await asyncio.sleep(0.05)
        t += 0.05
    return cond()


async def test_question_chip_and_answer_card_without_receipt(cfg, tmp_path):
    p = tmp_path / "script.json"
    p.write_text(json.dumps(SCRIPT, ensure_ascii=False))
    cfg.fake_script = p
    store = ConversationStore(tmp_path / "conv", hours=12)
    rt, sent = await started(cfg, history=ConversationLog(store, "me@example.invalid"))
    try:
        await rt.user_says("구글 시트 URL 좀 알려 줘.")
        assert await wait_for(lambda: rt.bot_lines and "물어볼게요" in rt.bot_lines[-1]["text"])
        assert rt.bot_lines[-1]["text"] == ASK_SAY
        [line] = [json.loads(x) for x in cfg.voice_inbox.read_text().splitlines()]
        assert line["kind"] == "question"
        # 화면에는 번호만 작은 칩(「접수」 칩이 아님 — type receipt 가 아니라 asked)
        assert await wait_for(lambda: any(m.get("type") == "asked" for m in sent))
        assert [m for m in sent if m.get("type") == "asked"] == [{"type": "asked", "id": line["id"], "want": "answer"}]
        assert not any(m.get("type") == "receipt" for m in sent)
        # 오케스트레이터가 그 질문 번호로 답 → 알림 카드에 asked 표시(화면 이름표에 「접수」 없음)
        await rt.dispatcher.submit({"id": "S-1", "text": "CS 관리 시트 주소는 화면에 정리해 뒀어요.", "ref": line["id"],
                                    "urgent": False, "md": "| 시트 | 주소 |\n|---|---|\n| CS | https://example.invalid/sheet |"})
        assert await wait_for(lambda: any(m.get("type") == "notice" for m in sent))
        [notice] = [m for m in sent if m.get("type") == "notice"]
        assert notice["asked"] is True and notice["ref"] == line["id"]
    finally:
        await rt.stop()
    kept = [it["type"] for it in store.load("me@example.invalid")]
    assert "asked" in kept and "receipt" not in kept  # 새로 고쳐도 같은 칩 · 같은 카드로 다시 그림
    [n] = [it for it in store.load("me@example.invalid") if it["type"] == "notice"]
    assert n["asked"] is True


async def test_pending_answer_to_a_question_opens_without_receipt(cfg, now):
    inbox = VoiceInbox(cfg.voice_inbox, now=now)
    q, _ = inbox.append(who="me", text="시트 주소?", heard="시트 주소?", nonce="q:1", kind="question")
    d, _ = inbox.append(who="me", text="README 에 적기", heard="적어 줘", nonce="rb-1")
    rt, _ = await started(cfg, pending=[make_item("", ref=q["id"], md="| a | b |\n|---|---|\n| 1 | 2 |\n")])
    try:
        assert await wait_for(lambda: rt.bot_lines)
        assert rt.bot_lines[0]["text"] == "(물어본 것의 답) 화면에 정리해 뒀어요."
    finally:
        await rt.stop()
    rt, _ = await started(cfg, pending=[make_item("README 에 적었어요", ref=d["id"])])
    try:
        assert await wait_for(lambda: rt.bot_lines)
        assert rt.bot_lines[0]["text"] == f"(접수 {d['id']}) README 에 적었어요"  # 맡긴 일의 소식은 그대로 「접수」
    finally:
        await rt.stop()


async def test_answer_to_a_question_from_an_earlier_session(cfg, now):
    """앞 연결에서 물은 질문의 답 — 이 세션은 그 번호를 모른다(캐시 없음) · voice-inbox 줄의 kind 로 안다(맥락 손잡이를 거쳐도)."""
    q, _ = VoiceInbox(cfg.voice_inbox, now=now).append(who="me", text="시트 주소?", heard="시트 주소?", nonce="q:1", kind="question")
    rt, sent = await started(cfg)
    try:
        injected = []
        real = rt.engine.inject

        async def spy(worker, text):
            injected.append(text)
            await real(worker, text)

        rt.engine.inject = spy
        await rt.dispatcher.submit({"id": "S-2", "text": "주소는 화면에 정리해 뒀어요.", "ref": q["id"], "urgent": False})
        assert await wait_for(lambda: any(m.get("type") == "notice" for m in sent))
        [notice] = [m for m in sent if m.get("type") == "notice"]
        assert notice["asked"] is True and injected and "접수" not in injected[0] and q["id"] not in injected[0]
    finally:
        await rt.stop()


def test_failed_ask_says_it_could_not_and_has_no_ref(state, tmp_path, now):
    (tmp_path / "막힌 자리").write_text("파일이라 그 아래 폴더를 못 만듦")
    t = FactoryTools(Board(state, now=now), VoiceInbox(tmp_path / "막힌 자리" / "voice-inbox.jsonl", now=now), Session("me"))
    r = t.ask_orchestrator("시트 주소?")
    assert r["ok"] is False and r["ref"] is None and "넘기지 못했어요" in r["say"]  # 이때만 「못 했다」고 말한다
