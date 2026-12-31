"""새 구글 시트 「change 보드」 — 탭 모양(CONTRACT v1.1) · 바뀐 행만 쓰기 · 보호 · 자격 증명.

시트는 수집기만 쓴다 — (v1.3) 「역할」 탭만 예외: 시트 주인이 손으로 고치고, 수집기는 처음 한 번 채운 뒤 읽기만 한다.
(v1.3) sheet.json `"domain_edit": true`(기본 꺼짐)이면 회사 도메인 전체에 편집을 열되, 먼저 보호를 맞춘다 — 「받은 사건」만 주인 +
「역할」 탭 사람, 나머지 탭은 주인만. 보호가 맞춰진 뒤에만 도메인 권한을 writer 로(못 맞추면 넓히지 않음). 끄면 reader 로 되돌린다.
자격 증명: CONFIG_DIR/token.json(collector/auth.py 가 만든다). CHANGEBOARD_SOURCE_CRED_DIR 로 다른 도구의 토큰을 원본으로
주면 그 원본은 읽기만 하고, 갱신된 토큰은 CONFIG_DIR/token.json 사본에만 쓴다.
"""
import hashlib
import json
import os
import shutil
import time
import urllib.error
import urllib.parse
import urllib.request

from . import config, deployplan, people, queues, roles, textutil, VERSION, CONTRACT_VERSION
from . import scout   # (v1.14) 조사
from . import reqledger   # (v1.20) 요청 장부
from . import links   # (v1.23) 영업 연결
from . import releases   # (CS) 릴리즈 탭
from . import throughput   # (v1.21) 처리 현황
from . import progress   # (v1.26) 작업 진행
from . import atlas   # (v1.29) 아키텍처 현황
from . import returns   # 피드백으로 구현 중에 돌아감
from . import waits   # (v1.30) 기다림
from . import values   # (v1.32) 비즈니스 가치
from . import effort   # (v1.43) 예상 시간
from . import constitution, impactlevel, preflight, prior   # (v1.35) 컨스티튜션 · 구현 전 확인 · (v1.36) 기존 설계 · (v1.38) 영향 수준
from . import prompts   # (v1.39) 프롬프트
from . import results   # 검수 결과물
from . import journal   # 저널의 소식
from . import opinions   # (v1.47) 저널의 반응 · 의견
from .core import STAGES

TAB_CHANGES, TAB_DOCS, TAB_EVENTS, TAB_INFO = "변경", "문서", "받은 사건", "정보"
TAB_SALES_EVENTS = "영업 받은 사건"   # (v1.23) 영업 담당 · 영업 에이전트가 덧붙이는 탭 — 수집기는 영업 권한(propose · feedback)으로만 처리
TAB_ROLES = roles.TAB_ROLES     # (v1.3) 사람이 고치는 탭 — 수집기는 처음 한 번 채운 뒤 읽기만
TAB_ASKS, TAB_QA = "승인 요청", "질문"   # (v1.8) asks.json · qa.json 을 비춤(사람이 고치는 칸 없음 — 답은 받은 사건으로만)
# (v1.13) 사람 · 유형 · 재작업 · 영상 통계(change 마다 — 보드에서 빠진 것도 365일) · 역할별 검수자 평가(수집기만 씀)
TAB_STATS, TAB_REVIEWERS = "통계", "검수자 평가"
TAB_SCOUT = scout.TAB                   # (v1.14) scout.json 을 비춤(고르기는 받은 사건으로만)
HEADERS = {
    TAB_CHANGES: ["key", "저장소", "이름", "제목", "단계", "만든 때", "바뀐 때", "작업 트리", "브랜치", "미커밋",
                  "안 올린 커밋", "PR", "PR 상태", "CI", "문서", "진행", "영상", "요청",
                  "미커밋(작업 트리 전체)", "archive 된 때",
                  "PR head", "보류", "사건 진행", "archive 폴더",   # v1.2 뒤에 덧붙임
                  "계획 검토", "승인",                               # v1.3 뒤에 덧붙임
                  "거절",                                            # v1.5 뒤에 덧붙임
                  "반영",                                            # v1.6 뒤에 덧붙임
                  "연구",                                            # v1.8 뒤에 덧붙임
                  "정리",                                            # v1.8.1 뒤에 덧붙임
                  "영상 만들기",                                     # v1.10 뒤에 덧붙임
                  "유형", "요청자", "재작업",                         # v1.13 뒤에 덧붙임(「유형」은 시트 주인이 고를 수 있음)
                  "작업 진행",                                       # v1.26 뒤에 덧붙임(진행 훅 — progress.progress_text)
                  "기다림",                                          # v1.30 뒤에 덧붙임(waits.cell)
                  preflight.COL,                                     # v1.35 뒤에 덧붙임(preflight.cell)
                  prior.COL,                                         # v1.36 뒤에 덧붙임(prior.cell)
                  impactlevel.COL],                                  # v1.38 뒤에 덧붙임(impactlevel.cell)
    TAB_DOCS: ["key", "문서", "본문"],
    TAB_EVENTS: ["시각", "누가", "key", "종류", "글", "처리 시각", "처리 결과"],
    TAB_SALES_EVENTS: ["시각", "누가", "key", "종류", "글", "처리 시각", "처리 결과"],
    TAB_INFO: ["항목", "값"],
    TAB_ROLES: roles.HEADER,
    TAB_ASKS: queues.ASK_HEADER,
    TAB_QA: queues.QA_HEADER,
    TAB_STATS: people.STATS_HEADER,
    TAB_REVIEWERS: people.REVIEWER_HEADER,
}
TABS = [TAB_CHANGES, TAB_DOCS, TAB_EVENTS, TAB_SALES_EVENTS, TAB_INFO, TAB_ROLES, TAB_ASKS, TAB_QA, TAB_STATS, TAB_REVIEWERS]
HEADERS[TAB_CHANGES].append(prompts.COL)                 # v1.39 뒤에 덧붙임(prompts.cell) — change_row 도 같은 차례
HEADERS[TAB_CHANGES].append(results.COL)                 # (2026-12-30) 뒤에 덧붙임(results.cell) — 약속 판은 그대로, 화면은 이 열이 있는지로 안다
HEADERS[TAB_CHANGES].append(journal.COL)                 # (2026-12-30) 뒤에 덧붙임(journal.cell) — 맨 끝, 약속 판은 그대로
TYPE_COL = HEADERS[TAB_CHANGES].index("유형") + 1       # (v1.13) 「변경」 「유형」 칸 번호(사람이 고른 값을 읽는 곳)
HEADERS[TAB_SCOUT] = scout.HEADER       # (v1.14)
TABS.append(TAB_SCOUT)                  # (v1.14)
TAB_REQUESTS = reqledger.TAB            # (v1.20) 요청 장부 — 대시보드 · 채팅 · 음성 요청과 만든 change(수집기만 씀)
HEADERS[TAB_REQUESTS] = reqledger.HEADER
TABS.append(TAB_REQUESTS)
TAB_LINKS = links.TAB                   # (v1.23) 영업 연결 — 영업 이슈 ID ↔ change(수집기만 씀 · 영업 비서가 읽음)
HEADERS[TAB_LINKS] = links.HEADER
TABS.append(TAB_LINKS)
TAB_RELEASES = releases.TAB             # (CS) 릴리즈 — 반영된 change 의 판 · 이동 주의(수집기만 씀 · CS 오케스트레이터가 읽음)
HEADERS[TAB_RELEASES] = releases.HEADER
TABS.append(TAB_RELEASES)
TAB_ATLAS = atlas.TAB                   # (v1.29) 아키텍처 — 저장소마다 지도 · ERD · 스펙의 현황(자료는 만드는 작업이 「아키텍처 <약칭>」 탭에)
HEADERS[TAB_ATLAS] = atlas.HEADER
TABS.append(TAB_ATLAS)
TAB_VALUES = values.TAB                 # (v1.32) 비즈니스 가치 — change 마다 세 항목 점수 · 참여자(고치기는 받은 사건으로만)
HEADERS[TAB_VALUES] = values.HEADER
TABS.append(TAB_VALUES)
TAB_CONSTITUTION = constitution.TAB     # (v1.35) 컨스티튜션 — 저장소마다 원칙(원천은 저장소의 파일, 고치기는 change 로)
HEADERS[TAB_CONSTITUTION] = constitution.HEADER
TABS.append(TAB_CONSTITUTION)
for _tab, _head in ((effort.TAB, effort.HEADER), (effort.TAB_FIT, effort.FIT_HEADER)):   # (v1.43) 예상 시간 · 예상 식
    HEADERS[_tab] = _head
    TABS.append(_tab)
