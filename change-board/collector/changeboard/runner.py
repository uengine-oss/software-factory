"""한 번 돌기: 잠금 → 모으기 → 스냅숏 → (바뀌었으면) 시트."""
import hashlib
import json
import os
import socket
import time

from . import config, events, filelock, queues, roles, VERSION
from .actions import Ops
from .core import collect, iso
from .github import GitHub, RemoteStore
from .sheet import SheetSync, load_json, make_client, save_json
from .privacy import redact
from . import discard   # (v1.8.1) 버림 · 끝난 작업 트리 지우기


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
    rows = None
    sid = (sheet_info or {}).get("spreadsheetId")
    if client is not None and sid:
        try:
            rows = events.read_rows(client, sid)
        except Exception as e:   # 시트를 못 읽어도 진행 중인 accept 는 민다
            log("받은 사건 읽기 실패: %s" % (str(e)[:300]))
    writes, n_new = [], 0
    with events.ActionsLock():
        proc = events.Processor(repos, changes, ops=ops or Ops(gh=gh, log=log), now=now, log=log, gate=gate)
        before = len(proc.events["processed"])
        try:
            writes = proc.run(rows)
        except Exception as e:
            log("사건 처리 실패: %s" % (str(e)[:300]))
        n_new = len(proc.events["processed"]) - before
        proc.save()
        proc.annotate(changes)
    return writes, {"rows": None if rows is None else len(rows), "new": n_new, "writes": len(writes)}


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
        discard.merge(changes, docs_by_key, now)   # (v1.8.1) 버린 change 는 작업 트리가 사라져도 「버림」에 30일
        t_collect = time.time() - t0
        store.prune()
        save_json(config.CACHE_FILE, cache)
        collected_at = iso(now)
        client, sheet_info, ev_writes, ev_stats = None, None, [], None
        if use_sheet:
            sheet_info = load_json(config.SHEET_FILE, None)
            try:
                client = sheet_client or make_client()
            except Exception as e:
                log("시트 클라이언트 실패: %s" % (str(e)[:300]))
            # (v1.3) 「역할」 탭 — 누가 무엇을 할 수 있는지(비었거나 못 읽으면 owners.json)
            owners = events.load_owners()
            gate, parsed = roles.load_gate(client, (sheet_info or {}).get("spreadsheetId"), owners)
            people = parsed["people"] if parsed is not None else None
            # 2단계 — 받은 사건(시트를 쓰는 회차에만: --no-sheet 수동 실행은 PR · 저장소를 건드리지 않는다)
            ev_writes, ev_stats = process_events(repos, changes, client, sheet_info, gh, log, now, ops=ops, gate=gate)
            # (v1.8.1) 14일 넘은 보관본 지우기 · 저장소마다 끝난 작업 트리 최근 N개만(--no-sheet 수동 실행은 건드리지 않음)
            discard.cycle(repos, changes, now, log)
        else:
            events.annotate(changes)
        # (v1.8) 승인 요청 · 질문 — 받은 사건 처리(answer · qa-ack)가 고친 뒤의 것을 이 회차에 시트로
        try:
            qd = queues.read_all()
        except Exception as e:
            log("승인 요청 · 질문 읽기 실패: %s" % (str(e)[:300]))
            qd = None
        queue_rows = {"승인 요청": queues.ask_rows(qd[queues.ASKS]), "질문": queues.qa_rows(qd[queues.QA])} if qd else None
        snapshot = {"version": 1, "generatedAt": collected_at, "host": host_name(), "changes": changes}
        if qd:
            snapshot["asks"] = queues.public(queues.ASKS, qd[queues.ASKS])
            snapshot["qa"] = queues.public(queues.QA, qd[queues.QA])
        save_json(config.SNAPSHOT_FILE, snapshot, mode=0o644)
        dh = data_hash(changes, docs_by_key)
        wrote, sheet_url = False, None
        if use_sheet and client is not None:
            sheet_state = load_json(config.SHEET_STATE_FILE, {})
            try:
                sync = SheetSync(client, sheet_state, log, owners=owners, domain_edit=roles.domain_edit_on(sheet_info),
                                 domain=(sheet_info or {}).get("domain"))
                sheet_info, wrote = sync.sync(sheet_info, changes, docs_by_key, host_name(), collected_at, dh, now=now,
                                              repos=repos, queue_rows=queue_rows)
                # (v1.3 domain_edit — 꺼져 있으면 넓힌 적이 있을 때만 reader 로 되돌림)
                sync.domain_edit_sync(sheet_info["spreadsheetId"], people, now=now)
                save_json(config.SHEET_FILE, sheet_info)
                sheet_url = sheet_info.get("url")
            except Exception as e:   # 시트가 안 돼도 스냅숏은 남긴다
                log("시트 쓰기 실패: %s" % (str(e)[:300]))
            finally:
                save_json(config.SHEET_STATE_FILE, sheet_state)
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
