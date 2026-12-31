"""(v1.47) 역할이 없는 사람도 쓰는 자리 — 시트 「저널 의견 쓰기」 탭.

「받은 사건」은 그 탭을 쓸 수 있는 사람이면 「누가」 칸에 아무 계정이나 적을 수 있다. 여기는 회사 사람 모두에게 여는 자리라 그렇게 두지 않는다.
사람마다 한 칸(열)을 주고 그 열은 그 계정과 시트 주인만 고칠 수 있게 잠근다. 그래서 누가 썼는지는 적힌 글이 아니라 시트가 아는 계정으로 안다.

- A 열 2~200행: 자리 신청(회사 사람 누구나). 자기 메일을 적으면 수집기가 열을 만들고 지운다. 남의 메일을 적어도 그 사람의 자리가 미리 생길 뿐이다.
- 1행: 열의 주인. 시트 주인만 고친다.
- 열마다 2~51행: 칸 하나에 JSON 하나(반응 또는 의견). 수집기가 받은 뒤 비운다.
- 받기 전에 회차마다 그 열의 보호가 장부에 적어 둔 그대로인지(번호 · 범위 · 편집자 둘) 확인한다. 다르면 읽지 않고 다시 맞춘다.
- sheet.json `"journal_opinions": true` 일 때만 만들고 읽는다(기본 꺼짐). 끄면 마지막으로 한 번 받고 두 탭을 지운다 — 장부는 남는다.
"""
import re

from . import opinions

TAB = "저널 의견 쓰기"
HEAD = "자리 신청(내 메일을 적으면 1분 안에 자리가 생겨요)"
CLAIMS, SLOTS, SEATS_MAX = 199, 50, 300
FULL_SAY = "의견을 남길 수 있는 자리가 모두 찼어요. 관리자에게 알려 주세요. 자리가 나면 자동으로 보내요."
DESC = "change-board — 저널의 반응 · 의견을 쓰는 자리(사람마다 한 칸)"
MAIL = re.compile(r"^[a-z0-9._%+-]{1,64}@[a-z0-9.-]{3,190}$")


def on(sheet_info):
    return bool(sheet_info) and sheet_info.get("journal_opinions") is True


def col(n):
    """0부터 → 열 글자."""
    s, n = "", n + 1
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def _q(rng):
    return "'%s'!%s" % (TAB, rng)


def _grid(sheet_id, c, rows=SLOTS):
    return {"sheetId": sheet_id, "startRowIndex": 1, "endRowIndex": 1 + rows, "startColumnIndex": c, "endColumnIndex": c + 1}


def _same(a, b):
    """구글은 0 인 시작을 빼고 돌려주기도 한다."""
    return all(int(a.get(k) or 0) == int(b.get(k) or 0) for k in ("startRowIndex", "endRowIndex", "startColumnIndex", "endColumnIndex"))


