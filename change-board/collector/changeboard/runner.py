"""한 번 돌기: 잠금 → 모으기 → 스냅숏 → (바뀌었으면) 시트."""
import hashlib
import json
import os
import socket
import time

from . import config, events, filelock, issues, people, queues, roles, VERSION
from .actions import Ops
from .core import collect, iso
from .github import GitHub, RemoteStore
from .sheet import SheetSync, TAB_REVIEWERS, TAB_STATS, load_json, make_client, save_json
from .privacy import redact
from .sheet import TAB_THROUGHPUT   # (v1.21) 처리 현황
from . import throughput   # (v1.21) 처리 현황 — 일별 · 주별
from . import discard   # (v1.8.1) 버림 · 끝난 작업 트리 지우기
from . import scout   # (v1.14) 조사
from . import localevents   # (v1.22) 로컬 사건 길
from . import reqledger   # (v1.20) 요청 장부 · 「요청」 탭
from . import links   # (v1.23) 영업 연결 · 「연결」 탭
from . import releases   # (CS) 릴리즈 탭
from . import progress   # (v1.26) 작업 진행 — 훅이 쓴 진행 파일
from . import previews   # 그림 미리보기 — 드라이브 그림을 못 받는 브라우저에 보일 작은 사본
from . import atlas   # (v1.29) 아키텍처 현황 — 만드는 일은 collector/atlas.py
from . import waits   # (v1.30) change 사이의 기다림
from . import effort   # (v1.43) 예상 시간 · 모델과 생각 깊이 — 장부 · 두 탭 · 걸린 시간 재기 깨우기
from . import values   # (v1.32) 비즈니스 가치 — 장부 · 「가치」 탭 · 채점기 깨우기
from . import constitution   # (v1.35) 저장소마다의 원칙 — 「컨스티튜션」 탭
from . import localdash, prompts   # (v1.39) 프롬프트 · 이 컴퓨터의 대시보드가 읽는 사본
from . import journal   # 저널의 소식
from . import opinions, seats   # (v1.47) 저널의 반응 · 의견 — 장부 · 쓰는 자리
from . import questions   # (v1.31) 작업자의 물음 — 승인 요청에 올리기 · 추천안으로 자동 진행


class Log:
    def __init__(self, path=None, echo=False):
        self.path = path or config.LOG_FILE
        self.echo = echo
        self._trim(self.path)
        self._trim(config.LAUNCHD_OUT)

    @staticmethod
    def _trim(path):
        """크기 제한: 넘으면 끝 부분만 남긴다."""
        try:
            if os.path.getsize(path) > config.LOG_MAX_BYTES:
                with open(path, "rb") as f:
                    f.seek(-config.LOG_KEEP_BYTES, os.SEEK_END)
                    tail = f.read()
                nl = tail.find(b"\n")
                with open(path, "wb") as f:
                    f.write("...(앞부분 지움)\n".encode("utf-8") + (tail[nl + 1:] if nl >= 0 else tail))
        except OSError:
            pass

    def __call__(self, msg):
        line = "%s %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), redact(msg))
        if self.echo:
            print(line)
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except OSError:
            pass


def host_name():
    return socket.gethostname().split(".")[0]


def data_hash(changes, docs_by_key):
    """generatedAt 을 뺀 내용 지문 — 같으면 시트에 쓰지 않는다."""
    blob = json.dumps([changes, sorted(docs_by_key.items())], ensure_ascii=False, sort_keys=True)
    return hashlib.sha1(blob.encode("utf-8")).hexdigest()


