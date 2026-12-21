"""(v1.23) 영업 연결 · 시트 「연결」 탭 — 영업 비서(sales-assistant)의 고객 · 영업기회 · 이슈 ID 와 change 를 잇는 거울.

연결의 원천은 git 의 proposal.md 한 줄(`- 고객: CU-0007 · 영업기회: OP-0031 · 이슈: IS-0123`, new-change.sh --link)이다.
이 탭은 그 줄을 모아 비춘 것이고 수집기만 쓴다(보호) — 시트가 다 지워져도 change 폴더에서 다시 만들어진다. 영업 쪽 폴러가 이 탭을 읽어
`[반영]` 줄을 쓴다(읽기만 — 영업 비서가 공장 시트를 고치지 않는다).

고객 이름 · 연락처는 어디에도 없다(ID 만). 단계 낱말은 수집기가 계산한 단계 그대로다.
반영 = 단계가 「종료」(Accept → 병합 · archive · 운영 반영이 끝남). 「버림」은 따로 보인다. 글의 뜻은 읽지 않는다.
"""
from . import textutil

TAB = "연결"
HEADER = ["이슈 ID", "고객 ID", "영업기회 ID", "key", "제목", "단계", "상태", "반영 시각", "영상", "바뀐 때"]
STATE_OPEN, STATE_DONE, STATE_DROPPED = "진행 중", "반영됨", "버림"
DONE_STAGE, DROPPED_STAGE = "종료", "버림"


def state_of(stage):
    """단계 → 연결 상태. 종료 = 반영됨, 버림 = 버림, 그 밖은 진행 중."""
    if stage == DONE_STAGE:
        return STATE_DONE
    if stage == DROPPED_STAGE:
        return STATE_DROPPED
    return STATE_OPEN


def entries(changes):
    """연결 줄이 있는 change → [dict]. 같은 이슈의 change 가 여럿이면 줄이 여럿(이슈 → change 는 여러 개 가능)."""
    out = []
    for c in changes:
        link = c.get("link")
        if not link:
            continue
        st = state_of(c.get("stage"))
        out.append({
            "issue": link.get("issue") or "", "customer": link.get("customer") or "", "opportunity": link.get("opportunity") or "",
            "key": c["key"], "title": c.get("title") or "", "stage": c.get("stage") or "", "state": st,
            # 반영 시각: 종료면 archive 된 때(없으면 바뀐 때)
            "doneAt": (c.get("archivedAt") or c.get("updatedAt") or "") if st == STATE_DONE else "",
            "videos": [v.get("id") for v in c.get("videos") or [] if v.get("id")], "updatedAt": c.get("updatedAt") or "",
        })
    out.sort(key=lambda e: (e["updatedAt"], e["key"]), reverse=True)
    return out


def rows(changes):
    """시트 「연결」 탭의 줄들(머리글 제외)."""
    return [[e["issue"], e["customer"], e["opportunity"], e["key"], e["title"], e["stage"], e["state"], e["doneAt"],
             "\n".join(e["videos"]), e["updatedAt"]] for e in entries(changes)]


def public(changes):
    """스냅숏의 `links`."""
    return entries(changes)
