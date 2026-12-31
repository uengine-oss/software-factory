"""(v1.3) 역할 — 시트 「역할」 탭(사람이 고치는 유일한 탭)의 이메일 → 역할, 사건 종류 · 문서마다 필요한 역할.

역할: po(프로덕트 오너) · uiux(UI/UX 담당) · architect(아키텍트) · (v1.23) sales(영업 담당 — propose · feedback 만) · (v1.24) cs(현장 · CS 담당 — 공장 받은 사건의 유지보수 예약 형식과 대시보드 「현장 · CS」 메뉴 쓰기).
그룹: 비즈니스 그룹 = po + uiux, 아키텍트 그룹 = architect.
문서 승인: proposal → po · spec → 비즈니스 그룹(둘 중 누구든 한 사람) · design → architect.

「역할」 탭(CONTRACT v1.3 「역할 · 문서 승인」): 1행 머리글, 2행부터 한 사람 한 줄 —
A 이메일 · B 이름(선택) · C po · D uiux · E architect · (v1.23) F sales · (v1.24) G cs (C~G 는 체크박스: 체크 = 그 역할).
수집기는 탭이 없으면 머리글과 함께 만들고, 처음 한 번만 owners.json 의 계정마다 세 역할을 모두 체크한 줄을 넣는다.
그 뒤로는 읽기만 한다(사람이 고친 것을 덮지 않는다). 탭이 비었거나 읽지 못하면 owners.json 검사로 돌아간다.
"""
import os

TAB_ROLES = "역할"
ROLES = ("po", "uiux", "architect", "sales", "cs")     # 「역할」 탭 C~G 열 차례(v1.23 에 sales 를 F 열로, v1.24 에 cs 를 G 열로 덧붙임)
STAFF_ROLES = ("po", "uiux", "architect")            # 공장 안 사람 — sales 는 아래 KIND_ROLES 에서 propose · feedback 에만 들어 있다
ROLE_KO = {"po": "PO", "uiux": "UI/UX", "architect": "아키텍트", "sales": "영업", "cs": "CS"}
HEADER = ["이메일", "이름(선택)", "po — 프로덕트 오너", "uiux — UI/UX 담당", "architect — 아키텍트", "sales — 영업 담당", "cs — 현장 · CS 담당"]
V121_WIDTH = 5            # v1.22 까지의 머리글 · 체크박스 폭(A~E) — sales 열(F)이 아직 없는 시트
WIDTH = len(HEADER)
RANGE = "A2:G"
SALES_COL = 5             # F 열(0부터)
CS_COL = 6                # G 열(0부터)

# 문서 → 승인할 수 있는 역할 · 그룹 이름(record.md 승인 줄과 처리 결과에 씀)
DOC_ROLES = {"proposal": ("po",), "spec": ("po", "uiux"), "design": ("architect",)}
DOC_GROUP = {"proposal": "PO", "spec": "비즈니스", "design": "아키텍트"}
DOC_TOKENS = {"doc=%s" % d: d for d in DOC_ROLES}
# 사건 종류 → 할 수 있는 역할(approve 는 문서마다 — DOC_ROLES)
KIND_ROLES = {
    "accept": ("po",), "drop": ("po",), "hold": ("po",), "unhold": ("po",),
    "request-drop": ("po",),   # (v1.40) change 로 만들기 전의 새 요청 버리기
    "value": ("po",),      # (v1.32) 비즈니스 가치 점수 — 끝난 change 도 언제든
    "effort": ("po",),     # (v1.43) 모델 · 생각 깊이 · 화면 시안
    # (v1.47) 모인 의견을 공식 피드백으로 보내기 · 갈래 넘기기 — 여기서는 역할이 있는 사람인지만. 그 갈래를 정하는 사람인지는 opinions.need_of 한 곳이 정한다
    "opinion-send": STAFF_ROLES, "opinion-lane": STAFF_ROLES,
    "unwait": ("po",),     # (v1.30) 기다림 풀기 — 보류 풀기와 같이 PO
    # (v1.23) 공장 「받은 사건」 탭의 줄은 공장 안 역할만 — sales 는 「영업 받은 사건」 탭(SALES_KIND_ROLES)으로 보낸다
    # (v1.47) feedback 은 누구나 보내지만, 스펙은 PO · 아키텍처는 아키텍트의 말만 공식 피드백이고 나머지는 의견이 된다(opinions.official)
    "propose": STAFF_ROLES, "feedback": STAFF_ROLES,
    # (v1.8) 승인 요청의 답은 그 요청의 역할(기본 PO)을 처리기가 본다 — 여기서는 역할이 있는 사람인지만
    "answer": STAFF_ROLES, "qa-ack": STAFF_ROLES, "qa-followup": STAFF_ROLES, "qa-reclass": STAFF_ROLES,
    # (v1.8) 추가 연구 · 기술 검증 요청 — 그 change 의 design 역할(아키텍트) 또는 PO
    "research": ("architect", "po"),
    # (v1.9) 마케팅 · 홍보 진행 · 안 함 — Accept 와 같이 PO
    "marketing": ("po",), "marketing-skip": ("po",),
    # (v1.10) 영상 만들기 — 역할이 있는 사람 누구나(피드백과 같이)
    "video": STAFF_ROLES,
    # (v1.38) 상세 영향도 보고서 만들기 — 역할이 있는 사람 누구나
    "impact-report": STAFF_ROLES,
    # (v1.25) change 카드 단순 질문 — 역할이 있는 사람 누구나(피드백과 같이)
    "qa-ask": STAFF_ROLES,
    # (v1.14) 조사 — 조사 요청 · 추가 조사는 누구나, 채택 · 버림은 PO
    # (v1.29) 아키텍처 자료 갱신 요청 — 역할이 있는 사람 누구나(읽는 자료를 다시 만들 뿐이다)
    "atlas-refresh": STAFF_ROLES,
    "scout-request": STAFF_ROLES, "scout-deepen": STAFF_ROLES, "scout-adopt": ("po",), "scout-drop": ("po",),
}