def process_events(repos, changes, client, sheet_info, gh, log, now, ops=None, gate=None):
    """2단계: 「받은 사건」 읽기 → 진행 중인 accept 한 걸음 · 새 줄 처리 → hold · action 표시. → (시트에 쓸 것, 통계)."""
    rows, sales_rows = None, None
    sid = (sheet_info or {}).get("spreadsheetId")
    if client is not None and sid:
        try:
            rows = events.read_rows(client, sid)
        except Exception as e:   # 시트를 못 읽어도 진행 중인 accept 는 민다
            log("받은 사건 읽기 실패: %s" % (str(e)[:300]))
        try:        # (v1.23) 「영업 받은 사건」 — 탭이 아직 없거나 못 읽으면 건너뜀(공장 탭 처리는 그대로)
            sales_rows = events.read_rows(client, sid, events.TAB_SALES_EVENTS)
        except Exception as e:
            log("영업 받은 사건 읽기 실패: %s" % (str(e)[:300]))
    writes, n_new, ok = [], 0, rows is not None or not sid      # 시트를 아직 연결하지 않았으면 로컬 길이 전부다 · ok = 이 회차에 온 답을 모두 처리함(v1.31 자동 진행이 봄)
    try:       # (v1.22) 로컬 사건 길 — 이 맥 파일의 줄도 시트 줄과 같은 처리기로
        local = localevents.read(now)
    except Exception as e:
        local = []
        log("로컬 사건 읽기 실패: %s" % (str(e)[:200]))
    with events.ActionsLock():
        proc = events.Processor(repos, changes, ops=ops or Ops(gh=gh, log=log), now=now, log=log, gate=gate)
        before = len(proc.events["processed"])
        try:
            writes = proc.run(rows, local=local, sales_rows=sales_rows)
        except Exception as e:
            ok = False
            log("사건 처리 실패: %s" % (str(e)[:300]))
        ok = ok and proc.answers_ok
        n_new = len(proc.events["processed"]) - before
        proc.save()
        proc.annotate(changes)
    try:
        localevents.prune(now)
    except Exception as e:
        log("로컬 사건 정리 실패: %s" % (str(e)[:200]))
    return writes, {"rows": None if rows is None else len(rows), "new": n_new, "writes": len(writes), "ok": ok}


def talk_step(changes, repos, now, log, client, sheet_info, sheet_state, gate):
    """(v1.47) 저널의 반응 · 의견 한 회차 → 「저널 의견」 탭의 줄. 시트 탭은 켰을 때만 만들고 읽는다(sheet.json journal_opinions).
    켜지 않아도 카드의 의견은 받는다(역할이 있는 사람은 「받은 사건」에 쓸 수 있다)."""
    sid, seat = (sheet_info or {}).get("spreadsheetId"), None
    want, was = seats.on(sheet_info), bool((sheet_state.get("seats") or {}).get("on"))
    if client is not None and sid and (want or was):
        try:
            owner = SheetSync(client, sheet_state, log)._owner(sid)
            seat = seats.Seats(client, sid, sheet_state, owner, sheet_info.get("domain") or config.DOMAIN, log)
            seat.st["on"] = True
            seat.read()
        except Exception as e:      # 시트를 못 읽어도 이미 받은 의견은 이어 간다
            seat = None
            log("의견 자리를 읽지 못함: %s" % str(e)[:200])
    opinions.cycle(changes, repos, now, log, gate, seat.lines if seat else ())
    if seat:
        try:
            seat.finish(open_new=want)
            if not want:            # 끔 — 마지막으로 받은 뒤 두 탭을 지운다(장부는 남는다)
                log("저널 의견 끔 — 탭 %d개를 지움" % seat.drop())
                sheet_state.pop("seats", None)
                (sheet_state.get("tabs") or {}).pop(opinions.TAB, None)
        except Exception as e:
            log("의견 자리 정리 실패: %s" % str(e)[:200])
    return opinions.rows(opinions.load(), now)


def take_facts(changes, docs_by_key):
    """(v1.13) core 가 붙인 사실(_facts)을 떼어 {key: 사실} — 흔적 카드(작업 트리가 사라진 버린 change)는 「문서」 행으로 만든다."""
    out = {}
    for c in changes:
        f = c.pop("_facts", None)
        out[c["key"]] = f if f is not None else people.facts_from_rows(docs_by_key.get(c["key"]))
    return out