QUEUE_TABS = (TAB_ASKS, TAB_QA, TAB_SCOUT, TAB_REQUESTS, TAB_LINKS, TAB_RELEASES, TAB_ATLAS, TAB_VALUES,
              TAB_CONSTITUTION, effort.TAB, effort.TAB_FIT)   # 큐 탭 — 바뀔 때만 따로 쓴다(자체 지문 queuesHash)
# (v1.21) 처리 현황 — 일별 · 주별 숫자(수집기만 씀 · 보호). 「통계」는 change 마다 한 줄(칸이 여러 줄이라 행이 높다)이라 옆 탭에 둔다.
TAB_THROUGHPUT = "처리 현황"
HEADERS[TAB_THROUGHPUT] = throughput.HEADER
TABS.append(TAB_THROUGHPUT)
PEOPLE_TABS = (TAB_STATS, TAB_REVIEWERS, TAB_THROUGHPUT)   # people_rows 로 함께 쓰는 탭(지문 peopleHash)
HEADERS[opinions.TAB] = opinions.HEADER     # (v1.47) TABS 에는 넣지 않는다 — 켰을 때만 만든다(seats.py mirror)
PROTECT_DESC = "change 보드 수집기만 씀(사람은 고치지 않음)"
PROTECT_DESC_ROLES = "시트 주인만 고침(역할 데이터베이스)"
SCOPES = "https://www.googleapis.com/auth/drive.file https://www.googleapis.com/auth/spreadsheets"


# ---- 행 모양 --------------------------------------------------------------------------------------

def _num(v):
    return "" if v is None else v


def short_path(p):
    if not p:
        return ""
    home = config.HOME
    out = "~" + p[len(home):] if p == home or p.startswith((home + "/", home + os.sep)) else p
    return out.replace(os.sep, "/") if os.sep != "/" else out


def docs_text(d):
    parts = []
    if d.get("proposal"):
        parts.append("proposal")
    if d.get("design"):
        parts.append("design")
    if d.get("specs"):
        parts.append("specs(%s)" % ", ".join(d["specs"]))
    if d.get("tasks") is not None or d.get("tasksFile"):
        parts.append("tasks")
    if d.get("record"):
        parts.append("record")
    return " · ".join(parts)


def pr_state_text(pr):
    if not pr:
        return ""
    s = pr.get("state") or ""
    if pr.get("draft") and s == "OPEN":
        s += " · 초안"
    if pr.get("mergeable") == "CONFLICTING" and s == "OPEN":
        s += " · 충돌"
    return s


def ci_text(pr):
    """「CI」 칸: SUCCESS · FAILURE · PENDING(없으면 빈칸). (2026-12-18) 원래 깨진 검사(기준 가지에서도 실패)를 빼고 본 상태면
    뒤에 「 · main 에서도 깨진 검사 N개 건너뜀」 — 대시보드는 앞 낱말로 상태를 읽는다(뒤 글에 실패 · FAIL 낱말을 넣지 않는다)."""
    pr = pr or {}
    s = pr.get("ci") or ""
    if s and pr.get("ciSkipped"):
        s += " · %s 에서도 깨진 검사 %d개 건너뜀" % (pr.get("ciBase") or "main", len(pr["ciSkipped"]))
    return s


def change_row(c):
    return _change_row(c) + [prompts.cell(c.get("prompts")),                      # (v1.39) 프롬프트 — 수와 바뀐 수
                             results.cell(c),                                     # (2026-12-30) 결과물
                             journal.cell(c)]                                     # (2026-12-30) 저널의 소식


