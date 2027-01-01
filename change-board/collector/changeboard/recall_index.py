"""(design-recall) 까닭 찾기 — 끝난 change 의 문서 · 커밋 · 까닭 기록을 이 맥의 SQLite 에 모아 질문에 맞는 대목을 근거 자리와 함께 돌려준다.

SQLite 는 찾기용 사본이다. 원천은 저장소의 main(문서 · docs/recall 기록 · 커밋)이고, 지우면 다시 만들어진다. main 이 움직인 때만, 바뀐 change 폴더만 다시 읽는다.
  node  대목 하나 — 문서의 절 조각 · 커밋 · 적힌 보고 · 정리한 시도와 까닭
  edge  이음 — 대목 → 앞 대목(뒤) · change → 스펙 항목(고침) · change → change(이어 씀 · 넓힘 · 바꿈) · change → 파일(바꿈) · 대목 → 파일이나 요구 번호(다룸)
  hit   낱말 찾기 표(FTS5). 한글은 두 글자씩 나눈다.

낱말로는 후보만 모은다. 어느 대목이 질문의 답인지, 까닭이 정말 적혀 있는지는 읽는 쪽(AI CTO · 작업 채팅)의 모델이 정한다.
대목마다 basis 가 있다 — 적힘(문서 · 커밋 · 보고 원문) · 정리(작업 대화에서 모델이 뽑았고 원문 인용이 확인됨). 정리에 붙은 guess 는 짐작이다.
"""
import contextlib
import json
import os
import re
import sqlite3
import subprocess

from . import prior, recall, specmerge, textutil

VERSION = 2
ARCHIVE = "openspec/changes/archive"
DOCS = ("proposal.md", "design.md", "record.md")
PASSAGE = 700                         # 문서 조각의 크기(글자)
TOP_CHANGES, TIMELINE, MORE = 3, 24, 6
SHOW = ((5, 5), (2, 4), (2, 3))        # 앞선 change 부터 보이는 대목 수 — (문서 · 커밋, 보고 · 정리한 기록). 긴 문서가 짧은 기록을 밀어내지 않게 따로 센다
NONE_SAY = "기록에서 그 까닭을 찾지 못해 확인할 수 없어요."
SCHEMA = """
create table if not exists meta(k text primary key, v text);
create table if not exists change_(key text primary key, repo text, name text, folder text, tree text, title text, date text, talk integer);
create table if not exists node(id text primary key, key text, kind text, basis text, at text, head text, text text, data text, place text);
create table if not exists edge(src text, rel text, dst text, place text);
create index if not exists node_key on node(key);
create index if not exists edge_dst on edge(dst, rel);
create index if not exists edge_src on edge(src, rel);
create virtual table if not exists hit using fts5(id unindexed, key unindexed, toks);
"""


def home():
    v = os.environ.get("RECALL_HOME")
    return v or os.path.join(os.path.expanduser("~"), ".cache", "change-board", "recall")


def tokens(text):
    """찾기용 낱말 — 영문 · 숫자는 이어진 덩어리(밑줄 · 붙임표로 나뉜 조각도), 한글은 두 글자씩."""
    out = []
    for w in re.findall(r"[A-Za-z0-9_\-]+|[가-힣]+", text or ""):
        if "가" <= w[0] <= "힣":
            out += [w[i:i + 2] for i in range(len(w) - 1)] or [w]
        else:
            w = w.lower().strip("-_")
            out += [w] + [p for p in re.split(r"[_\-]", w) if p != w]
    return [t for t in out if t]