class Seats:
    """state = sheet_state["seats"] {"cols": {"1": {"email", "pr"}}, "base": 탭 전체 보호 번호, "on"}."""

    def __init__(self, client, sid, state, owner, domain, log):
        self.client, self.sid, self.owner, self.domain, self.log = client, sid, owner.lower(), (domain or "").lower(), log
        self.st = state.setdefault("seats", {})
        self.st.setdefault("cols", {})

    # -- 탭과 보호
    def _tab(self, meta):
        return next((s for s in meta.get("sheets", []) if s["properties"]["title"] == TAB), None)

    def ensure(self):
        """탭이 없으면 만들고 탭 전체 보호(주인만 · 신청 칸만 열림)를 맞춘다 → (sheetId, {보호 번호: 보호})."""
        meta = self.client.get_meta(self.sid)
        s = self._tab(meta)
        if not s:
            self.client.batch_update(self.sid, [{"addSheet": {"properties": {"title": TAB, "gridProperties": {"frozenRowCount": 1, "rowCount": CLAIMS + 1, "columnCount": 26}}}}])
            self.st.update(cols={}, base=None)
            meta = self.client.get_meta(self.sid)
            s = self._tab(meta)
        sh = s["properties"]["sheetId"]
        self.width = (s["properties"].get("gridProperties") or {}).get("columnCount") or 26
        prs = {p["protectedRangeId"]: p for p in s.get("protectedRanges") or []}
        cols = self.st["cols"]
        want_open = [_grid(sh, 0, CLAIMS)] + [_grid(sh, int(c)) for c in sorted(cols, key=int)]
        base = prs.get(self.st.get("base"))
        reqs = []
        if not base:      # 새 탭이거나 누가 지움 — 다시 만든다. 그동안 열려 있던 칸은 이 회차에 읽지 않는다(good 이 비어 있음)
            reqs.append({"addProtectedRange": {"protectedRange": {"range": {"sheetId": sh}, "description": DESC, "warningOnly": False, "unprotectedRanges": want_open, "editors": {"users": [self.owner]}}}})
        elif not self._shut(base) or not self._opens(base, want_open):
            reqs.append({"updateProtectedRange": {"protectedRange": {"protectedRangeId": base["protectedRangeId"], "range": {"sheetId": sh}, "warningOnly": False, "unprotectedRanges": want_open, "editors": {"users": [self.owner]}},
                                                 "fields": "range,warningOnly,unprotectedRanges,editors"}})
        bad = [c for c, x in cols.items() if not self._mine(prs.get(x["pr"]), _grid(sh, int(c)), x["email"])]
        for c in bad:
            x = cols[c]
            pr = {"range": _grid(sh, int(c)), "description": DESC, "warningOnly": False, "editors": {"users": sorted({self.owner, x["email"]})}}
            reqs.append({"updateProtectedRange": {"protectedRange": dict(pr, protectedRangeId=x["pr"]), "fields": "range,warningOnly,editors"}} if x["pr"] in prs else {"addProtectedRange": {"protectedRange": pr}})
        if reqs:
            res = (self.client.batch_update(self.sid, reqs) or {}).get("replies") or []
            made = [r["addProtectedRange"]["protectedRange"]["protectedRangeId"] if "addProtectedRange" in r else None for r in res]
            if not base:
                self.st["base"] = made.pop(0)
            elif len(made) > len(bad):
                made.pop(0)
            for c, num in zip(bad, made):
                if num is not None:
                    cols[c]["pr"] = num
            if bad:
                self.log("의견 자리: 보호가 달라진 %d곳을 다시 맞춤 — 이번에는 읽지 않음" % len(bad))
        return sh, set() if not base else {c for c in cols if c not in bad}

    def _shut(self, pr):
        ed = pr.get("editors") or {}
        return not pr.get("warningOnly") and not ed.get("domainUsersCanEdit") and not ed.get("groups") and [x.lower() for x in ed.get("users") or []] == [self.owner]

    def _opens(self, pr, want):
        have = pr.get("unprotectedRanges") or []
        return len(have) == len(want) and all(any(_same(a, b) for b in have) for a in want)

    def _mine(self, pr, grid, email):
        if not pr or pr.get("warningOnly") or not _same(pr.get("range") or {}, grid):
            return False
        ed = pr.get("editors") or {}
        return not ed.get("domainUsersCanEdit") and not ed.get("groups") and {x.lower() for x in ed.get("users") or []} == {self.owner, email}

    # -- 읽기
    def read(self):
        """자리의 칸을 읽는다 → self.lines [(계정, 글)…]. 비우기는 장부를 저장한 뒤 finish() 가 한다(도중에 꺼져도 잃지 않게 — 두 번 받는 것은 번호로 막힌다)."""
        sh, good = self.ensure()
        cols = self.st["cols"]
        last = max([int(c) for c in cols] or [0])
        got = self.client.values_batch_get(self.sid, [_q("A1:%s1" % col(max(last, 1))), _q("A2:A%d" % (CLAIMS + 1))] + [_q("%s2:%s%d" % (col(int(c)), col(int(c)), SLOTS + 1)) for c in sorted(cols, key=int)])
        head = (got[0] or [[]])[0] if got[0] else []
        self.clear, self.claims, self.lines, self.sheet_id = [], [], [], sh
        for c, vals in zip(sorted(cols, key=int), got[2:]):
            i = int(c)
            if c not in good:
                continue
            if (head[i] if i < len(head) else "").strip().lower() != cols[c]["email"]:       # 머리글은 화면이 자기 열을 찾는 열쇠
                self.client.values_update(self.sid, _q("%s1" % col(i)), [[cols[c]["email"]]])
            for r, row in enumerate(vals):
                raw = str(row[0]) if row else ""
                if not raw.strip():
                    continue
                if len(raw) <= 8000:
                    self.lines.append((cols[c]["email"], raw))
                self.clear.append(_q("%s%d" % (col(i), r + 2)))
        for r, row in enumerate(got[1] or []):
            v = (str(row[0]) if row else "").strip()
            if v:
                self.clear.append(_q("A%d" % (r + 2)))
                self.claims.append(v.lower())

    def finish(self, open_new=True):
        """받은 칸을 비우고 신청한 사람의 자리를 만든다."""
        if self.clear:
            self.client.values_batch_clear(self.sid, self.clear)
        have = {x["email"] for x in self.st["cols"].values()}
        new = [m for m in dict.fromkeys(self.claims) if m not in have and MAIL.match(m) and m.split("@")[1] == self.domain]
        if self.st.get("base") is None or not open_new:
            return
        room = max(0, SEATS_MAX - len(have))
        if len(new) > room:
            self.log("의견 자리: %d개가 다 차서 %d명의 신청을 받지 못함" % (SEATS_MAX, len(new) - room))
        for m in new[:room]:
            self._open(m)
        if not self.st.get("head"):
            self.client.values_update(self.sid, _q("A1"), [[HEAD]])
            self.st["head"] = True

    def _open(self, email):
        """새 자리 — 그 열의 보호를 만드는 것과 탭 보호에서 그 열을 여는 것을 한 묶음으로 보낸다(사이에 아무나 쓸 틈이 없다). 머리글은 그 뒤에."""
        cols, sh = self.st["cols"], self.sheet_id
        c = max([int(x) for x in cols] or [0]) + 1
        reqs = []
        if c >= self.width:
            reqs.append({"appendDimension": {"sheetId": sh, "dimension": "COLUMNS", "length": 26}})
            self.width += 26
        opens = [_grid(sh, 0, CLAIMS)] + [_grid(sh, int(x)) for x in sorted(cols, key=int)] + [_grid(sh, c)]
        reqs += [{"addProtectedRange": {"protectedRange": {"range": _grid(sh, c), "description": DESC, "warningOnly": False, "editors": {"users": sorted({self.owner, email})}}}},
                 {"updateProtectedRange": {"protectedRange": {"protectedRangeId": self.st["base"], "unprotectedRanges": opens}, "fields": "unprotectedRanges"}}]
        res = (self.client.batch_update(self.sid, reqs) or {}).get("replies") or []
        cols[str(c)] = {"email": email, "pr": next(r["addProtectedRange"]["protectedRange"]["protectedRangeId"] for r in res if "addProtectedRange" in r)}
        self.client.values_update(self.sid, _q("%s1" % col(c)), [[email]])
        self.log("의견 자리: 새 자리 하나(모두 %d)" % len(cols))

    def drop(self):
        """두 탭을 지운다(끌 때 한 번) — 장부(opinions.json)는 남는다."""
        meta = self.client.get_meta(self.sid)
        ids = [s["properties"]["sheetId"] for s in meta.get("sheets", []) if s["properties"]["title"] in (TAB, opinions.TAB)]
        if ids:
            self.client.batch_update(self.sid, [{"deleteSheet": {"sheetId": i}} for i in ids])
        return len(ids)