def _change_row(c):
    w = c.get("where") or {}
    pr = c.get("pr") or {}
    d = c.get("docs") or {}
    tasks = d.get("tasks")
    return [
        c["key"], c.get("repo") or c.get("repoShort"), c["name"], c.get("title") or "", c["stage"],
        c.get("createdAt") or "", c.get("updatedAt") or "", short_path(w.get("worktree")), w.get("branch") or "",
        _num(w.get("dirty")), _num(w.get("ahead")), pr.get("url") or "", pr_state_text(c.get("pr")), ci_text(pr),
        docs_text(d), ("%d/%d" % (tasks[0], tasks[1])) if tasks else "",
        "\n".join(("%s %s" % (v["id"], v["label"])).strip() for v in c.get("videos") or []),
        c.get("request") or "", _num(w.get("dirtyAll")), c.get("archivedAt") or "",
        pr.get("head") or "", (c.get("hold") or {}).get("at") or "", returns.cell(c) or action_text(c.get("action")),
        c.get("archivePath") or "",
        "먼저" if c.get("planReview") else "", approvals_text(c.get("approvals")),
        rejections_text(c.get("rejections")),
        deployplan.deploy_text(c.get("deploy")),
        textutil.research_text(c.get("research")),
        cleanup_text(c.get("cleanup")),
        textutil.video_state_text(results.videos(c), c.get("videoReq")),
        c.get("type") or "", c.get("requester") or "", _num(c.get("rework")),     # (v1.13)
        progress.progress_text(c.get("progress")),                                # (v1.26) 작업 진행
        waits.cell(c),                                                            # (v1.30) 기다림 · 영향 알림
        preflight.cell(c.get("preflight")),                                       # (v1.35) 구현 전 확인 · 가정
        prior.cell(c.get("prior")),                                               # (v1.36) 기존 설계 — 앞선 change 와 이번 판단
        impactlevel.cell(c.get("impactLevel")),                                   # (v1.38) 영향 수준
    ]


def cleanup_text(info):
    """(v1.8.1) 「정리」 칸: 버린 change 「지움 · 보관본 14일」 · 「정리 남음(<까닭>)」(2026-12-19 전에는 「지우지 못함(…)」 — 단계는 버림,
    회차마다 다시 지워 봄), 끝난 change 「작업 트리 정리됨 · 보관본 14일」
    (보관본이 지워졌으면 「… · 보관본 지남」). 없으면 빈칸."""
    return (info or {}).get("text") or ""


def rejections_text(rej):
    """(v1.5) 「거절」 칸: 걸려 있는 거절마다 한 줄 `<문서> · <시각> · <그룹> · <이름> · [고침 <시각> · ]까닭: <까닭>`
    (proposal · spec · design 순 — 까닭은 마지막이라 안에 「 · 」가 있어도 된다)."""
    out = []
    for doc in ("proposal", "spec", "design"):
        r = (rej or {}).get(doc)
        if r:
            parts = [doc, r.get("at") or "", r.get("group") or "", r.get("by") or ""]
            if r.get("fixedAt"):
                parts.append("고침 " + r["fixedAt"])
            parts.append("까닭: " + (r.get("reason") or ""))
            out.append(" · ".join(parts))
    return "\n".join(out)


def approvals_text(approvals):
    """(v1.3) 「승인」 칸: 문서마다 한 줄 `<문서> · <시각> · <그룹> · <이름>`(proposal · spec · design 순)."""
    out = []
    for doc in ("proposal", "spec", "design"):
        a = (approvals or {}).get(doc)
        if a:
            out.append(" · ".join([doc, a.get("at") or "", a.get("group") or "", a.get("by") or ""]))
    return "\n".join(out)


def action_text(a):
    """「사건 진행」 칸: `accept: <결과>`. 피드백으로 돌아가 있는 동안에는 이 글 대신 returns.cell."""
    return ("%s: %s" % (a.get("kind") or "accept", a.get("result") or "")) if a else ""


def doc_rows_sorted(changes, docs_by_key):
    rows = []
    for key in sorted(c["key"] for c in changes):
        rows += docs_by_key.get(key) or []
    return rows


def stage_counts(changes):
    n = {}
    for c in changes:
        n[c["stage"]] = n.get(c["stage"], 0) + 1
    return " · ".join("%s %d" % (s, n[s]) for s in STAGES if n.get(s))


def repos_text(repos):
    """(v1.3) 「등록 저장소」: 켠 저장소를 repos.json 순서대로 `약칭=owner/repo`(원격 없으면 약칭만), ` · ` 로 이음."""
    return " · ".join(("%s=%s" % (r["short"], r["repo"])) if r.get("repo") else r["short"] for r in repos or [])


def info_rows(changes, host, collected_at, written_at, repos=None):
    return [
        ["마지막 수집 시각", collected_at],
        ["마지막 반영 시각", written_at or ""],
        ["수집한 맥", host],
        ["수집기 판", VERSION],
        ["change 수", len(changes)],
        ["단계별 수", stage_counts(changes)],
        ["약속 판", CONTRACT_VERSION],
        ["등록 저장소", repos_text(repos)],   # (v1.3 — 대시보드 「새 요청」의 저장소 고르기)
    ]


def _h(row):
    return hashlib.sha1(json.dumps(row, ensure_ascii=False, sort_keys=False).encode("utf-8")).hexdigest()


def _col(n):
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def _q(tab):
    return "'%s'" % tab.replace("'", "''")


# ---- 동기화 ----------------------------------------------------------------------------------------