def passages(text):
    """마크다운 → [(절 이름, 첫 줄, 끝 줄, 글)]. 절 안에서 PASSAGE 자 안팎으로 줄 단위로 나눈다(코드 · 그림 덩이도 줄로 본다)."""
    out, heads, cur, start, size, fence = [], [], [], 1, 0, False

    def flush(end):
        nonlocal cur, size
        body = "\n".join(cur).strip()
        if body:
            out.append((" › ".join(h for _, h in heads[1:] or heads), start, end, body))
        cur, size = [], 0
    n = 0
    for n, line in enumerate((text or "").splitlines(), 1):
        if line.lstrip().startswith(("```", "~~~")):
            fence = not fence
        m = None if fence else re.match(r"(#{1,6})\s+(.*)", line)
        if m or size > PASSAGE:
            flush(n - 1)
        if not cur:
            start = n
        if m:
            heads[:] = [h for h in heads if h[0] < len(m.group(1))] + [(len(m.group(1)), m.group(2).strip())]
        cur.append(line)
        size += len(line)
    flush(n)
    return [p for p in out if not re.fullmatch(r"#{1,6}\s+.*", p[3])]      # 제목 줄뿐인 조각은 뺀다


def _is_record(nid):
    """보고 · 정리한 기록의 대목인가(문서 · 커밋이 아니라) — 번호가 `<change>:s3` · `<change>:d12` 꼴이다."""
    return re.fullmatch(r"[^:]+:[sd]\d+", nid) is not None


class Repo:
    def __init__(self, short, path):
        self.short, self.path = short, path
        ref = os.environ.get("RECALL_REF") or "main"
        self.head = self.git("rev-parse", "--verify", "-q", ref + "^{commit}").strip() or self.git("rev-parse", "HEAD").strip()

    def git(self, *args, **kw):
        r = subprocess.run(["git", "-C", self.path, "-c", "core.quotepath=off"] + list(args), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8",
                           errors="replace", timeout=120, **kw)
        return r.stdout if r.returncode == 0 else ""

    def files(self, trees):
        """{경로: 글} — 여러 파일을 git 한 번으로 읽는다."""
        paths = [p for p in self.git("ls-tree", "-r", "--name-only", self.head, "--", *trees).split("\n") if p] if trees else []
        want = [p for p in paths if p.endswith((".md", ".jsonl", "/meta.json"))]
        if not want:
            return {}
        r = subprocess.run(["git", "-C", self.path, "cat-file", "--batch"], input="".join("%s:%s\n" % (self.head, p) for p in want).encode("utf-8"),
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=120)
        out, buf, i = {}, r.stdout, 0
        for p in want:
            j = buf.index(b"\n", i)
            size = int(buf[i:j].split()[-1])
            out[p] = buf[j + 1:j + 1 + size].decode("utf-8", "replace")
            i = j + 2 + size
        return out


