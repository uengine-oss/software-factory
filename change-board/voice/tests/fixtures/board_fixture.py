"""보드 보기 시험용 장부 — 합성 장부(fixtures/state) 사본에 지어낸 change · 처리 현황(throughput) · 요청(requests)을 더한다.

진짜 <상태 폴더> 는 읽지도 쓰지도 않는다. 이름 · 제목은 모두 지어낸 것이다.
처리 현황은 사건 줄(events)을 먼저 만들고 기간 칸(periods)을 그 사건으로 센다 — 저장소 · 유형으로 다시 세도 맞게(대시보드 · boardview 와 같은 셈).
"""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

KINDS = ("구현 끝", "재검수", "검수", "버림", "홍보 게시", "홍보 안 함")
TYPES = ("기능 추가", "개선", "결함 수정", "운영", "문서 · 영상", "조사")


def _c(key, stage, title, *, type_="기능 추가", upd="2026-12-17T10:00:00+09:00", pr=None, tasks=None, videos=0, hold=None,
       rejections=None, rework=0):
    repo, name = key.split("/", 1)
    return {"key": key, "repo": None, "repoShort": repo, "name": name, "title": title, "stage": stage, "type": type_,
            "createdAt": "2026-12-15T09:00:00+09:00", "updatedAt": upd, "request": f"> {title}\n\n- 받은 때: 2026-12-15 09:00 · 받은 곳: 채팅",
            "where": {"worktree": f"/tmp/wt/{name}", "branch": f"feat/{name}", "dirty": 0, "dirtyAll": 0, "ahead": 1},
            "pr": pr, "docs": {"proposal": True, "design": True, "specs": [], "tasks": tasks, "record": True},
            "videos": [{"id": f"v{name[:4]}{i}", "label": ("데모", "설명")[i % 2]} for i in range(videos)],
            "hold": hold, "rejections": rejections or {}, "approvals": {"proposal": {"at": "2026-12-15", "group": "PO"}},
            "requester": "채팅", "rework": rework}


EXTRA = [
    _c("notes/mail-reply-draft", "구현 중", "메일 답장 초안을 대화방에서 바로 고치기", upd="2026-12-17T18:40:00+09:00",
       pr={"number": 412, "url": "https://example.invalid/pr/412", "state": "OPEN", "draft": True, "mergeable": "MERGEABLE", "ci": "PENDING"},
       tasks=[3, 8]),
    _c("notes/folder-share-badge", "구현 중", "공유 폴더에 새 파일 표시(배지)", type_="개선", upd="2026-12-17T16:05:00+09:00", tasks=[5, 6]),
    _c("notes/onboarding-tour", "구현 중", "처음 쓰는 사람 둘러보기 안내", type_="개선", upd="2026-12-16T11:00:00+09:00", tasks=[1, 7],
       hold={"at": "2026-12-16T11:00:00+09:00"}),
    _c("shop/approval-reject-reason", "구현 중", "결재 반려 까닭을 꼭 적게", type_="결함 수정", upd="2026-12-17T09:30:00+09:00", tasks=[2, 4],
       rejections={"spec": {"at": "2026-12-17T09:00:00+09:00", "group": "비즈니스", "by": "정하윤", "reason": "예외 흐름이 빠졌어요", "fixedAt": None}}),
    _c("shop/form-autosave", "검수 대기", "입력 화면 자동 저장이 가끔 사라지는 것 고치기", type_="결함 수정", upd="2026-12-17T17:20:00+09:00",
       pr={"number": 88, "url": "https://example.invalid/pr/88", "state": "OPEN", "draft": False, "mergeable": "MERGEABLE", "ci": "SUCCESS"},
       tasks=[6, 6], videos=2),
    _c("board/stats-weekly-chart", "검수 대기", "통계 주별 막대 그림", upd="2026-12-17T15:00:00+09:00", tasks=[9, 9], videos=1, rework=1),
    _c("web/kanban-drag-fix", "병합 실패", "칸반 카드 끌어 옮기기가 멈추는 것", type_="결함 수정", upd="2026-12-17T14:10:00+09:00",
       pr={"number": 305, "url": "https://example.invalid/pr/305", "state": "OPEN", "draft": False, "mergeable": "CONFLICTING", "ci": "SUCCESS"},
       tasks=[4, 4]),
    _c("notes/calendar-sync", "병합 실패", "일정 동기화(구글 캘린더) 두 방향", upd="2026-12-17T12:00:00+09:00",
       pr={"number": 420, "url": "https://example.invalid/pr/420", "state": "OPEN", "draft": False, "mergeable": "MERGEABLE", "ci": "FAILURE"},
       tasks=[7, 9]),
    _c("erp/invoice-export", "스펙 반영 대기", "세금계산서 내보내기(엑셀)", upd="2026-12-16T19:00:00+09:00",
       pr={"number": 12, "url": "https://example.invalid/pr/12", "state": "MERGED", "draft": False, "mergeable": "UNKNOWN", "ci": "SUCCESS"},
       tasks=[5, 5]),
    _c("notes/push-quiet-hours", "접수", "밤에는 알림을 조용히", upd="2026-12-17T19:10:00+09:00"),
    _c("notes/old-search", "종료", "찾기 결과 정렬", type_="개선", upd="2026-12-14T10:00:00+09:00"),
    _c("shop/old-print", "종료", "인쇄 여백 고치기", type_="결함 수정", upd="2026-12-15T10:00:00+09:00"),
]