class SheetSync:
    """바뀐 행만 쓴다. 지난번에 쓴 행의 지문은 sheet_state.json 에 둔다(시트를 다시 읽지 않음)."""

    def __init__(self, client, state, log=None, owners=None, domain_edit=False, domain=None):
        self.client = client
        self.state = state
        self.log = log or (lambda *a: None)
        self.writes = 0
        self.owners = owners or set()      # (v1.3) 「역할」 탭을 처음 채울 계정
        self.domain_edit = bool(domain_edit)            # (v1.3) sheet.json domain_edit
        self.domain = (domain or config.DOMAIN).strip().lower()

    # 시트 만들기 · 확인
    def ensure_sheet(self, sheet_info):
        sid = (sheet_info or {}).get("spreadsheetId")
        if not sid:
            sid, _ = self.client.create(config.SHEET_TITLE, TABS)
            url = "https://docs.google.com/spreadsheets/d/%s/edit" % sid
            sheet_info = {"spreadsheetId": sid, "url": url, "title": config.SHEET_TITLE, "createdAt": time.time(),
                          "contract": CONTRACT_VERSION}
            self.log("새 시트를 만듦(주소 숨김)")
            self.state.clear()
        if self.state.get("spreadsheetId") != sid:
            self.state.clear()
            self.state["spreadsheetId"] = sid
        return sheet_info

    def prepare(self, sid):
        """탭 · 머리글 · 보호 · 줄 수 확인(쓰기 전에 한 번)."""
        meta = self.client.get_meta(sid)
        sheets = {s["properties"]["title"]: s for s in meta.get("sheets", [])}
        reqs = []
        for tab in TABS:
            if tab not in sheets:
                reqs.append({"addSheet": {"properties": {"title": tab, "gridProperties": {"frozenRowCount": 1}}}})
        if reqs:
            self.client.batch_update(sid, reqs)
            meta = self.client.get_meta(sid)
            sheets = {s["properties"]["title"]: s for s in meta.get("sheets", [])}
            for tab in TABS:
                self.state.setdefault("tabs", {}).pop(tab, None)
        reqs = []
        # 만들 때 생긴 기본 탭(Sheet1 · 시트1)만 정리
        for title, s in sheets.items():
            if title in ("Sheet1", "시트1"):
                reqs.append({"deleteSheet": {"sheetId": s["properties"]["sheetId"]}})
        for tab in TABS:
            s = sheets[tab]
            sh_id = s["properties"]["sheetId"]
            if not s.get("protectedRanges"):
                reqs.append({"addProtectedRange": {"protectedRange": {
                    "range": {"sheetId": sh_id},
                    "description": PROTECT_DESC_ROLES if tab == TAB_ROLES else PROTECT_DESC,
                    "warningOnly": False}}})
            if not self.state.get("tabs", {}).get(tab, {}).get("formatted"):
                reqs.append({"updateSheetProperties": {"properties": {"sheetId": sh_id, "gridProperties": {"frozenRowCount": 1}},
                                                        "fields": "gridProperties.frozenRowCount"}})
                reqs.append({"repeatCell": {"range": {"sheetId": sh_id, "startRowIndex": 0, "endRowIndex": 1},
                                            "cell": {"userEnteredFormat": {"textFormat": {"bold": True}}},
                                            "fields": "userEnteredFormat.textFormat.bold"}})
                self.state.setdefault("tabs", {}).setdefault(tab, {})["formattedPending"] = True
        if reqs:
            self.client.batch_update(sid, reqs)
            for tab in TABS:
                t = self.state.setdefault("tabs", {}).setdefault(tab, {})
                if t.pop("formattedPending", None):
                    t["formatted"] = True
        self.seed_roles(sid, sheets[TAB_ROLES]["properties"])
        return {tab: sheets[tab]["properties"] for tab in TABS}

    def seed_roles(self, sid, props):
        """(v1.3) 「역할」 탭: 머리글 · 체크박스(C~F) · 처음 한 번 owners.json 계정마다 세 역할. 사람이 넣은 줄이 있으면
        건드리지 않는다. 한 번 한 뒤로는(sheet_state) 읽지도 않는다. (v1.23) F 열(sales)이 없는 옛 시트는 머리글 한 칸과 체크박스만 더한다."""
        t = self.state.setdefault("tabs", {}).setdefault(TAB_ROLES, {})
        if t.get("seeded"):
            if not t.get("salesCol"):
                self._ensure_sales_col(sid, props, t)
            if not t.get("csCol"):
                self._ensure_cs_col(sid, props, t)
            return
        vals = self.client.values_get(sid, "%s!A1:G" % _q(TAB_ROLES)) or []
        has_header = bool(vals and any(str(x).strip() for x in vals[0]))
        has_rows = any(any(str(x).strip() for x in r) for r in vals[1:])
        data = []
        if not has_header:
            data.append(("%s!A1:G1" % _q(TAB_ROLES), [roles.HEADER]))
        seeded = 0
        if not has_rows and self.owners:
            rows = roles.seed_rows(self.owners)
            data.append(("%s!A2:E%d" % (_q(TAB_ROLES), len(rows) + 1), rows))
            seeded = len(rows)
        self.client.batch_update(sid, [{"setDataValidation": {
            "range": {"sheetId": props["sheetId"], "startRowIndex": 1,
                      "endRowIndex": (props.get("gridProperties") or {}).get("rowCount", 1000),
                      "startColumnIndex": 2, "endColumnIndex": 7},
            "rule": {"condition": {"type": "BOOLEAN"}, "strict": True, "showCustomUi": True}}}])
        if data:
            self.client.values_batch_update(sid, data)
            self.writes += 1
        t["seeded"] = True
        t["salesCol"] = True
        t["csCol"] = True
        if seeded:
            self.log("「역할」 탭을 처음 채움: %d명 · 세 역할" % seeded)

    def _ensure_role_col(self, sid, props, col, letter):
        """(v1.23 sales · v1.24 cs) 「역할」 탭에 역할 열 머리글 · 체크박스를 더한다(사람이 넣은 줄 · 값은 건드리지 않음)."""
        vals = self.client.values_get(sid, "%s!A1:G1" % _q(TAB_ROLES)) or []
        head = list(vals[0]) if vals else []
        if len(head) <= col or not str(head[col] or "").strip():
            self.client.values_batch_update(sid, [("%s!%s1" % (_q(TAB_ROLES), letter), [[roles.HEADER[col]]])])
            self.writes += 1
        self.client.batch_update(sid, [{"setDataValidation": {
            "range": {"sheetId": props["sheetId"], "startRowIndex": 1,
                      "endRowIndex": (props.get("gridProperties") or {}).get("rowCount", 1000),
                      "startColumnIndex": col, "endColumnIndex": col + 1},
            "rule": {"condition": {"type": "BOOLEAN"}, "strict": True, "showCustomUi": True}}}])

    def _ensure_sales_col(self, sid, props, t):
        self._ensure_role_col(sid, props, roles.SALES_COL, "F")
        t["salesCol"] = True
        self.log("「역할」 탭에 sales 열(F)을 더함")

    def _ensure_cs_col(self, sid, props, t):
        self._ensure_role_col(sid, props, roles.CS_COL, "G")
        t["csCol"] = True
        self.log("「역할」 탭에 cs 열(G)을 더함")

    def domain_edit_sync(self, sid, people, now=None):
        """(v1.3) domain_edit — 켜져 있으면 차례대로(바뀐 게 있을 때만, 6시간마다 한 번은 다시 확인):
        (1) 「받은 사건」 밖의 탭(변경 · 문서 · 정보 · 역할)은 보호 편집자 = 주인만 (2) 「받은 사건」 보호 편집자 = 주인 + 「역할」 탭 사람
        (3) (1) · (2) 가 된 뒤에만 파일에 도메인 권한 writer(allowFileDiscovery 거짓). 보호를 못 맞추면 공유를 넓히지 않는다.
        꺼져 있으면: 이 수집기가 넓힌 적이 있을 때만 도메인 권한을 reader 로 되돌린다(보호는 그대로).
        people=None(역할을 못 읽음)이면 아무것도 하지 않는다. 로그에 메일 주소를 쓰지 않는다. → 이번에 무엇을 했는지 글(없으면 "")."""
        now = now or time.time()
        st = self.state.setdefault("domainEdit", {})
        if not self.domain_edit:
            if not st.get("on"):
                return ""
            try:
                self._domain_role(sid, "reader")
            except Exception as e:
                self.log("도메인 편집 끄기: 도메인 권한을 reader 로 되돌리지 못함(%s)" % str(e)[:200])
                return "실패"
            st.clear()
            self.log("도메인 편집 끔: 도메인 권한을 reader 로 되돌림(보호는 그대로)")
            return "reader"
        if people is None:
            return ""
        if not self.domain:
            if not st.get("noDomainLogged"):
                st["noDomainLogged"] = True
                self.log("도메인 편집: 켜졌지만 회사 도메인(CHANGEBOARD_DOMAIN · sheet.json domain)이 없어 공유를 넓히지 않음")
            return ""
        try:
            owner = self._owner(sid)
        except Exception as e:
            self.log("도메인 편집: 시트 주인을 알 수 없음 — 공유를 넓히지 않음(%s)" % str(e)[:200])
            return "실패"
        # (v1.23) 공장 「받은 사건」 편집자 = 주인 + 공장 안 역할(po · uiux · architect)을 가진 사람. sales 만 가진 사람은 여기에 없다.
        # 「영업 받은 사건」 편집자 = 주인 + 「역할」 탭의 모든 사람에서 (v1.24) `cs` 만 가진 사람을 뺀 이메일(sales · 공장 역할 포함)
        events_editors = sorted({owner} | {e.lower() for e, p in people.items() if any(r in roles.STAFF_ROLES for r in (p or {}).get("roles") or [])})
        sales_editors = sorted({owner} | {e.lower() for e, p in people.items() if any(r in roles.SALES_SENDER_ROLES for r in (p or {}).get("roles") or [])})
        sig = json.dumps([owner, events_editors, sales_editors, self.domain])
        if st.get("on") and st.get("sig") == sig and now - st.get("checkedAt", 0) < config.FULL_RESYNC_SEC:
            return ""
        try:
            fixed = self._protect_for_domain(sid, owner, events_editors, sales_editors)
        except Exception as e:
            self.log("도메인 편집: 보호를 맞추지 못함 — 공유를 넓히지 않음(%s)" % str(e)[:200])
            return "실패"
        try:
            widened = self._domain_role(sid, "writer")
        except Exception as e:
            self.log("도메인 편집: 도메인 권한을 writer 로 바꾸지 못함(%s)" % str(e)[:200])
            return "실패"
        st.update(on=True, sig=sig, checkedAt=now)
        if fixed or widened:
            self.log("도메인 편집: 보호 %d곳 맞춤 · 받은 사건 편집자 %d명(주인 포함) · 도메인 권한 %s" % (
                fixed, len(events_editors), "writer 로" if widened else "그대로 writer"))
        return "writer"

    def _owner(self, sid):
        """시트 파일 주인(소문자) — sheet_state 에 한 번 적어 둔다."""
        if not self.state.get("ownerEmail"):
            email = (self.client.drive_owner(sid) or "").strip().lower()
            if "@" not in email:
                raise RuntimeError("주인 계정이 비었음")
            self.state["ownerEmail"] = email
        return self.state["ownerEmail"]

    def _protect_for_domain(self, sid, owner, events_editors, sales_editors=None):
        """탭마다 보호(편집자)를 맞춘다 → 고친 곳 수. 보호가 없는 탭은 만들고, 있으면 편집자 목록만 고친다."""
        meta = self.client.get_meta(sid)
        sheets = {s["properties"]["title"]: s for s in meta.get("sheets", [])}
        reqs, fixed = [], 0
        for tab in TABS:
            s = sheets.get(tab)
            if not s:
                raise RuntimeError("탭이 없음: %s" % tab)
            want = events_editors if tab == TAB_EVENTS else (sales_editors or [owner]) if tab == TAB_SALES_EVENTS else [owner]
            editors = {"users": want, "domainUsersCanEdit": False}
            prs = s.get("protectedRanges") or []
            if not prs:
                reqs.append({"addProtectedRange": {"protectedRange": {
                    "range": {"sheetId": s["properties"]["sheetId"]},
                    "description": PROTECT_DESC_ROLES if tab == TAB_ROLES else PROTECT_DESC,
                    "warningOnly": False, "editors": editors}}})
                fixed += 1
                continue
            for pr in prs:
                ed = pr.get("editors") or {}
                have = sorted(u.lower() for u in ed.get("users") or [])
                if have != want or ed.get("domainUsersCanEdit") or pr.get("warningOnly"):
                    reqs.append({"updateProtectedRange": {"protectedRange": {
                        "protectedRangeId": pr["protectedRangeId"], "warningOnly": False, "editors": editors},
                        "fields": "warningOnly,editors"}})
                    fixed += 1
        if reqs:
            self.client.batch_update(sid, reqs)
        return fixed

    def _domain_role(self, sid, role):
        """파일의 도메인 권한을 role 로 → 바꿨는지. writer 인데 없으면 만든다(allowFileDiscovery 거짓 — 찾기에 안 나옴)."""
        perms = self.client.drive_permissions(sid) or []
        mine = [p for p in perms if p.get("type") == "domain" and (p.get("domain") or "").lower() == self.domain]
        if mine:
            changed = False
            for p in mine:
                if p.get("role") != role:
                    self.client.drive_permission_update(sid, p["id"], role)
                    changed = True
            return changed
        if role == "writer":
            self.client.drive_permission_create(sid, {"type": "domain", "role": "writer", "domain": self.domain,
                                                      "allowFileDiscovery": False})
            return True
        return False

    def sync_tab(self, sid, props, tab, rows, full=False):
        header = HEADERS[tab]
        width = len(header)
        desired = [header] + [list(r) + [""] * (width - len(r)) for r in rows]
        hashes = [_h(r) for r in desired]
        tstate = self.state.setdefault("tabs", {}).setdefault(tab, {})
        prev = [] if full else tstate.get("rows", [])
        need_rows = len(desired) + 1
        grid = props.get("gridProperties", {})
        reqs = []
        if grid.get("rowCount", 1000) < need_rows:
            reqs.append({"appendDimension": {"sheetId": props["sheetId"], "dimension": "ROWS",
                                             "length": need_rows - grid.get("rowCount", 1000) + 100}})
        if grid.get("columnCount", 26) < width:
            reqs.append({"appendDimension": {"sheetId": props["sheetId"], "dimension": "COLUMNS",
                                             "length": width - grid.get("columnCount", 26)}})
        if reqs:
            self.client.batch_update(sid, reqs)
        data, i = [], 0
        while i < len(desired):
            if i < len(prev) and prev[i] == hashes[i]:
                i += 1
                continue
            j = i
            while j < len(desired) and not (j < len(prev) and prev[j] == hashes[j]):
                j += 1
            data.append(("%s!A%d:%s%d" % (_q(tab), i + 1, _col(width), j), desired[i:j]))
            i = j
        clears = []
        if full:
            clears.append("%s!A%d:%s" % (_q(tab), len(desired) + 1, _col(max(width, 26))))
        elif len(prev) > len(desired):
            clears.append("%s!A%d:%s%d" % (_q(tab), len(desired) + 1, _col(width), len(prev)))
        if clears:
            self.client.values_batch_clear(sid, clears)
            self.writes += 1
        # 한 번에 너무 크지 않게 나눠 쓴다(요청 하나 ~5MB 아래)
        batch, size = [], 0
        for rng, vals in data:
            sz = len(json.dumps(vals, ensure_ascii=False))
            if batch and size + sz > 4_000_000:
                self.client.values_batch_update(sid, batch)
                self.writes += 1
                batch, size = [], 0
            batch.append((rng, vals))
            size += sz
        if batch:
            self.client.values_batch_update(sid, batch)
            self.writes += 1
        tstate["rows"] = hashes
        return len(data)

    def read_type_cells(self, sid):
        """(v1.13) 「변경」의 key 칸과 「유형」 칸 → [(key, 칸 글)…] — 사람이 고른 유형을 알아보려고(읽기만)."""
        col = _col(TYPE_COL)
        got = self.client.values_batch_get(sid, ["%s!A2:A" % _q(TAB_CHANGES), "%s!%s2:%s" % (_q(TAB_CHANGES), col, col)])
        keys, types = (got + [[], []])[:2]
        out = []
        for i, k in enumerate(keys):
            key = str((k or [""])[0] if k else "").strip()
            cell = types[i][0] if i < len(types) and types[i] else ""
            out.append((key, "" if cell is None else str(cell)))
        return out

    def sync(self, sheet_info, changes, docs_by_key, host, collected_at, data_hash, now=None, repos=None, queue_rows=None,
             people_rows=None):
        """→ (sheet_info, 썼는지). (v1.8) queue_rows = {"승인 요청": [줄…], "질문": [줄…]} — 바뀌었을 때만(자체 지문) 그 두 탭을 쓴다.
        (v1.13) people_rows = {"통계": [줄…], "검수자 평가": [줄…]} — 바뀌었을 때만(자체 지문 peopleHash) 그 두 탭을 쓴다."""
        now = now or time.time()
        sheet_info = self.ensure_sheet(sheet_info)
        sid = sheet_info["spreadsheetId"]
        changed = self.state.get("dataHash") != data_hash
        full = now - self.state.get("fullSyncAt", 0) >= config.FULL_RESYNC_SEC
        beat = now - self.state.get("heartbeatAt", 0) >= config.HEARTBEAT_SEC
        qhash = _h(queue_rows) if queue_rows is not None else None
        qchanged = qhash is not None and self.state.get("queuesHash") != qhash
        phash = _h(people_rows) if people_rows is not None else None
        pchanged = phash is not None and self.state.get("peopleHash") != phash
        if not (changed or full or beat or qchanged or pchanged):
            return sheet_info, False
        props = self.prepare(sid)
        if queue_rows is not None and (qchanged or full):
            for tab in QUEUE_TABS:
                if tab in queue_rows:        # (v1.14) 읽지 못한 큐는 건드리지 않는다(빈 탭으로 지우지 않게)
                    self.sync_tab(sid, props[tab], tab, queue_rows.get(tab) or [], full=full)
            self.state["queuesHash"] = qhash
        if people_rows is not None and (pchanged or full):
            for tab in PEOPLE_TABS:
                if tab == TAB_THROUGHPUT and tab not in people_rows:
                    continue        # (v1.21) 처리 현황을 못 낸 회차 — 지난번 것을 지우지 않는다
                self.sync_tab(sid, props[tab], tab, people_rows.get(tab) or [], full=full)
            self.state["peopleHash"] = phash
        written_at = self.state.get("writtenAt")
        if changed or full:
            self.sync_tab(sid, props[TAB_CHANGES], TAB_CHANGES, [change_row(c) for c in changes], full=full)
            # (v1.13) 그 행에 쓴 유형 — 다음 회차에 칸 값이 이것과 다르면 사람이 고른 것(people.sheet_type_changes)
            self.state["typesWritten"] = {c["key"]: c.get("type") or "" for c in changes}
            self.sync_tab(sid, props[TAB_DOCS], TAB_DOCS, doc_rows_sorted(changes, docs_by_key), full=full)
            for ev_tab in (TAB_EVENTS, TAB_SALES_EVENTS):
                ev = self.state.setdefault("tabs", {}).setdefault(ev_tab, {})
                if not ev.get("header"):
                    self.client.values_batch_update(sid, [("%s!A1:G1" % _q(ev_tab), [HEADERS[ev_tab]])])
                    ev["header"] = True
            written_at = collected_at
            self.state["writtenAt"] = written_at
            self.state["dataHash"] = data_hash
            if full:
                self.state["fullSyncAt"] = now
        self.sync_tab(sid, props[TAB_INFO], TAB_INFO, info_rows(changes, host, collected_at, written_at, repos), full=full)
        self.state["heartbeatAt"] = now
        return sheet_info, True