class Index:
    def __init__(self, repos):
        self.repos = {}
        for r in repos:
            path = next((p for p in r["paths"] if os.path.isdir(p)), None)
            if r.get("recall") and not r.get("customer_private") and path:
                self.repos[r["short"]] = Repo(r["short"], path)
        os.makedirs(home(), mode=0o700, exist_ok=True)
        self.db = sqlite3.connect(os.path.join(home(), "recall.db"), timeout=30)
        with contextlib.suppress(OSError):
            os.chmod(os.path.join(home(), "recall.db"), 0o600)
        self.fresh()

    # ---- 만들기 ----

    def fresh(self):
        db = self.db
        with db:
            db.execute("begin immediate")                 # 두 곳이 함께 열어도 한 번만 만든다
            db.execute("create table if not exists meta(k text primary key, v text)")
            old = dict(db.execute("select k, v from meta"))
            if old.get("version") != str(VERSION):
                for t in ("hit", "node", "edge", "change_"):
                    db.execute("drop table if exists " + t)
                db.execute("delete from meta")
                old = {}
            for stmt in SCHEMA.split(";\n"):
                if stmt.strip():
                    db.execute(stmt)
            for short, repo in self.repos.items():
                if repo.head and old.get("head:" + short) != "%s %s" % (repo.path, repo.head):
                    self._build(repo)
                    db.execute("insert or replace into meta values(?, ?)", ("head:" + short, "%s %s" % (repo.path, repo.head)))
            db.execute("insert or replace into meta values('version', ?)", (str(VERSION),))
            for (short,) in db.execute("select distinct repo from change_").fetchall():
                if short not in self.repos:               # 끈 저장소의 글은 남기지 않는다
                    for (key,) in db.execute("select key from change_ where repo = ?", (short,)).fetchall():
                        self._forget(key)
                    db.execute("delete from meta where k = ?", ("head:" + short,))   # 다시 켜면 처음부터 읽게

    def _forget(self, key):
        self.db.execute("delete from hit where key = ?", (key,))
        self.db.execute("delete from edge where src = ? or src in (select id from node where key = ?)", (key, key))
        self.db.execute("delete from node where key = ?", (key,))
        self.db.execute("delete from change_ where key = ?", (key,))

    def _build(self, repo):
        db, now, old = self.db, {}, {}
        records = {}                                      # 까닭 기록은 change 폴더 밖에 있다 — 어느 쪽이 바뀌어도 그 change 를 다시 읽는다
        for line in repo.git("ls-tree", repo.head, recall.DIR + "/").split("\n"):
            meta, _, path = line.partition("\t")
            if " tree " in meta:
                records[path.rsplit("/", 1)[-1]] = meta.split()[2]
        for line in repo.git("ls-tree", repo.head, ARCHIVE + "/").split("\n"):
            meta, _, path = line.partition("\t")
            m = prior.ARCHIVE_RE.match(path.rsplit("/", 1)[-1])
            if m and " tree " in meta:
                now["%s/%s" % (repo.short, m.group(2))] = (path, "%s %s" % (meta.split()[2], records.get(m.group(2), "")), m.group(1), m.group(2))
        for key, folder, tree in db.execute("select key, folder, tree from change_ where repo = ?", (repo.short,)).fetchall():
            old[key] = (folder, tree)
        for key in old:
            if key not in now:
                self._forget(key)
        new = {k: v for k, v in now.items() if old.get(k) != v[:2]}
        files = repo.files([v[0] for v in new.values()] + ["%s/%s" % (recall.DIR, v[3]) for v in new.values() if v[3] in records])
        by = {}
        for p, t in files.items():
            by.setdefault("/".join(p.split("/")[:3 if p.startswith(recall.DIR + "/") else 4]), {})[p] = t
        for key, (folder, tree, date, name) in new.items():
            self._forget(key)
            self._change(key, repo, folder, tree, date, name, dict(by.get(folder, {}), **by.get("%s/%s" % (recall.DIR, name), {})))
        self._commits(repo, now)

    def _node(self, nid, key, kind, basis, at, head, text, data, place, extra=""):
        self.db.execute("insert or replace into node values(?,?,?,?,?,?,?,?,?)", (nid, key, kind, basis, at, head, text, json.dumps(data, ensure_ascii=False), place))
        self.db.execute("insert into hit values(?,?,?)", (nid, key, " ".join(tokens(" ".join((key.split("/")[1], head, text, extra))))))

    def _edge(self, src, rel, dst, place=""):
        self.db.execute("insert into edge values(?,?,?,?)", (src, rel, dst, place))

    def _change(self, key, repo, folder, tree, date, name, files):
        prop = files.get(folder + "/proposal.md") or ""
        drawn = recall.parse(files.get("%s/%s/%s" % (recall.DIR, name, recall.DRAWN)))
        said = recall.parse(files.get("%s/%s/%s" % (recall.DIR, name, recall.SAID)))
        try:
            meta = json.loads(files.get("%s/%s/%s" % (recall.DIR, name, recall.META)) or "{}")
        except ValueError:
            meta = {}
        title = textutil.parse_title(prop) or name
        self.db.execute("insert into change_ values(?,?,?,?,?,?,?,?)", (key, repo.short, name, folder, tree, title, date, 1 if meta.get("talk") else 0))
        for doc in DOCS:
            path = "%s/%s" % (folder, doc)
            for i, (head, a, b, body) in enumerate(passages(files.get(path)), 1):
                self._node("%s:%s:%d" % (key, doc, i), key, "문서", "적힘", date, head, textutil.mask(body), {}, "%s:%d-%d" % (path, a, b), title)
        n = recall.tries(drawn)
        for rows, basis, fname in ((said, "적힘", recall.SAID), (drawn, "정리", recall.DRAWN)):
            for line, r in enumerate(rows, 1):
                nid = "%s:%s" % (key, r.get("id") or "%s%d" % (fname[0], line))
                data = {k: r[k] for k in ("why", "guess", "end", "answer", "quote", "why_quote", "src", "after") if r.get(k)}
                if n.get(r.get("id"), 0) > 1 or any(r.get("id") in (x.get("after") or []) and x["kind"] == "시도" for x in drawn) and r["kind"] == "시도":
                    data["nth"] = n[r["id"]]
                self._node(nid, key, r["kind"], basis, r.get("at") or date, "", r["text"], data, "%s/%s/%s:%d" % (recall.DIR, name, fname, line),
                           " ".join(str(data.get(k) or "") for k in ("why", "guess", "answer", "quote")) + " " + title)
                for x in r.get("after") or []:
                    self._edge(nid, "뒤", "%s:%s" % (key, x))
                for x in r.get("about") or []:
                    self._edge(nid, "다룸", x)
        for path, text in files.items():
            m = re.match(re.escape(folder) + r"/specs/([^/]+)/spec\.md$", path)
            if m:
                d = specmerge.parse(text)
                for item in [x["name"] for x in d["ops"] if x.get("name")] + [x["id"] for x in d["items"] if x["kind"] != "entity"]:
                    self._edge(key, "고침", "%s#%s" % (m.group(1), item), path)
        got = prior.parse(files.get(folder + "/design.md"), prior.DESIGN_HEAD) or prior.parse(files.get(folder + "/record.md"))
        for x in (got or {}).get("prior") or []:
            if x["verdict"] in ("keep", "extend", "replace"):
                self._edge(key, prior.KO[x["verdict"]], "%s/%s" % (x.get("repo") or repo.short, x["name"]), folder + "/design.md")

    def _commits(self, repo, now):
        """병합 커밋이 데려온 커밋과 파일 — 가지 이름의 끝이 change 이름과 같은 병합만(코드 · 스펙 그래프의 「바꿈」 간선과 같은 규칙)."""
        db = self.db
        done = {r[0] for r in db.execute("select distinct place from edge where rel = '병합'")}
        for line in repo.git("log", "--merges", "--format=%H%x09%P%x09%s", repo.head).split("\n"):
            sha, _, rest = line.partition("\t")
            parents, _, subject = rest.partition("\t")
            m = re.match(r"Merge (?:branch|pull request) .*?(?:/|')([\w.\-]+?)'?(?: into .*)?$", subject)
            key = "%s/%s" % (repo.short, m.group(1)) if m else ""
            if key not in now or sha in done or len(parents.split()) != 2 or " into " in subject:
                continue
            a, b = parents.split()
            self._edge(key, "병합", repo.short, sha)
            for f in repo.git("diff", "--name-only", "%s...%s" % (a, b)).split("\n"):
                if f and not f.startswith(("openspec/changes/", recall.DIR + "/")):
                    self._edge(key, "바꿈 파일", f, sha)
            for rec in repo.git("log", "--no-merges", "--format=%H%x1f%cI%x1f%B%x1e", "%s..%s" % (a, b)).split("\x1e"):
                part = rec.strip().split("\x1f")
                if len(part) == 3:
                    self._edge(key, "커밋", part[0], sha)
                    self._commit(key, repo, part)

    def _commit(self, key, repo, part):
        body = "\n".join(x for x in part[2].strip().splitlines() if not x.startswith("Co-Authored-By:"))
        nid = "%s:commit:%s" % (key, part[0][:10])
        if not self.db.execute("select 1 from node where id = ?", (nid,)).fetchone():
            self._node(nid, key, "커밋", "적힘", part[1], "", textutil.mask(body)[:1500], {}, "커밋 %s" % part[0][:10])

    # ---- 찾기 ----

    def _find(self, question, keys=None, limit=200):
        toks = list(dict.fromkeys(tokens(textutil.mask(question))))[:80]
        if not toks:
            return []
        sql, args = "select id, key, bm25(hit) from hit where hit match ?", [" OR ".join('"%s"' % t for t in toks)]
        if keys is not None:
            sql += " and key in (%s)" % ",".join("?" * len(keys))
            args += list(keys)
        return [(i, k, -s) for i, k, s in self.db.execute(sql + " order by bm25(hit) limit ?", args + [limit])]

    def _keys_about(self, about):
        """파일 · 파일:줄 · 스펙 · 스펙#항목 · change → (이어진 change 들, 무엇으로 이었는지)."""
        db, name = self.db, about.strip().strip("`")
        for short, repo in self.repos.items():
            m = re.match(r"(.+?):(\d+)$", name)
            if m and repo.git("cat-file", "-t", "%s:%s" % (repo.head, m.group(1))).strip() == "blob":
                sha = repo.git("blame", "-l", "-s", "-L", "%s,%s" % (m.group(2), m.group(2)), repo.head, "--", m.group(1)).split(" ")[0].lstrip("^")
                got = [k for (k,) in db.execute("select distinct src from edge where rel = '커밋' and dst = ?", (sha,))]
                if got:
                    return got, "그 줄을 마지막으로 고친 커밋 %s" % sha[:10]
                name = m.group(1)
        cap, _, item = name.partition("#")
        rows = [(k, w) for k, w in db.execute("select src, dst from edge where rel = '고침'") if w.split("#", 1)[0] == cap and (not item or w.split("#", 1)[1] == item)]
        if rows:
            return list(dict.fromkeys(k for k, _ in rows)), "그 스펙을 더하거나 고친 change"
        got = [k for (k,) in db.execute("select distinct src from edge where rel = '바꿈 파일' and (dst = ? or dst like ?)", (name, "%/" + name.replace("%", "")))]
        if got:
            return got, "그 파일을 바꾼 change"
        k = self.key(name)
        return ([k], "") if k else ([], "")

    def key(self, name):
        rows = [k for (k,) in self.db.execute("select key from change_ where key = ? or name = ?", (name, name.split("/")[-1]))]
        return rows[0] if len(rows) == 1 or name in rows else ""

    def _row(self, nid, score=None):
        i, key, kind, basis, at, head, text, data, place = self.db.execute("select * from node where id = ?", (nid,)).fetchone()
        r = {"change": key, "kind": kind, "basis": basis, "at": (at or "")[:16], "text": text, "place": place, **json.loads(data)}
        if head:
            r["head"] = head
        r.pop("after", None)
        return r

    def _head(self, key):
        k, title, date, talk = self.db.execute("select key, title, date, talk from change_ where key = ?", (key,)).fetchone()
        return {"key": k, "title": title, "done": date, "talk": "작업 대화의 까닭 · 시도 기록 있음" if talk else "문서 · 코드 변경 기록만 찾음 — 시도와 방향 전환은 빠졌을 수 있음"}

    def why(self, question, change="", about=""):
        """질문에 맞는 대목들. 없으면 ok=False. 까닭이 정말 적혀 있는지는 읽는 쪽이 본다."""
        keys, how = None, ""
        if about:
            keys, how = self._keys_about(about)
            if not keys:
                return self._none("「%s」를 만들거나 고친 일 중에 끝난 일을 찾지 못했어요." % about[:80])
        if change:
            k = self.key(change)
            if not k:
                return self._none("끝난 일 중에 「%s」가 없으니 이름과 일이 끝났는지 확인해 주세요." % change[:80], unknown_change=True)
            keys = [k]
        hits = self._find(question, keys)
        if not hits and keys:                             # 「이 줄은 왜 이래?」처럼 겹치는 낱말이 없어도 어느 일인지는 안다 — 늦은 일부터 통째로
            hits = [(i, k, 0) for i, k in self.db.execute("select n.id, n.key from node n join change_ c on c.key = n.key where n.key in (%s) order by c.date desc, n.at"
                                                          % ",".join("?" * len(keys)), keys)]
        if not hits:
            return self._none(NONE_SAY)
        score = {}
        for _, k, s in hits:                              # change 하나의 점수 = 가장 맞는 대목 셋의 합
            score.setdefault(k, []).append(s)
        whole = sorted(score, key=lambda k: -sum(score[k][:3]))
        sharp = list(dict.fromkeys(k for i, k, _ in hits if _is_record(i)))       # 꼭 맞는 기록 한 줄이 있는 change — 긴 문서를 가진 다른 change 에 밀리지 않게
        order = sorted(whole, key=lambda k: -sum(1 / (r.index(k) + 1) for r in (whole, sharp) if k in r))
        more, order, shown = order[TOP_CHANGES:TOP_CHANGES + MORE], order[:TOP_CHANGES], []
        for (docs, records), k in zip(SHOW, order):
            mine = [i for i, _, _ in self._find(question, [k], 200)] or [i for i, x, _ in hits if x == k]
            shown += [i for i in mine if not _is_record(i)][:docs] + [i for i in mine if _is_record(i)][:records]
        first = order[0]
        line = [i for i, _, _ in self._find(question, [first], 200) if _is_record(i)][:TIMELINE]
        line += [i for i, in self.db.execute("select id from node where key = ? and kind not in ('문서', '커밋') order by at", (first,)) if i not in line][:TIMELINE - len(line)]
        out = {"ok": True, "question": question, "changes": [self._head(k) for k in order], "found": [self._row(i) for i in shown],
               "steps": sorted((self._row(i) for i in line if i not in shown), key=lambda r: r["at"]),
               "more": [{k: v for k, v in self._head(x).items() if k != "talk"} for x in more], "basis": {k: r.head[:10] for k, r in self.repos.items()}}
        if how:
            out["linked_by"] = how
        return out

    @staticmethod
    def _none(say, **kw):
        return dict({"ok": False, "say": say, "changes": [], "found": [], "steps": []}, **kw)

    def status(self):
        q = lambda s: self.db.execute(s).fetchone()[0]    # noqa: E731
        return {"changes": q("select count(*) from change_"), "with_talk": q("select count(*) from change_ where talk = 1"),
                "nodes": dict(self.db.execute("select kind || ' · ' || basis, count(*) from node group by 1")), "edges": dict(self.db.execute("select rel, count(*) from edge group by 1")),
                "head": {k: r.head[:10] for k, r in self.repos.items()}, "db": os.path.join(home(), "recall.db")}


