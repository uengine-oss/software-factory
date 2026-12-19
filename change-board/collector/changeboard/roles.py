"""(v1.3) 역할 — 시트 「역할」 탭(사람이 고치는 유일한 탭)의 이메일 → 역할, 사건 종류 · 문서마다 필요한 역할.

역할: po(프로덕트 오너) · uiux(UI/UX 담당) · architect(아키텍트).
그룹: 비즈니스 그룹 = po + uiux, 아키텍트 그룹 = architect.
문서 승인: proposal → po · spec → 비즈니스 그룹(둘 중 누구든 한 사람) · design → architect.

「역할」 탭(CONTRACT v1.3 「역할 · 문서 승인」): 1행 머리글, 2행부터 한 사람 한 줄 —
A 이메일 · B 이름(선택) · C po · D uiux · E architect (C~E 는 체크박스: 체크 = 그 역할).
수집기는 탭이 없으면 머리글과 함께 만들고, 처음 한 번만 owners.json 의 계정마다 세 역할을 모두 체크한 줄을 넣는다.
그 뒤로는 읽기만 한다(사람이 고친 것을 덮지 않는다). 탭이 비었거나 읽지 못하면 owners.json 검사로 돌아간다.
"""
TAB_ROLES = "역할"
ROLES = ("po", "uiux", "architect")
ROLE_KO = {"po": "PO", "uiux": "UI/UX", "architect": "아키텍트"}
HEADER = ["이메일", "이름(선택)", "po — 프로덕트 오너", "uiux — UI/UX 담당", "architect — 아키텍트"]
WIDTH = len(HEADER)
RANGE = "A2:E"

# 문서 → 승인할 수 있는 역할 · 그룹 이름(record.md 승인 줄과 처리 결과에 씀)
DOC_ROLES = {"proposal": ("po",), "spec": ("po", "uiux"), "design": ("architect",)}
DOC_GROUP = {"proposal": "PO", "spec": "비즈니스", "design": "아키텍트"}
DOC_TOKENS = {"doc=%s" % d: d for d in DOC_ROLES}
# 사건 종류 → 할 수 있는 역할(approve 는 문서마다 — DOC_ROLES)
KIND_ROLES = {
    "accept": ("po",), "drop": ("po",), "hold": ("po",), "unhold": ("po",),
    "propose": ROLES, "feedback": ROLES,
    # (v1.8) 승인 요청의 답은 그 요청의 역할(기본 PO)을 처리기가 본다 — 여기서는 역할이 있는 사람인지만
    "answer": ROLES, "qa-ack": ROLES, "qa-followup": ROLES, "qa-reclass": ROLES,
    # (v1.8) 추가 연구 · 기술 검증 요청 — 그 change 의 design 역할(아키텍트) 또는 PO
    "research": ("architect", "po"),
    # (v1.9) 마케팅 · 홍보 진행 · 안 함 — Accept 와 같이 PO
    "marketing": ("po",), "marketing-skip": ("po",),
}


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
            return None if self.roles_of(who) else "거절: 역할 없음(%s)" % need_text(ROLES)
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


def load_gate(client=None, sid=None, owners=None):
    """시트 「역할」 → Gate. client 가 없으면 owners.json 만."""
    parsed = read(client, sid) if client is not None and sid else None
    return Gate((parsed or {}).get("people"), owners), parsed


def domain_edit_on(sheet_info):
    """sheet.json `"domain_edit": true` 일 때만(기본 꺼짐 · 참 · 거짓 값만)."""
    return bool(sheet_info) and sheet_info.get("domain_edit") is True