# ---- 자격 증명 ----------------------------------------------------------------------------------

class TokenStore:
    """원본(SOURCE_CRED_DIR)은 읽기만, 갱신은 CONFIG_DIR 사본에. 토큰 값은 로그에 남기지 않는다."""

    def __init__(self, path=None, source_dir=None, opener=None):
        self.path = path or config.TOKEN_FILE
        self.source_dir = source_dir or config.SOURCE_CRED_DIR
        self.opener = opener or urllib.request.urlopen

    def _load(self):
        if not os.path.exists(self.path):
            src = os.path.join(self.source_dir, "token.json")
            if not os.path.exists(src):
                raise RuntimeError("자격 증명이 없음(token.json)")
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            shutil.copyfile(src, self.path)
            os.chmod(self.path, 0o600)
        with open(self.path, encoding="utf-8") as f:
            return json.load(f)

    def _client(self, tok):
        cid, secret = tok.get("client_id"), tok.get("client_secret")
        token_uri = "https://oauth2.googleapis.com/token"
        cs = os.path.join(self.source_dir, "client_secret.json")
        if os.path.exists(cs):
            with open(cs, encoding="utf-8") as f:
                c = json.load(f)
            c = c.get("installed") or c.get("web") or {}
            cid = cid or c.get("client_id")
            secret = secret or c.get("client_secret")
            token_uri = c.get("token_uri") or token_uri
        return cid, secret, token_uri

    def access_token(self):
        tok = self._load()
        if tok.get("access_token") and float(tok.get("expires_at") or 0) - 120 > time.time():
            return tok["access_token"]
        cid, secret, token_uri = self._client(tok)
        body = urllib.parse.urlencode({"client_id": cid, "client_secret": secret,
                                       "refresh_token": tok["refresh_token"], "grant_type": "refresh_token"}).encode()
        req = urllib.request.Request(token_uri, data=body, method="POST",
                                     headers={"Content-Type": "application/x-www-form-urlencoded"})
        try:
            with self.opener(req, timeout=30) as r:
                d = json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            raise RuntimeError("토큰 갱신 실패(HTTP %s)" % e.code)
        tok["access_token"] = d["access_token"]
        tok["expires_at"] = time.time() + float(d.get("expires_in", 3600))
        tok["refreshed_at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        tmp = "%s.%d.tmp" % (self.path, os.getpid())      # (v1.29) 아키텍처 작업이 같은 때 갱신해도 서로의 임시 파일을 건드리지 않게
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(tok, f)
        os.chmod(tmp, 0o600)
        os.replace(tmp, self.path)
        return tok["access_token"]


# ---- Sheets API 클라이언트 -------------------------------------------------------------------------

class RestSheets:
    """urllib 로 REST. google-api-python-client 가 없을 때."""
    BASE = "https://sheets.googleapis.com/v4/spreadsheets"

    def __init__(self, tokens):
        self.tokens = tokens

    def _call(self, method, url, body=None):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        for attempt in range(3):
            req = urllib.request.Request(url, data=data, method=method, headers={
                "Authorization": "Bearer " + self.tokens.access_token(), "Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    return json.loads(r.read().decode("utf-8") or "{}")
            except urllib.error.HTTPError as e:
                if e.code in (429, 500, 502, 503) and attempt < 2:
                    time.sleep(2 ** attempt * 2)
                    continue
                msg = e.read().decode("utf-8", "replace")[:300]
                raise RuntimeError("Sheets API %s %s: %s" % (method, e.code, msg))

    def create(self, title, tabs):
        d = self._call("POST", self.BASE, {"properties": {"title": title, "locale": "ko_KR", "timeZone": "Asia/Seoul"},
                                           "sheets": [{"properties": {"title": t}} for t in tabs]})
        return d["spreadsheetId"], d.get("spreadsheetUrl")

    def get_meta(self, sid):
        f = "sheets(properties(sheetId,title,gridProperties),protectedRanges(protectedRangeId,range,description,warningOnly,editors,unprotectedRanges))"
        return self._call("GET", "%s/%s?fields=%s" % (self.BASE, sid, urllib.parse.quote(f)))

    def batch_update(self, sid, requests):
        return self._call("POST", "%s/%s:batchUpdate" % (self.BASE, sid), {"requests": requests})

    def values_batch_update(self, sid, data):
        return self._call("POST", "%s/%s/values:batchUpdate" % (self.BASE, sid), {
            "valueInputOption": "RAW", "data": [{"range": r, "values": v} for r, v in data]})

    def values_batch_clear(self, sid, ranges):
        return self._call("POST", "%s/%s/values:batchClear" % (self.BASE, sid), {"ranges": ranges})

    def values_batch_get(self, sid, ranges):
        """(v1.13) 여러 범위를 한 번에(보이는 글 그대로) → [[[칸…]…] 범위마다]."""
        q = "&".join("ranges=" + urllib.parse.quote(r, safe="") for r in ranges)
        d = self._call("GET", "%s/%s/values:batchGet?%s" % (self.BASE, sid, q))
        return [(v.get("values") or []) for v in d.get("valueRanges") or []]

    def values_get(self, sid, rng, render=None):
        """보이는 글 그대로(FORMATTED_VALUE) → [[칸…]…]. render="UNFORMATTED_VALUE" 이면 값 그대로(체크박스 = 참 · 거짓)."""
        q = ("?valueRenderOption=" + render) if render else ""
        d = self._call("GET", "%s/%s/values/%s%s" % (self.BASE, sid, urllib.parse.quote(rng, safe=""), q))
        return d.get("values") or []

    def values_append(self, sid, rng, rows):
        """(cs) 새 줄 덧붙이기(RAW) → 쓰인 첫 줄 번호."""
        r = self._call("POST", "%s/%s/values/%s:append?valueInputOption=RAW&insertDataOption=INSERT_ROWS" % (
            self.BASE, sid, urllib.parse.quote(rng, safe="")), {"values": rows})
        a = r["updates"]["updatedRange"].split("!")[-1].split(":")[0]
        return int("".join(c for c in a if c.isdigit()))

    def values_update(self, sid, rng, rows):
        """(cs) 범위 하나만 쓰기(RAW)."""
        return self._call("PUT", "%s/%s/values/%s?valueInputOption=RAW" % (self.BASE, sid, urllib.parse.quote(rng, safe="")), {"values": rows})

    # (v1.3) domain_edit — 시트 파일 권한(이 앱이 만든 시트라 drive.file 로 된다)
    DRIVE = "https://www.googleapis.com/drive/v3/files"

    def drive_owner(self, sid):
        d = self._call("GET", "%s/%s?fields=%s" % (self.DRIVE, sid, urllib.parse.quote("owners(emailAddress)")))
        owners = d.get("owners") or []
        return owners[0].get("emailAddress") if owners else None

    def drive_permissions(self, sid):
        f = urllib.parse.quote("permissions(id,type,role,domain,allowFileDiscovery)")
        return self._call("GET", "%s/%s/permissions?fields=%s" % (self.DRIVE, sid, f)).get("permissions") or []

    def drive_permission_create(self, sid, perm):
        return self._call("POST", "%s/%s/permissions?sendNotificationEmail=false&fields=id" % (self.DRIVE, sid), perm)

    def drive_permission_update(self, sid, perm_id, role):
        return self._call("PATCH", "%s/%s/permissions/%s?fields=id,role" % (
            self.DRIVE, sid, urllib.parse.quote(str(perm_id), safe="")), {"role": role})


class GapiSheets(RestSheets):
    """google-api-python-client 가 깔려 있으면 이것(토큰 갱신은 TokenStore 가)."""

    def __init__(self, tokens):
        super().__init__(tokens)
        import warnings
        warnings.filterwarnings("ignore")
        from googleapiclient.discovery import build      # noqa: 이미 깔린 것만 씀
        from google.oauth2.credentials import Credentials
        self._build, self._cred = build, Credentials
        self._svc, self._tok = None, None

    def _s(self):
        tok = self.tokens.access_token()
        if self._svc is None or tok != self._tok:
            self._svc = self._build("sheets", "v4", credentials=self._cred(token=tok), cache_discovery=False)
            self._tok = tok
        return self._svc.spreadsheets()

    def create(self, title, tabs):
        d = self._s().create(body={"properties": {"title": title, "locale": "ko_KR", "timeZone": "Asia/Seoul"},
                                   "sheets": [{"properties": {"title": t}} for t in tabs]}).execute(num_retries=2)
        return d["spreadsheetId"], d.get("spreadsheetUrl")

    def get_meta(self, sid):
        return self._s().get(spreadsheetId=sid, fields="sheets(properties(sheetId,title,gridProperties),"
                                                       "protectedRanges(protectedRangeId,range,description,warningOnly,editors,unprotectedRanges))").execute(num_retries=2)

    def batch_update(self, sid, requests):
        return self._s().batchUpdate(spreadsheetId=sid, body={"requests": requests}).execute(num_retries=2)

    def values_batch_update(self, sid, data):
        return self._s().values().batchUpdate(spreadsheetId=sid, body={
            "valueInputOption": "RAW", "data": [{"range": r, "values": v} for r, v in data]}).execute(num_retries=2)

    def values_batch_clear(self, sid, ranges):
        return self._s().values().batchClear(spreadsheetId=sid, body={"ranges": ranges}).execute(num_retries=2)

    def values_batch_get(self, sid, ranges):
        d = self._s().values().batchGet(spreadsheetId=sid, ranges=list(ranges)).execute(num_retries=2)
        return [(v.get("values") or []) for v in d.get("valueRanges") or []]

    def values_get(self, sid, rng, render=None):
        kw = {"valueRenderOption": render} if render else {}
        d = self._s().values().get(spreadsheetId=sid, range=rng, **kw).execute(num_retries=2)
        return d.get("values") or []

    def values_append(self, sid, rng, rows):
        r = self._s().values().append(spreadsheetId=sid, range=rng, valueInputOption="RAW", insertDataOption="INSERT_ROWS",
                                      body={"values": rows}).execute(num_retries=2)
        a = r["updates"]["updatedRange"].split("!")[-1].split(":")[0]
        return int("".join(c for c in a if c.isdigit()))

    def values_update(self, sid, rng, rows):
        return self._s().values().update(spreadsheetId=sid, range=rng, valueInputOption="RAW", body={"values": rows}).execute(num_retries=2)


def make_client(tokens=None):
    tokens = tokens or TokenStore()
    try:
        return GapiSheets(tokens)
    except ImportError:
        return RestSheets(tokens)


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save_json(path, data, mode=0o600):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.chmod(tmp, mode)
    os.replace(tmp, path)