def _throughput(today: date) -> dict:
    """사건 줄(최근 8주) → 일별 14칸 · 주별 8칸. 날마다 조금씩 다르게(지어낸 수)."""
    repos = ("notes", "shop", "board", "web")
    events = []
    for back in range(0, 56):
        d = today - timedelta(days=back)
        if d.weekday() == 6:  # 일요일은 쉼
            continue
        n_impl = (back * 7 + 3) % 5 + (2 if back < 7 else 0)
        n_rev = (back * 5 + 1) % 4 + (1 if back < 7 else 0)
        for kind, n in (("구현 끝", n_impl), ("검수", n_rev), ("재검수", back % 3 == 0 and 1 or 0), ("버림", back % 9 == 4 and 1 or 0),
                        ("홍보 게시", back % 6 == 2 and 1 or 0), ("홍보 안 함", back % 5 == 1 and 1 or 0)):
            for i in range(n):
                repo = repos[(back + i) % len(repos)]
                key = f"{repo}/w{back:02d}-{'abcdef'[KINDS.index(kind)]}{i}"  # change 이름 꼴(영문) — 대시보드가 다른 꼴은 읽지 않는다
                typ = TYPES[(back + i) % 3] if kind == "검수" else None
                monday = d - timedelta(days=d.weekday())
                events.append({"at": f"{d.isoformat()}T1{i % 9}:00:00+09:00", "day": d.isoformat(), "week": monday.isoformat(),
                               "kind": kind, "key": key, "repoShort": repo, "type": typ})
    periods = []
    for back in range(14):
        d = today - timedelta(days=back)
        mine = [e for e in events if e["day"] == d.isoformat()]
        periods.append(_period("일", d, d, f"{d:%m-%d}({'월화수목금토일'[d.weekday()]})", mine, "재검수 모름" if back >= 12 else ""))
    monday = today - timedelta(days=today.weekday())
    for back in range(8):
        m = monday - timedelta(days=7 * back)
        mine = [e for e in events if e["week"] == m.isoformat()]
        periods.append(_period("주", m, m + timedelta(days=6), f"{m:%m-%d} ~ {m + timedelta(days=6):%m-%d}", mine, "일부" if back >= 6 else ""))
    return {"tz": "+09:00", "weekStart": "월", "days": 14, "weeks": 8, "today": today.isoformat(),
            "since": {"board": "2026-11-01T09:00:00+09:00", "history": "2026-12-05T09:00:00+09:00"}, "periods": periods, "events": events}


def _period(unit, start, end, label, mine, cover):
    counts = {k: sum(1 for e in mine if e["kind"] == k) for k in KINDS}
    if cover in ("재검수 모름", "일부"):
        counts["재검수"] = None
    types = {t: sum(1 for e in mine if e["kind"] == "검수" and e["type"] == t) for t in TYPES}
    types["유형 없음"] = sum(1 for e in mine if e["kind"] == "검수" and not e["type"])
    return {"unit": unit, "label": label, "from": start.isoformat(), "to": end.isoformat(), "cover": cover, "coverText": cover,
            "counts": counts, "types": types, "n": len(mine)}


