"""답의 출처 — 도구 결과에서 모아 그 답의 말풍선 아래 작은 글로 보인다. 소리로는 말하지 않는다.

출처는 엔진이 쓰는 글이 아니라 앞단이 실제로 부른 도구의 결과에서만 나온다. 도구를 거치지 않은 말(인사 · 「응」)에는 붙지 않는다 — 출처가 없는 답은 화면에서도 없는 것으로 보인다.
"""
from __future__ import annotations

import time

LEDGER = "change 장부"
_LABELS = {n: LEDGER for n in ("status", "list_changes", "asks", "recent_events", "running_agents", "recent_done", "search_changes", "values", "waits", "show_board")}
_LABELS.update(research_items="조사 기록", code_graph_find="코드 · 스펙 그래프", code_graph_query="코드 · 스펙 그래프", code_graph_gaps="코드 · 스펙 그래프",
               review_notes="영상 검토 장면")


def of(name: str, args: dict, result: dict) -> str:
    """도구 결과 하나의 출처. 자료를 읽지 않는 도구(되읽기 · 맡기기 · 묻기 · 화면 띄우기)와 실패한 결과는 빈 글."""
    if not result.get("ok", True):
        return ""
    if result.get("source_label"):
        return str(result["source_label"])
    if name == "change_doc":
        return "문서 · " + str((result.get("screen") or {}).get("title") or result.get("key") or "")
    if name == "change_detail":
        return f"{LEDGER} · {result.get('key') or args.get('key') or ''}".rstrip(" ·")
    return _LABELS.get(name, "")


def of_notice(ref: str) -> str:
    return f"작업 채팅의 답 {ref}" if ref else "작업 채팅의 알림"


class Sources:
    """결과가 온 때의 응답 번호보다 뒤 응답의 첫 말이 가져간다 — 도구를 부른 응답의 앞말에는 붙지 않는다."""

    def __init__(self):
        self.rows: list[tuple[float, int, str]] = []

    def found(self, labels: list[str], seq: int) -> None:
        self.rows += [(time.monotonic(), seq, x) for x in labels if x]

    def user_spoke(self, at: float | None = None) -> None:
        """새 말이 시작되면 그 앞에서 쓰이지 않은 출처는 버린다(다른 답에 붙지 않게)."""
        at = time.monotonic() if at is None else at
        self.rows = [r for r in self.rows if r[0] > at]

    def take(self, seq: int) -> list[str]:
        got = [x for _t, s, x in self.rows if s < seq]
        self.rows = [r for r in self.rows if r[1] >= seq]
        return list(dict.fromkeys(got))[:5]
