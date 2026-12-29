"""(CS) 공장 시트 「릴리즈」 탭 — 반영(Accept · archive)된 change 의 릴리즈 정보를 비춘 계산 거울.

원천은 change 폴더 record.md 에 사람이 쓴 구조 줄 둘이다(수집기는 줄 머리 표식만 읽고 뜻을 판단하지 않는다):
    - 판: <제품> <버전>            (마지막 낱말이 버전, 앞이 제품)
    - 이동 주의: <한 줄>           (여러 줄 가능 — 이 record 의 모든 판 줄에 붙는다)
이 탭은 수집기만 쓴다(보호) — 시트가 지워져도 git 에서 다시 만들어진다. CS 오케스트레이터가 읽기만 해 자기 「릴리즈거울」에 비춘다
(CS 오케스트레이터 계정에는 공장 시트 파일 보기 공유만 준다). 고객 이름 · 연락처는 없다. 판 줄이 없는 change 는 줄이 없다.
"""
TAB = "릴리즈"
HEADER = ["제품", "판", "릴리즈 날짜", "change", "요약", "이동 주의", "바뀐 때"]
DONE_STAGE = "종료"
PREFIX_VERSION, PREFIX_WARN = "- 판:", "- 이동 주의:"


def parse_release(record):
    """record.md → [{"product", "version", "notes": [..]}] (판 줄마다 하나). 판 줄이 없으면 []."""
    notes, rels = [], []
    for raw in (record or "").splitlines():
        s = raw.strip()
        if s.startswith(PREFIX_VERSION):
            parts = s[len(PREFIX_VERSION):].split()
            if len(parts) >= 2:
                rels.append({"product": " ".join(parts[:-1]), "version": parts[-1]})
        elif s.startswith(PREFIX_WARN):
            n = s[len(PREFIX_WARN):].strip()
            if n:
                notes.append(n)
    for r in rels:
        r["notes"] = list(notes)
    return rels


def entries(changes):
    out = []
    for c in changes:
        if c.get("stage") != DONE_STAGE:
            continue
        for r in c.get("release") or []:
            out.append({"product": r["product"], "version": r["version"], "date": (c.get("archivedAt") or c.get("updatedAt") or "")[:10],
                        "key": c["key"], "title": c.get("title") or "", "notes": r["notes"], "updatedAt": c.get("updatedAt") or ""})
    out.sort(key=lambda e: (e["date"], e["product"], e["version"]), reverse=True)
    return out


def rows(changes):
    return [[e["product"], e["version"], e["date"], e["key"], e["title"], "\n".join(e["notes"]), e["updatedAt"]] for e in entries(changes)]


def public(changes):
    return entries(changes)