REQUESTS = [
    {"번호": "V-1217-04", "받은 때": "2026-12-17T19:05:00+09:00", "받은 곳": "음성 · V-1217-04", "요청자": "PO",
     "요청": "밤 열 시부터 아침 일곱 시까지는 알림을 조용히 해 줘", "change": "notes/push-quiet-hours", "결과": "change 만듦 — notes/push-quiet-hours"},
    {"번호": "C-1217-02", "받은 때": "2026-12-17T15:40:00+09:00", "받은 곳": "채팅", "요청자": "PO",
     "요청": "메일 답장 초안을 대화방에서 바로 고칠 수 있게", "change": "notes/mail-reply-draft", "결과": "change 만듦 — notes/mail-reply-draft"},
    {"번호": "", "받은 때": "2026-12-17T11:20:00+09:00", "받은 곳": "대시보드", "요청자": "윤가람",
     "요청": "입력 화면 자동 저장이 가끔 사라져요. 결재 반려 까닭도 꼭 적게 해 주세요.", "change": "shop/form-autosave\nshop/approval-reject-reason",
     "결과": "change 만듦 — shop/form-autosave · shop/approval-reject-reason"},
    {"번호": "V-1216-02", "받은 때": "2026-12-16T18:30:00+09:00", "받은 곳": "음성 · V-1216-02", "요청자": "PO",
     "요청": "통계에 주별 막대 그림을 넣어 줘", "change": "board/stats-weekly-chart", "결과": "change 만듦 — board/stats-weekly-chart"},
    {"번호": "", "받은 때": "2026-12-16T10:00:00+09:00", "받은 곳": "대시보드", "요청자": "정하윤",
     "요청": "칸반에서 카드를 끌어 옮기다 멈춰요", "change": "web/kanban-drag-fix", "결과": "change 만듦 — web/kanban-drag-fix"},
    {"번호": "R-1215-01", "받은 때": "2026-12-15T09:10:00+09:00", "받은 곳": "조사 · R-1215-01", "요청자": "",
     "요청": "일정 동기화를 두 방향으로(조사 채택)", "change": "notes/calendar-sync", "결과": "change 만듦 — notes/calendar-sync"},
]


def augment(state: Path, today: str = "2026-12-17") -> Path:
    """state(합성 장부 사본)의 snapshot.json 에 보드 보기 시험 자료를 더한다(그 폴더만 바꿈)."""
    p = Path(state) / "snapshot.json"
    snap = json.loads(p.read_text(encoding="utf-8"))
    have = {c["key"] for c in snap["changes"]}
    snap["changes"] += [c for c in EXTRA if c["key"] not in have]
    snap["throughput"] = _throughput(date.fromisoformat(today))
    snap["requests"] = REQUESTS
    p.write_text(json.dumps(snap, ensure_ascii=False, indent=1), encoding="utf-8")
    return state


DESIGN_MD = """# 설계 — 입력 화면 자동 저장

## 구조

```mermaid
flowchart LR
  FORM["입력 화면"] -->|2초마다| DRAFT["임시 저장"]
  DRAFT --> SRV["서버 저장"]
  SRV -->|실패| RETRY["다시 시도"]
  RETRY --> SRV
```

- 저장이 실패하면 화면 위쪽에 「저장 못 함 — 다시 시도 중」을 보인다.
"""


def write_docs_repo(root: Path) -> Path:
    """지어낸 저장소 shop — form-autosave change 의 문서(proposal · design · record)."""
    ch = Path(root) / "shop" / "openspec" / "changes" / "form-autosave"
    ch.mkdir(parents=True, exist_ok=True)
    (ch / "proposal.md").write_text("# 입력 화면 자동 저장이 가끔 사라지는 것 고치기\n\n## 요청\n\n> 입력 화면 자동 저장이 가끔 사라져요.\n\n## Why\n- 결재 양식을 쓰다 잃어버림.\n",
                                    encoding="utf-8")
    (ch / "design.md").write_text(DESIGN_MD, encoding="utf-8")
    (ch / "record.md").write_text("# 기록 — form-autosave\n\n- 12-17 14:00 자동 저장 다시 시도 넣음\n- 12-17 16:30 화면 시험 12개 통과\n"
                                  "- 12-17 17:10 PR #88 올림\n", encoding="utf-8")
    return Path(root) / "shop"


def write_repos_with_docs(dst: Path, root: Path) -> Path:
    """fixture_repos.write_repos + 지어낸 저장소 shop(문서 있음)."""
    from fixtures.fixture_repos import write_repos

    write_repos(dst)
    data = json.loads(dst.read_text(encoding="utf-8"))
    data["repos"].append({"short": "shop", "repo": None, "paths": [str(write_docs_repo(root))]})
    dst.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return dst
