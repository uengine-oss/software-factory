"""「왜 이렇게 만들었나」 화면 시험 · 시연 녹화가 함께 쓰는 지어낸 저장소 — 끝난 change 하나(notes/save-once)와 그 까닭 기록, fake 엔진의 대본.

기록에 있는 까닭(번호를 붙인 까닭 · 세 번의 시도)과 값만 있고 까닭이 없는 것(5초)을 일부러 함께 둔다.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

KEY = "notes/save-once"
WHY, TRIES, FIVE = "저장할 때 글마다 번호를 붙인 이유가 뭐야?", "처음부터 그렇게 했어? 몇 번 만에 됐어?", "저장을 다시 보내는 간격은 왜 5초로 했어?"
WHY_SAY = "신호가 약하면 앱이 저장을 다시 보내는데, 서버가 그것을 새 글로 알아들어 같은 글이 두 개 생겼어요. 번호가 있으면 서버가 같은 글인지 알 수 있어서예요."
TRIES_SAY = ("아니요, 세 번째에 됐어요. 처음에는 저장 단추를 잠갔는데 앱이 스스로 다시 보내는 것은 막지 못했어요. "
             "다음에는 내용이 같으면 합쳤는데, 일부러 똑같이 쓴 글까지 사라졌어요. 그래서 번호로 바꿨어요.")
REMOTE_Q = "글 번호는 왜 만들었어?"  # 도구의 답을 그대로 말하는 대본 — 외부 접속의 거절을 본다
FIVE_LEAD = "설계에 5초라고 적혀 있지만, 그렇게 정한 이유는 기록에 없어요."
FIVE_ASK = "저장을 다시 보내는 간격을 왜 5초로 정했나요? 설계에는 값만 있고 이유가 없어요."

PROPOSAL = """# 저장한 글이 두 개로 늘지 않게 하기

## 왜
지하철처럼 신호가 약한 곳에서 글을 저장하면 같은 글이 두 개 생긴다는 신고가 있었다.

## 무엇을
- 한 번 쓴 글은 몇 번을 다시 보내도 하나만 남는다
"""
DESIGN = """# 설계 — 저장한 글이 두 개로 늘지 않게 하기

## 글마다 번호 붙이기
앱이 글을 만들 때 번호를 붙이고, 서버는 같은 번호의 글을 한 번만 받는다. 내용으로 같은 글인지 가리지 않는다.

## 저장 다시 보내기
서버의 대답이 없으면 앱이 저장을 다시 보낸다. 간격은 5초로 한다.
"""
T = "3f1c0a52/main"
DRAWN = [
    {"id": "d1", "kind": "요구", "text": "신호가 약한 곳에서 저장하면 같은 글이 두 개 생기지 않게 해 달라는 요구", "at": "2026-12-08T10:02:00+09:00",
     "quote": "지하철에서 저장하면 글이 두 개가 돼요", "who": "사람", "src": T + ":3"},
    {"id": "d2", "kind": "시도", "text": "저장 단추를 누르면 대답이 올 때까지 잠갔다. 앱이 대답을 못 받아 스스로 다시 보내는 것은 막지 못해 글이 여전히 두 개였다", "end": "안 됨", "after": ["d1"],
     "at": "2026-12-08T10:40:00+09:00", "quote": "단추를 잠가도 앱이 다시 보낸 것이 새 글로 들어갑니다", "who": "에이전트", "src": T + ":41"},
    {"id": "d3", "kind": "시도", "text": "내용이 같은 글이 오면 하나로 합쳤다. 일부러 똑같이 쓴 글까지 사라졌다", "end": "안 됨", "after": ["d2"], "guess": "짧은 글일수록 겹치기 쉬웠을 것이다",
     "at": "2026-12-08T11:25:00+09:00", "quote": "「우유 사기」를 두 번 적은 사람의 글이 하나 사라졌습니다", "who": "에이전트", "src": T + ":88"},
    {"id": "d4", "kind": "방향 바꿈", "text": "내용으로 가리지 않고, 앱이 글을 만들 때 번호를 붙여 서버가 같은 번호를 한 번만 받기로 했다", "after": ["d3"],
     "why": "서버는 다시 보낸 글과 새 글을 구별할 방법이 없었다", "why_quote": "서버에서는 다시 보낸 것인지 새 글인지 알 수가 없습니다", "why_src": T + ":90",
     "at": "2026-12-08T11:31:00+09:00", "quote": "내용 말고 번호로 가리겠습니다", "who": "에이전트", "src": T + ":92"},
    {"id": "d5", "kind": "시도", "text": "글 번호를 붙이고 신호를 끊었다 이으며 다시 보냈다. 글이 하나만 남았다", "end": "됨", "after": ["d4"],
     "at": "2026-12-08T13:10:00+09:00", "quote": "스무 번 다시 보내도 글은 하나입니다", "who": "에이전트", "src": T + ":130"},
]

SCRIPT = {
    REMOTE_Q: {"call": "design_why", "args": {"question": "$heard"}},
    WHY: {"call": "design_why", "args": {"question": "$heard"}, "then": {"say": WHY_SAY}},
    TRIES: {"call": "design_why", "args": {"question": "글이 두 개로 늘지 않게 하려고 무엇을 시도했고 몇 번 만에 됐어?", "change": KEY}, "then": {"say": TRIES_SAY}},
    FIVE: {"call": "design_why", "args": {"question": "$heard", "change": KEY},
           "then": {"call": "ask_orchestrator", "lead": FIVE_LEAD, "args": {"question": FIVE_ASK, "heard": "$heard", "want": "why"}}},
}


def write_recall(tmp: Path) -> Path:
    """launch 가 만든 예시 저장소 notes 에 끝난 change 와 까닭 기록을 더하고 커밋한다 → 저장소 폴더."""
    import voicefront.collector_path  # noqa: F401
    from changeboard import recall

    root = tmp / "repo" / "notes"
    d = root / "openspec/changes/archive/2026-12-08-save-once"
    d.mkdir(parents=True)
    (d / "proposal.md").write_text(PROPOSAL, encoding="utf-8")
    (d / "design.md").write_text(DESIGN, encoding="utf-8")
    recall.save(str(root), "save-once", recall.DRAWN, DRAWN)
    recall.save(str(root), "save-once", recall.META, {"at": "2026-12-08T13:30:00+09:00", "talk": {T: 130}, "kept": len(DRAWN)})
    for a in (["init", "-q", "-b", "main"], ["add", "-A"],
              ["-c", "user.name=demo", "-c", "user.email=demo@example.invalid", "commit", "-q", "-m", "저장한 글이 두 개로 늘지 않게 함(save-once)"]):
        subprocess.run(["git", "-C", str(root), *a], check=True)
    p = tmp / "repo" / "repos.json"
    cfg = json.loads(p.read_text(encoding="utf-8"))
    for r in cfg["repos"]:
        if r["short"] == "notes":
            r["recall"] = True
    p.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
    return root