def people_step(repos, changes, facts, cache, now, log, sheet_state, type_cells=None, roles_people=None, qa=None):
    """(v1.13) 유형 · 요청자 · 재작업 · 검수자 평가 · 영상 통계. change 마다 type · typeFrom · requester · rework 를 붙이고
    → (스냅숏에 더할 것 {"stats", "reviewers"}, 시트 두 탭의 줄 {"통계", "검수자 평가"}).
    type_cells = 「변경」 「유형」 칸을 읽은 것(시트를 쓰는 회차만 — 없으면 지난번 사람이 고른 값을 그대로 씀)."""
    overrides = sheet_state.setdefault("typeOverrides", {})
    if type_cells is not None:
        changed = people.sheet_type_changes(type_cells, sheet_state.get("typesWritten") or {}, overrides)
        if changed:
            log("시트에서 고른 유형: %d건(%s)" % (len(changed), ", ".join(changed[:5])))
    file_types = people.load_types()
    for c in changes:
        f = facts.get(c["key"]) or {}
        c["type"], c["typeFrom"] = people.resolve_type(c["key"], f.get("typeLine"), overrides, file_types)
    hist = people.load_history()
    if people.record_history(hist, changes, facts, now):
        save_json(people.stages_file(), hist)
    names = people.Names(roles_people)
    evs = list(((load_json(config.events_file(), {}) or {}).get("processed") or {}).values())
    reqs = (load_json(config.requests_file(), {}) or {}).get("requests") or {}
    commits = people.FolderCommits(cache, repos, log=log)
    ctx = people.Context(events=evs, inbox=people.load_inbox(), requests=reqs, qa=qa, names=names,
                         chat=people.chat_accepts(repos, cache, now, log), commits=commits, hist=hist, now=now)
    entries = [people.change_entry(c, facts.get(c["key"]), ctx) for c in changes]
    commits.prune()
    ledger = people.load_ledger()
    if people.update_ledger(ledger, entries, now):
        save_json(people.ledger_file(), ledger)
    # (v1.15) 같은 이슈 장부(follows.json) — 깨졌으면 로그만 남기고 없는 것으로(proposal 의 고치는 change 줄은 그대로 셈)
    allents = people.all_entries(ledger, names, follows=issues.load_follows(log=log))
    by = {e["key"]: e for e in allents}
    for c in changes:
        e = by.get(c["key"]) or {}
        c["requester"] = e.get("requester")
        c["rework"] = len(issues.counted(e.get("rounds")))      # 사슬의 「→ 뿌리」 줄은 뿌리에서 셈
    reviewers = people.reviewer_stats(allents, now, names)
    snap = {"stats": allents, "reviewers": reviewers}
    rows = {TAB_STATS: people.stats_rows(allents), TAB_REVIEWERS: people.reviewer_rows(reviewers)}
    # (v1.21) 처리 현황 — 일별 · 주별. 못 해도 통계 두 탭은 그대로(그 탭은 건드리지 않음)
    try:
        tp = throughput.build(allents, hist, qa, evs, now)
        snap["throughput"] = tp
        rows[TAB_THROUGHPUT] = throughput.rows(tp)
    except Exception as e:
        log("처리 현황 실패: %r" % (e,))
    return snap, rows


