"""등급 1 넘기기 — <상태 폴더>/voice-inbox.jsonl 에 한 줄을 덧붙인다(덧붙이기만).

줄 꼴(필드 여섯 개만):
  {"at": "2026-12-17T19:40:02+09:00", "who": "<tailnet 계정 또는 access-key>", "text": "<되읽어 확인받은 지시>",
   "heard": "<받아쓴 원문>", "id": "V-1217-03", "fp": "<sha1>"}

- id 는 그날(같은 YYYY-MM-DD 줄만 셈)의 다음 번호 — 꼴은 V-MMDD-NN, 99를 넘으면 세 자리. 파일 잠금(flock) 안에서 읽고 쓰므로 둘이 동시에 넘겨도 번호가 겹치지 않는다.
- fp 는 (누가 · 글 · 받아쓴 원문 · 되읽기 표) 지문. 같은 되읽기로 두 번 부르면 새 줄 없이 앞 접수를 돌려준다.
- (12-27 voice-front-grounded-and-verbatim) 덧붙는 칸 — said [{at, text}](그 요청을 이룬 사람 말 전부, 앞단의 기록에서 시각순) ·
  saidCut {turns, chars}(길어서 앞에서 뺀 것) · screen(그때 화면의 change · 문서 · 절 · 그림) · added(AI CTO 가 덧붙인 해석 — 사람 말 아님) ·
  confirm(되읽기 뒤 확인 답) · prev(바로 앞에 넘긴 번호). heard 는 said 를 이은 글이다. 종류 discussion · discussion-removed 는 논의 기록(discussions.py).
- 「접수」는 맡기기 줄의 말이다. ask_orchestrator 의 질문 줄(kind=question)도 같은 번호 꼴이지만 질문 번호라 부르고,
  앞단은 그 번호를 「접수」라고 말하지 않는다(12-20 ask-orchestrator-when-unknown — is_question).
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
from datetime import datetime
from pathlib import Path

FIELDS = ("at", "who", "text", "heard", "id", "fp")


def fingerprint(who: str, text: str, heard: str, nonce: str) -> str:
    return hashlib.sha1("\n".join([who, text, heard, nonce]).encode("utf-8")).hexdigest()


class VoiceInbox:
    def __init__(self, path: Path, now=None):
        self.path = Path(path)
        self._now = now or (lambda: datetime.now().astimezone())

    def append(self, *, who: str, text: str, heard: str, nonce: str, kind: str = "", want: str = "",
               extra: dict | None = None, fp_heard: str | None = None) -> tuple[dict, bool]:
        """한 줄을 덧붙이고 (줄, 새로 썼는지)를 돌려준다.
        extra: 덧붙일 칸(12-19 영상 검토 — {"review": {bundle, change, video, label, moments: [...]}}). 필드 여섯 개 · kind · want 는 덮지 않는다.
        fp_heard: 지문에 쓸 heard(12-27) — heard 를 앞단의 기록으로 채우면 다시 부를 때 글이 늘 수 있어, 엔진이 준 값으로 지문을 만든다."""
        text = " ".join((text or "").split())
        heard = " ".join((heard or "").split())
        if not text:
            raise ValueError("넘길 글이 비었습니다")
        fp = fingerprint(who, text, heard if fp_heard is None else " ".join(fp_heard.split()), nonce + (f"|{kind}" if kind else ""))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # 받아쓴 글 · 계정이 든 파일 — inbox.jsonl(수집기)처럼 0600 으로 만든다.
        fd = os.open(self.path, os.O_RDWR | os.O_APPEND | os.O_CREAT, 0o600)
        with os.fdopen(fd, "a+", encoding="utf-8") as f:
            fcntl.flock(f.fileno(), fcntl.LOCK_EX)
            try:
                f.seek(0)
                existing = []
                for line in f:
                    try:
                        d = json.loads(line)
                    except ValueError:
                        continue
                    if isinstance(d, dict):
                        existing.append(d)
                for d in existing:
                    if d.get("fp") == fp:
                        return d, False
                now = self._now()
                day = now.strftime("%m%d")
                prefix = f"V-{day}-"
                nums = []
                for d in existing:
                    vid = str(d.get("id") or "")
                    # 해가 바뀌어 같은 MMDD 가 와도 이어 쓰지 않게, 같은 날짜(YYYY-MM-DD)의 줄만 센다.
                    if vid.startswith(prefix) and str(d.get("at") or "")[:10] == now.strftime("%Y-%m-%d"):
                        try:
                            nums.append(int(vid[len(prefix):]))
                        except ValueError:
                            pass
                vid = f"{prefix}{(max(nums) if nums else 0) + 1:02d}"
                row = {"at": now.isoformat(timespec="seconds"), "who": who, "text": text, "heard": heard, "id": vid, "fp": fp}
                if kind:  # (12-19) 「오케스트레이터에게 묻기」 줄은 kind=question — 맡기기 줄은 필드 여섯 개 그대로
                    row["kind"] = kind
                if want:  # (12-19 V-1219-08) 새 그림 그리기 질문은 want=diagram — 답은 say --md --steps
                    row["want"] = want
                for k, v in (extra or {}).items():  # (12-19 영상 검토) review 첨부
                    if k not in FIELDS and k not in ("kind", "want") and v is not None:
                        row[k] = v
                f.seek(0, 2)
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                f.flush()
                return row, True
            finally:
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)

    def find(self, ref: str) -> dict | None:
        """번호(V-MMDD-NN)의 줄 — 같은 번호가 여럿이면(해가 바뀜) 마지막 줄. 없거나 읽지 못하면 None.
        (12-20 ask-orchestrator-when-unknown) 오케스트레이터 알림의 --ref 가 질문 줄인지 맡기기 줄인지 앞단이 알려고 읽는다."""
        ref = (ref or "").strip()
        if not ref:
            return None
        try:
            with open(self.path, encoding="utf-8") as f:
                fcntl.flock(f.fileno(), fcntl.LOCK_SH)
                try:
                    lines = f.readlines()
                finally:
                    fcntl.flock(f.fileno(), fcntl.LOCK_UN)
        except OSError:
            return None
        hit = None
        for line in lines:
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if isinstance(d, dict) and d.get("id") == ref:
                hit = d
        return hit

    def is_question(self, ref: str) -> bool:
        """AI CTO 가 ask_orchestrator 로 넘긴 질문 줄인가(kind=question · 음성 입력의 원문 그대로 줄(raw)은 아님 — 그 줄은
        일 맡기기일 수도 있어 오케스트레이터가 나눈다)."""
        d = self.find(ref)
        return bool(d and d.get("kind") == "question" and (not d.get("raw") or d.get("attachments")))

    def is_hushed(self, ref: str) -> bool:
        """고객 비공개 장면을 보며 물은 줄인가 — 물음도 답도 밖의 엔진에 넣지 않는다."""
        return bool(ref) and (self.find(ref) or {}).get("hush") is True

    def is_why(self, ref: str) -> bool:
        """기록에 없는 까닭을 물은 줄인가(want=why) — 답에 근거 자리가 있어야 하는 질문."""
        return (self.find(ref) or {}).get("want") == "why"