# (v1.23) 「영업 받은 사건」 탭의 줄 — 이 탭은 영업 권한으로만 처리한다: 종류는 propose · feedback 뿐이고 역할은 아무 역할(sales 포함).
# accept · drop · approve 등은 「누가」에 무엇을 쓰든 거절한다.
SALES_SENDER_ROLES = tuple(r for r in ROLES if r != "cs")   # (v1.24) cs 만 가진 사람은 개발 일을 보낼 수 없다(PO A-1220-26 (가)) — CS 오케스트레이터 계정은 sales 도 가진다
SALES_KIND_ROLES = {"propose": SALES_SENDER_ROLES, "feedback": SALES_SENDER_ROLES}


def checked(v):
    """체크박스 칸 → 참/거짓. 값을 그대로 읽으면 참 · 거짓, 보이는 글로 읽으면 "TRUE" · "FALSE"."""
    if v is True:
        return True
    return isinstance(v, str) and v.strip().upper() == "TRUE"


def parse_rows(vals):
    """「역할」 탭 2행부터 → {"people": {이메일(소문자): {"name", "roles": [..]}}, "skipped": 건너뛴 줄 수}.
    이메일 칸이 비었거나 @ 가 없는 줄, 역할이 하나도 없는 줄은 건너뛴다. 같은 이메일이 두 줄이면 역할을 합친다."""
    people, skipped = {}, 0
    for r in vals or []:
        r = list(r) + [""] * (WIDTH - len(r))
        email = str(r[0] or "").strip().lower()
        if not email and not any(str(x or "").strip() for x in r[1:WIDTH]):
            continue
        roles = [role for role, v in zip(ROLES, r[2:WIDTH]) if checked(v)]
        if "@" not in email or not roles:
            skipped += 1
            continue
        p = people.setdefault(email, {"name": "", "roles": []})
        p["name"] = p["name"] or " ".join(str(r[1] or "").split())
        p["roles"] = [x for x in ROLES if x in p["roles"] or x in roles]
    return {"people": people, "skipped": skipped}


def read(client, sid):
    """시트에서 읽기 → parse_rows 결과. 탭이 없거나 못 읽으면 None(owners.json 검사로)."""
    try:
        vals = client.values_get(sid, "'%s'!%s" % (TAB_ROLES, RANGE), render="UNFORMATTED_VALUE")
    except Exception:
        return None
    return parse_rows(vals)


def seed_rows(owners):
    """처음 한 번: owners.json 계정마다 세 역할을 모두 체크한 줄(이름은 비움)."""
    return [[email, "", True, True, True] for email in sorted(owners)]


def need_text(need):
    return " 또는 ".join(need)


class Gate:
    """누가 무엇을 할 수 있는지. people 이 비면(탭이 비었거나 못 읽음) owners.json 검사(owners 가 비면 누구나)."""

    def __init__(self, people=None, owners=None):
        self.people = people or {}
        self.owners = owners or set()

    @property
    def by_roles(self):
        return bool(self.people)

    def roles_of(self, who):
        p = self.people.get((who or "").strip().lower())
        return list(p["roles"]) if p else []

    def name_of(self, who):
        """저장소에 남길 이름: 「역할」 탭 이름, 없으면 계정의 @ 앞(메일 주소는 남기지 않는다)."""
        p = self.people.get((who or "").strip().lower())
        if p and p.get("name"):
            return p["name"]
        return (who or "").split("@")[0].strip() or "?"

    def member(self, who):
        """→ None(통과) 또는 거절 글 — 종류를 보기 전에(역할이 하나도 없거나 owners 밖)."""
        if self.by_roles:
            return None if self.roles_of(who) else "거절: 역할 없음(%s)" % need_text(STAFF_ROLES)
        if self.owners and (who or "").strip().lower() not in self.owners:
            return "거절: 허용되지 않은 계정"
        return None

    def check(self, who, need):
        """need(역할 묶음) 가운데 하나라도 있으면 → (None, 그 역할), 없으면 → (거절 글, None).
        owners.json 검사로 돌 때는 owners 안이면 need 의 첫 역할로 본다."""
        if not self.by_roles:
            err = self.member(who)
            return (err, None) if err else (None, need[0])
        have = self.roles_of(who)
        for role in need:
            if role in have:
                return None, role
        return "거절: 역할 없음(%s)" % need_text(need), None


class LocalGate(Gate):
    """이 컴퓨터에서 온 줄(로컬 사건)의 문지기 — 이 컴퓨터의 주인은 공장 안 역할을 모두 가진다."""

    def __init__(self, who):
        super().__init__({who: {"name": os.environ.get("CHANGEBOARD_LOCAL_NAME") or "이 컴퓨터", "roles": list(STAFF_ROLES)}})


def load_gate(client=None, sid=None, owners=None):
    """시트 「역할」 → Gate. client 가 없으면 owners.json 만."""
    parsed = read(client, sid) if client is not None and sid else None
    return Gate((parsed or {}).get("people"), owners), parsed


def domain_edit_on(sheet_info):
    """sheet.json `"domain_edit": true` 일 때만(기본 꺼짐 · 참 · 거짓 값만)."""
    return bool(sheet_info) and sheet_info.get("domain_edit") is True