def run_once(repos, gh=None, sheet_client=None, use_sheet=True, force_gh=False, log=None, now=None, ops=None):
    config.ensure_dirs()
    log = log or Log()
    lockf = filelock.open_lock(config.LOCK_FILE)
    try:
        filelock.lock(lockf, blocking=False)
    except OSError:
        lockf.close()
        log("앞 회차가 아직 도는 중 — 건너뜀")
        return None
    try:
        t0 = time.time()
        now = now or t0
        cache = load_json(config.CACHE_FILE, {})
        if cache.get("version") != 1:
            cache = {"version": 1}
        gh = gh or GitHub()
        store = RemoteStore(gh, cache, log)
        changes, docs_by_key, stats = collect(repos, cache, store, now=now, log=log, force_gh=force_gh)
        try:
            prompts.save(docs_by_key)              # (v1.39) 이 컴퓨터의 대시보드가 읽는 사본
            localdash.save_docs(docs_by_key)
        except OSError as e:
            log("프롬프트 사본을 쓰지 못함: %s" % e)
        discard.merge(changes, docs_by_key, now)   # (v1.8.1) 버린 change 는 작업 트리가 사라져도 「버림」에 30일
        facts = take_facts(changes, docs_by_key)   # (v1.13) 사람 · 유형 · 재작업 · 영상 통계의 재료(스냅숏에는 싣지 않음)
        # (v1.26) 작업 진행 — 훅 색인을 쓰고 진행 파일을 change 마다 요약(시트를 쓰는 보통 회차만 새 사진을 드라이브에 묶어 올림)
        moves = None                      # (v1.44) 일한 시간의 재료 — 못 읽은 회차는 None
        try:
            moves = progress.cycle(changes, repos, now, log, upload=use_sheet, docs=docs_by_key)
        except Exception as e:     # 진행이 안 돼도 나머지는 그대로
            log("작업 진행 실패: %r" % (e,))
            for c in changes:
                c.setdefault("progress", None)
        t_collect = time.time() - t0
        store.prune()
        collected_at = iso(now)
        client, sheet_info, ev_writes, ev_stats = None, None, [], None
        people_roles, type_cells, talk = None, None, None
        sheet_state = load_json(config.SHEET_STATE_FILE, {})
        if use_sheet:
            sheet_info = load_json(config.SHEET_FILE, None)
            linked = bool(sheet_client) or localdash.google_linked() or bool(sheet_info)
            if linked:        # 구글을 아직 연결하지 않았으면 조용히 이 컴퓨터의 대시보드만 쓴다
                try:
                    client = sheet_client or make_client()
                except Exception as e:
                    log("시트 클라이언트 실패: %s" % (str(e)[:300]))
            # (v1.3) 「역할」 탭 — 누가 무엇을 할 수 있는지(비었거나 못 읽으면 owners.json)
            owners = events.load_owners()
            gate, parsed = roles.load_gate(client, (sheet_info or {}).get("spreadsheetId"), owners)
            people_roles = parsed["people"] if parsed is not None else None
            # (v1.30) 기다림 — 조건이 이뤄진 것을 먼저 풀어, 같은 회차의 Accept 가 풀린 기다림에 막히지 않게
            try:
                waits.cycle(changes, now, log)
            except Exception as e:
                log("기다림 처리 실패: %r" % (e,))
            # 2단계 — 받은 사건(시트를 쓰는 회차에만: --no-sheet 수동 실행은 PR · 저장소를 건드리지 않는다)
            ev_writes, ev_stats = process_events(repos, changes, client, sheet_info, gh, log, now, ops=ops, gate=gate)
            # (v1.31) 작업자의 물음 — 이 회차에 온 사람의 답을 먼저 처리한 뒤에(마감 직전 답이 이긴다). 못 읽은 회차에는 진행하지 않는다
            try:
                hold_file = load_json(config.holds_file(), {}) or {}
                questions.cycle(changes, now, log, holds=hold_file.get("holds") or {}, heard=ev_stats["ok"], released=hold_file.get("released") or {})
            except Exception as e:
                log("물음 처리 실패: %r" % (e,))
            # (v1.47) 저널의 반응 · 의견 — 자리에서 받기(켰을 때만) · 승인 요청으로 잇기 · AI 답은 뒤에서
            try:
                talk = talk_step(changes, repos, now, log, client, sheet_info, sheet_state, gate)
            except Exception as e:
                log("저널 의견 처리 실패: %r" % (e,))
            # (v1.8.1) 14일 넘은 보관본 지우기 · 저장소마다 끝난 작업 트리 최근 N개만(--no-sheet 수동 실행은 건드리지 않음)
            discard.cycle(repos, changes, now, log)
            # (v1.13) 「변경」 「유형」 칸 — 사람이 고른 값(수집기가 쓴 값과 다르면)
            sid = (sheet_info or {}).get("spreadsheetId")
            if client is not None and sid and sheet_state.get("spreadsheetId") == sid:
                try:
                    type_cells = SheetSync(client, sheet_state, log).read_type_cells(sid)
                except Exception as e:
                    log("유형 칸 읽기 실패: %s" % (str(e)[:300]))
        else:
            events.annotate(changes)
            questions.link(changes, queues.load(queues.ASKS))
        # (v1.8) 승인 요청 · 질문 — 받은 사건 처리(answer · qa-ack)가 고친 뒤의 것을 이 회차에 시트로
        try:
            qd = queues.read_all()
        except Exception as e:
            log("승인 요청 · 질문 읽기 실패: %s" % (str(e)[:300]))
            qd = None
        queue_rows = {"승인 요청": queues.ask_rows(qd[queues.ASKS], qd[queues.QA]), "질문": queues.qa_rows(qd[queues.QA])} if qd else None
        # (v1.13) 유형 · 요청자 · 재작업 · 검수자 평가 · 영상 통계(못 해도 나머지는 그대로)
        people_snap, people_rows = {}, None
        try:
            people_snap, people_rows = people_step(repos, changes, facts, cache, now, log, sheet_state, type_cells=type_cells,
                                                   roles_people=people_roles, qa=qd[queues.QA] if qd else None)
        except Exception as e:
            log("사람 통계 실패: %r" % (e,))
            for c in changes:
                c.setdefault("type", None)
                c.setdefault("typeFrom", None)
                c.setdefault("requester", None)
                c.setdefault("rework", None)
        # (2026-12-30) 저널의 소식 — 단계 기록을 고친 뒤에. 못 하면 빈칸이고, 화면은 빈칸을 싣지 않는다
        try:
            journal.cycle(changes, repos, now, log)
        except Exception as e:
            log("저널 소식 만들기 실패: %r" % (e,))
        save_json(config.CACHE_FILE, cache)
        snapshot = {"version": 1, "generatedAt": collected_at, "host": host_name(), "changes": changes}
        snapshot.update(people_snap)
        if qd:
            snapshot["asks"] = queues.public(queues.ASKS, qd[queues.ASKS], qd[queues.QA])
            snapshot["qa"] = queues.public(queues.QA, qd[queues.QA])
        # (v1.14) 조사 — 채택이 change 로 이어졌는지 고친 뒤 「조사」 탭 · 스냅숏
        try:
            sd = scout.cycle(now)
        except Exception as e:
            log("조사 읽기 실패: %s" % (str(e)[:300]))
            sd = None
        if sd is not None:
            queue_rows = dict(queue_rows or {}, **{scout.TAB: scout.rows(sd, now)})
            snapshot["scout"] = scout.public(sd, now)
        # (v1.20) 요청 장부 — 대시보드 · 채팅 · 음성 요청과 만든 change(「요청」 탭 · 스냅숏). 못 읽은 회차는 탭을 건드리지 않는다
        try:
            rq = reqledger.cycle(now, names=people.Names(people_roles))
        except Exception as e:
            log("요청 장부 읽기 실패: %s" % (str(e)[:300]))
            rq = None
        if rq is not None:
            queue_rows = dict(queue_rows or {}, **{reqledger.TAB: rq})
            snapshot["requests"] = reqledger.public(rq)
        # (v1.23) 영업 연결 — proposal 연결 줄이 있는 change 를 「연결」 탭 · 스냅숏 links 로(영업 비서 폴러가 읽음)
        try:
            queue_rows = dict(queue_rows or {}, **{links.TAB: links.rows(changes)})
            snapshot["links"] = links.public(changes)
            queue_rows = dict(queue_rows, **{releases.TAB: releases.rows(changes)})     # (CS) 릴리즈 탭
            snapshot["releases"] = releases.public(changes)
        except Exception as e:
            log("영업 연결 만들기 실패: %s" % (str(e)[:300]))
        # (v1.29) 아키텍처 — 상태 파일 하나를 읽어 비추기만 한다(저장소 · 그래프는 만지지 않음)
        try:
            at = atlas.rows(repos, now)
            queue_rows = dict(queue_rows or {}, **{atlas.TAB: at})
            snapshot["atlas"] = atlas.public(at)
        except Exception as e:
            log("아키텍처 현황 만들기 실패: %s" % (str(e)[:300]))
        # (v1.35) 컨스티튜션 — 저장소의 파일(없으면 보드의 초안)을 읽어 비추기만 한다
        try:
            cr = constitution.rows(repos, before=(load_json(config.SNAPSHOT_FILE, {}) or {}).get("constitutions"))      # git 을 못 읽은 저장소는 앞 회차 값
            queue_rows = dict(queue_rows or {}, **{constitution.TAB: cr})
            snapshot["constitutions"] = constitution.public(cr)
        except Exception as e:
            log("컨스티튜션 읽기 실패: %s" % (str(e)[:300]))
        # (v1.32) 비즈니스 가치 — 단계 · 끝난 때 · 참여자를 장부에 맞추고 「가치」 탭으로. 채점은 따로 띄운 도구가 한다(이 회차는 기다리지 않음)
        if use_sheet:
            try:
                vr = values.cycle(changes, people_snap.get("stats") or [], now, log)
                queue_rows = dict(queue_rows or {}, **{values.TAB: vr})
                snapshot["values"] = values.public(vr)
            except Exception as e:
                log("비즈니스 가치 처리 실패: %s" % (str(e)[:300]))
            # (v1.43) 예상 시간 — 단계 · 구현 끝을 장부에 맞추고 두 탭으로. 걸린 시간 재기 · 식 다시 맞추기는 따로 띄운 도구가 한다
            try:
                er = effort.cycle(people_snap.get("stats") or [], now, log, repos, stages={c["key"]: c.get("stage") for c in changes}, events=moves,
                                  asks=list(qd[queues.ASKS]["items"].values()) if qd else None, qa=qd[queues.QA] if qd else None)
                queue_rows = dict(queue_rows or {}, **er)
                snapshot["effort"] = effort.public(er[effort.TAB], effort.HEADER)
                snapshot["effortFit"] = effort.public(er[effort.TAB_FIT], effort.FIT_HEADER)
            except Exception as e:
                log("예상 시간 처리 실패: %s" % (str(e)[:300]))
        if talk is not None:
            snapshot["talk"] = opinions.public(talk)
        elif not use_sheet and "talk" in (load_json(config.SNAPSHOT_FILE, {}) or {}):
            snapshot["talk"] = load_json(config.SNAPSHOT_FILE, {})["talk"]
        save_json(config.SNAPSHOT_FILE, snapshot, mode=0o644)
        if use_sheet:
            if qd and client is None and not linked:
                questions.shown(qd[queues.ASKS])        # 시트가 없으면 이 컴퓨터의 대시보드에 보인 때
        dh = data_hash(changes, docs_by_key)
        wrote, sheet_url = False, None
        if use_sheet and client is not None:
            try:
                sync = SheetSync(client, sheet_state, log, owners=owners, domain_edit=roles.domain_edit_on(sheet_info),
                                 domain=(sheet_info or {}).get("domain"))
                sheet_info, wrote = sync.sync(sheet_info, changes, docs_by_key, host_name(), collected_at, dh, now=now,
                                              repos=repos, queue_rows=queue_rows, people_rows=people_rows)
                # (v1.3 domain_edit — 꺼져 있으면 넓힌 적이 있을 때만 reader 로 되돌림)
                sync.domain_edit_sync(sheet_info["spreadsheetId"], people_roles, now=now)
                save_json(config.SHEET_FILE, sheet_info)
                if talk is not None and seats.on(sheet_info):       # (v1.47)
                    try:
                        seats.mirror(sync, sheet_info["spreadsheetId"], sheet_state.setdefault("seats", {}), sync._owner(sheet_info["spreadsheetId"]), talk, now)
                    except Exception as e:
                        log("저널 의견 비추기 실패: %s" % (str(e)[:300]))
                sheet_url = sheet_info.get("url")
                if qd:
                    questions.shown(qd[queues.ASKS])        # (v1.31) 시트에 실린 물음만 「보인 때」를 적는다
            except Exception as e:   # 시트가 안 돼도 스냅숏은 남긴다
                log("시트 쓰기 실패: %s" % (str(e)[:300]))
            finally:
                save_json(config.SHEET_STATE_FILE, sheet_state)
            # 그림 미리보기 — 담을 목록이 바뀐 때만 일꾼을 띄운다(이 회차는 기다리지 않음)
            try:
                if qd:                       # 승인 요청을 못 읽은 회차에는 비공개 물음을 가릴 수 없다
                    previews.cycle(changes, repos, now, log, (sheet_info or {}).get("spreadsheetId"), client=sheet_client,
                                   hidden={i for i, a in qd[queues.ASKS]["items"].items() if a.get("private")})
            except Exception as e:
                log("미리보기 실패: %s" % (str(e)[:300]))
            if ev_writes and sheet_info and sheet_info.get("spreadsheetId"):
                try:
                    client.values_batch_update(sheet_info["spreadsheetId"], ev_writes)
                except Exception as e:   # 다음 회차가 다시 쓴다(지금 칸 값과 견줌)
                    log("받은 사건 결과 쓰기 실패: %s" % (str(e)[:300]))
        took = time.time() - t0
        ev_txt = ""
        if ev_stats and (ev_stats["new"] or ev_stats["writes"]):
            ev_txt = " · 받은 사건 새 %d · 결과 씀 %d" % (ev_stats["new"], ev_stats["writes"])
        log("수집 %d건 · %.2f초(모으기 %.2f) · GitHub %s · git 다시 읽은 작업 트리 %d · 시트 %s%s" % (
            len(changes), took, t_collect, ",".join(stats["ghFetched"]) or "캐시", stats.get("gitScans", 0),
            "씀" if wrote else "그대로", ev_txt))
        return {"changes": changes, "stats": stats, "took": took, "wroteSheet": wrote, "sheetUrl": sheet_url,
                "dataHash": dh, "version": VERSION, "events": ev_stats}
    finally:
        filelock.unlock(lockf)
        lockf.close()