def _body(r):
    """절 제목은 앞에 따로 보이므로 본문 첫 줄의 제목은 뺀다."""
    first, _, rest = r["text"].partition("\n")
    return rest if r.get("head") and rest and first.lstrip("# ").strip() == r["head"].strip() else r["text"]


def to_md(got):
    """화면 · 채팅에 보이는 글 — 말마다 어디서 왔는지와 적힘 · 정리 · 짐작을 붙인다."""
    if not got.get("ok"):
        return got.get("say") or NONE_SAY
    out = ["### 「%s」 — 찾은 기록" % got["question"], ""]
    out += ["- **%s** %s (%s 끝남 · %s)" % (c["key"], c["title"], c["done"], c["talk"]) for c in got["changes"]]
    if got.get("linked_by"):
        out.append("- 이음: " + got["linked_by"])
    for title, rows in (("질문과 가장 맞는 부분", got["found"]), ("시간순으로 보는 작업 과정", got["steps"])):
        if rows:
            out += ["", "#### " + title, ""]
        for r in rows:
            nth = " · %d번째 시도" % r["nth"] if r.get("nth") else ""
            end = " → %s" % r["end"] if r.get("end") else ""
            out.append("- **%s**%s%s · %s · %s" % (r["kind"], nth, end, r["at"].replace("T", " "), " ".join((r["head"] + " — " if r.get("head") else "").split() + _body(r).split())))
            for k, ko in (("why", "적힌 까닭"), ("guess", "짐작(기록에 없음)"), ("answer", "답"), ("quote", "원문")):
                if r.get(k):
                    out.append("  - %s: %s" % (ko, r[k]))
            out.append("  - 근거(%s): `%s`%s" % ({"적힘": "원문 그대로", "정리": "작업 대화 AI 정리 · 인용 확인"}[r["basis"]], r["place"], " · " + r["src"] if r.get("src") else ""))
    return "\n".join(out)