def mirror(sync, sid, st, owner, rs, now, every=6 * 3600):
    """「저널 의견」 탭(수집기만 씀)에 비춘다 — 바뀌었을 때만, 6시간마다 한 번은 모두 다시."""
    from .sheet import PROTECT_DESC, _h
    if len(st.get("cols") or {}) >= SEATS_MAX:       # 자리를 기다리는 사람에게 까닭을 보인다(번호 칸이 「자리」)
        rs = rs + [["받지 않음", "자리", "", "", "", "", FULL_SAY] + [""] * (len(opinions.HEADER) - 7)]
    mark, full = _h(rs), now - (st.get("fullAt") or 0) >= every
    if st.get("hash") == mark and not full:
        return False
    find = lambda: next((s for s in sync.client.get_meta(sid).get("sheets", []) if s["properties"]["title"] == opinions.TAB), None)      # noqa: E731
    s = find()
    if not s:
        sync.client.batch_update(sid, [{"addSheet": {"properties": {"title": opinions.TAB, "gridProperties": {"frozenRowCount": 1}}}}])
        sync.state.setdefault("tabs", {}).pop(opinions.TAB, None)
        s = find()
    editors = {"users": [owner.lower()], "domainUsersCanEdit": False}
    prs = s.get("protectedRanges") or []
    reqs = [{"addProtectedRange": {"protectedRange": {"range": {"sheetId": s["properties"]["sheetId"]}, "description": PROTECT_DESC, "warningOnly": False, "editors": editors}}}] if not prs else [
        {"updateProtectedRange": {"protectedRange": {"protectedRangeId": p["protectedRangeId"], "warningOnly": False, "editors": editors}, "fields": "warningOnly,editors"}} for p in prs
        if p.get("warningOnly") or (p.get("editors") or {}).get("domainUsersCanEdit") or [x.lower() for x in (p.get("editors") or {}).get("users") or []] != [owner.lower()]]
    if reqs:                                         # 잠근 뒤에 쓴다 — 회사 편집을 연 시트에서 잠기지 않은 채 두지 않게
        sync.client.batch_update(sid, reqs)
    sync.sync_tab(sid, s["properties"], opinions.TAB, rs, full=full)
    st["hash"] = mark
    if full:
        st["fullAt"] = now
    return True
