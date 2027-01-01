"""등급 0 읽기 — 보드 장부(<상태 폴더>/)를 읽기만 한다.

- 읽는 파일: snapshot.json · asks.json · qa.json · inbox.jsonl · voice-inbox.jsonl · agent-progress/ 의 시각.
- 쓰지 않는다. 경로를 인자로 받지 않는다(도구가 다른 파일을 읽게 만들 수 없음).
- 돌려주는 글은 mask()(수집기 textutil.mask) 를 거친다 — 장부 글에 비밀값 · 메일 · 전화 꼴이 섞여도 소리로 나가지 않게 하는 안전망.
- 결과마다 `summary`(한 문장)를 둔다. 엔진이 이 문장을 바탕으로 짧게 말한다.
"""
from __future__ import annotations

import json
import re
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from . import boardfacts
from .boardspec import HOLD_COL, column_of
from .docs import DOC_NAMES, ChangeDocs, find_sections, sections

CLOSED_STAGES = {"종료", "버림"}
# 공장에서 자주 들리는 로마자 낱말(받아쓰기가 「재미나이」처럼 한글로 옮기는 것을 줄이려는 철자 목록)
BASE_TERMS = ("change", "Accept", "proposal", "spec", "design", "PR", "OpenSpec",
              "Gemini", "GPT", "Claude", "PDF", "Pipecat", "OpenAI")
_LATIN_WORD = re.compile(r"[A-Za-z][A-Za-z0-9.+]*")  # 제목에서 로마자 낱말을 떼어 내는 글자 꼴(뜻 판단 아님)
QA_CLOSED = {"안 함", "확인함", "답함", "끝", "종료"}
LIST_LIMIT = 15  # 도구는 넉넉히 돌려주고 말은 엔진이 줄인다
LIST_MAX = 50
DOC_TEXT_LIMIT = 12000  # 화면 본문(원문 그대로) 한도
ENGINE_TEXT_LIMIT = 6000  # 엔진에 넘기는 본문 한도
PROGRESS_FRESH_MIN = 30

# 가림은 수집기의 것을 그대로 쓴다(collector/changeboard/textutil.mask — 비밀값 · 메일 · 전화).
# 뜻 판단이 아니라 비밀값 · 연락처가 소리로 새지 않게 하는 안전망이다. 두 번째 구현을 만들지 않는다.
from . import collector_path  # noqa: E402,F401
from changeboard.textutil import mask as _mask_text  # noqa: E402


def mask(value: Any) -> Any:
    if isinstance(value, str):
        return _mask_text(value)
    if isinstance(value, list):
        return [mask(v) for v in value]
    if isinstance(value, dict):
        return {k: mask(v) for k, v in value.items()}
    return value


def _cut(text: Any, n: int) -> str:
    s = " ".join(str(text or "").split())
    return s if len(s) <= n else s[: n - 1] + "…"


def _load_json(path: Path) -> Any:
    try:
        with path.open(encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _tail_jsonl(path: Path, limit: int, max_bytes: int = 256 * 1024) -> list[dict]:
    try:
        with path.open("rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - max_bytes))
            raw = f.read()
    except OSError:
        return []
    lines = raw.decode("utf-8", "replace").splitlines()
    if size > max_bytes and lines:
        lines = lines[1:]  # 잘린 첫 줄은 버림
    out = []
    for line in lines[-limit * 4:]:
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if isinstance(d, dict):
            out.append(d)
    return out[-limit:]


def _parse_at(s: Any) -> datetime | None:
    try:
        return datetime.fromisoformat(str(s))
    except (TypeError, ValueError):
        return None


VALUES_OFF_SAY = "비즈니스 가치 점수는 이 접속에서 볼 수 없어요."


class Board:
    """장부 폴더 하나를 읽는 도구 묶음. now 는 시험에서 시각을 고정하려고 받는다."""

    def __init__(self, state_dir: Path, now=None, repos_file: Path | None = None):
        self.state_dir = Path(state_dir)
        self.docs = ChangeDocs(repos_file)
        self._now = now or (lambda: datetime.now().astimezone())
        self.hide_values = False  # 이름 붙은 현장 접속 키 — 가치 점수를 어느 답에도 싣지 않는다(tools.py · boardview.install 이 켠다)

    # ---- 원천 ---------------------------------------------------------------
    def _snapshot(self) -> dict | None:
        snap = _load_json(self.state_dir / "snapshot.json")
        if not isinstance(snap, dict):
            return None
        return {k: v for k, v in snap.items() if k != "values"} if self.hide_values else snap

    def _changes(self, snap: dict | None) -> list[dict]:
        return [c for c in (snap or {}).get("changes") or [] if isinstance(c, dict)]

    def _age_min(self, snap: dict | None) -> int | None:
        at = _parse_at((snap or {}).get("generatedAt"))
        if not at:
            return None
        return max(0, int((self._now() - at).total_seconds() // 60))

    def _no_snapshot(self) -> dict:
        return {"ok": False, "summary": "보드 스냅숏을 읽지 못했어요. 수집기가 돌고 있는지 화면에서 확인해 주세요."}

    # ---- 도구 ---------------------------------------------------------------
    def status(self) -> dict:
        snap = self._snapshot()
        if snap is None:
            return self._no_snapshot()
        open_changes = [c for c in self._changes(snap) if c.get("stage") not in CLOSED_STAGES]
        by_stage: dict[str, int] = {}
        for c in open_changes:
            st = column_of(c) or "단계 없음"
            by_stage[st] = by_stage.get(st, 0) + 1
        asks = self._asks_items()
        waiting_asks = [a for a in asks if a["state"] not in ("끝남", "보류 중")]
        questions = [q for q in self._qa_items() if q["open"]]
        review = [_cut(c.get("title") or c.get("key"), 60) for c in open_changes if column_of(c) == "검수 대기"]  # 판단 보류는 세지 않는다(PO 가 미룬 것)
        age = self._age_min(snap)
        stage_text = " · ".join(f"{k} {v}" for k, v in sorted(by_stage.items(), key=lambda kv: -kv[1]))
        summary = f"열린 change {len(open_changes)}건({stage_text})."
        if waiting_asks:
            summary += f" 승인 요청 {len(waiting_asks)}건이 남아 있어요."
        if questions:
            summary += f" 처리 중인 질문 {len(questions)}건."
        if age is not None and age >= 10:
            summary += f" ({age}분 전 기준)"
        return mask({
            "ok": True,
            "summary": summary,
            "generated_at": snap.get("generatedAt"),
            "age_min": age,
            "open": len(open_changes),
            "by_stage": by_stage,
            "review_waiting": review[:LIST_LIMIT],
            "asks_waiting": len(waiting_asks),
            "questions_open": len(questions),
            "voice_today": self._voice_today(),
        })

    def list_changes(self, stage: str = "", repo: str = "", limit: int = LIST_LIMIT) -> dict:
        snap = self._snapshot()
        if snap is None:
            return self._no_snapshot()
        limit = max(1, min(int(limit or LIST_LIMIT), LIST_MAX))
        rows = self._changes(snap)
        if stage:
            rows = [c for c in rows if column_of(c) == stage]
        else:
            rows = [c for c in rows if c.get("stage") not in CLOSED_STAGES]
        if repo:
            rows = [c for c in rows if repo in (c.get("repoShort") or "", c.get("repo") or "")]
        rows.sort(key=lambda c: str(c.get("updatedAt") or ""), reverse=True)
        items = [
            {"key": c.get("key"), "title": _cut(c.get("title"), 80), "stage": column_of(c), "updated_at": c.get("updatedAt")}
            for c in rows[:limit]
        ]
        what = f"「{stage}」 단계" if stage else "열린"
        summary = f"{what} change {len(rows)}건" + (f", 최근 {len(items)}건을 골랐어요." if len(rows) > len(items) else ".")
        stages = sorted({column_of(c) for c in self._changes(snap) if c.get("stage")})
        md = "\n".join([f"### {what} change {len(rows)}건", "", "| change | 제목 | 단계 | 바뀐 때 |", "|---|---|---|---|"]
                        + [f"| `{i['key']}` | {i['title']} | {i['stage']} | {str(i['updated_at'] or '')[:16]} |" for i in items])
        return mask({"ok": True, "summary": summary, "total": len(rows), "items": items, "stages": stages,
                     "screen": {"title": f"{what} change", "md": md}})

    def _find(self, key: str) -> tuple[dict | None, dict | None]:
        """(change, 실패 결과). 키 · 이름이 딱 맞으면 그것, 아니면 키 · 제목에 들어 있는 것(열린 것 먼저)."""
        snap = self._snapshot()
        if snap is None:
            return None, self._no_snapshot()
        q = (key or "").strip().lower()
        if not q:
            return None, {"ok": False, "summary": "어느 change 인지 이름이나 키를 알려 주세요."}
        rows = self._changes(snap)
        exact = [c for c in rows if q in ((c.get("key") or "").lower(), (c.get("name") or "").lower())]
        found = exact or [
            c for c in rows
            if q in (c.get("key") or "").lower() or q in (c.get("title") or "").lower()
        ]
        if not found:
            return None, {"ok": False, "summary": f"「{_cut(key, 40)}」 change 를 찾지 못했어요. search_changes 로 낱말을 넣어 찾거나 목록에서 키를 골라 주세요."}
        if len(found) > 1:
            newest = sorted(found, key=lambda c: str(c.get("updatedAt") or ""), reverse=True)
            open_first = sorted(newest, key=lambda c: c.get("stage") in CLOSED_STAGES)  # 열린 것 먼저 · 그 안에서 최근 것
            cands = [{"key": c.get("key"), "title": _cut(c.get("title"), 60), "stage": c.get("stage")} for c in open_first[:8]]
            return None, mask({"ok": False, "ambiguous": True, "candidates": cands,
                               "summary": f"비슷한 change 가 {len(found)}건이에요. 어느 것인지 골라 주세요."})
        return found[0], None

    def change_detail(self, key: str) -> dict:
        c, err = self._find(key)
        if err:
            return err
        where = c.get("where") or {}
        approvals = c.get("approvals") or {}
        detail = {
            "ok": True,
            "key": c.get("key"),
            "title": c.get("title"),
            "stage": column_of(c),
            "type": c.get("type"),
            "requester": c.get("requester"),
            "created_at": c.get("createdAt"),
            "updated_at": c.get("updatedAt"),
            "request": _cut(c.get("request"), 300),
            "approvals": sorted(approvals.keys()) if isinstance(approvals, dict) else [],
            "videos": len(c.get("videos") or []),
            "hold": bool(c.get("hold")),
            "branch": where.get("branch") if isinstance(where, dict) else None,
            "pr": (c.get("pr") or {}).get("number") if isinstance(c.get("pr"), dict) else c.get("pr"),
            "rework": c.get("rework") or 0,
        }
        pr = c.get("pr") if isinstance(c.get("pr"), dict) else None
        detail.update({
            "pr_state": pr.get("state") if pr else None,
            "pr_url": pr.get("url") if pr else None,
            "video_links": [v.get("url") or v.get("id") for v in (c.get("videos") or []) if isinstance(v, dict)][:6],
            "archived_at": c.get("archivedAt"),
            "deploy": [f"{i.get('kind')}: {i.get('state')}" for i in ((c.get("deploy") or {}).get("items") or [])][:6],
            "rejections": sorted((c.get("rejections") or {}).keys()) if isinstance(c.get("rejections"), dict) else [],
            "docs": self.docs.available(c),
        })
        record, _src = self.docs.read(c, "record")
        verify, _ = self.docs.read(c, "verify")
        verdict = next((ln.strip() for ln in reversed((verify or "").splitlines()) if ln.startswith("판정:")), None)
        recent = [ln for ln in (record or "").splitlines() if ln.strip()][-14:]
        detail["verify"] = verdict
        detail["record_recent"] = _cut(" / ".join(recent), 1200) if recent else None
        blocked = []
        if detail["hold"] and detail["stage"] != HOLD_COL:
            blocked.append("보류")
        detail["waits"] = boardfacts.waits(self._changes(self._snapshot()), only=c.get("key"))["items"]  # (약속 v1.30)
        blocked += [f"「{w['on_title'] or w['on']}」 작업의 {w['until']}을 기다림({w['why']})" for w in detail["waits"] if w["stops"]]
        if c.get("stage") == "병합 실패":
            blocked.append("병합 실패")
        if detail["rejections"]:
            blocked.append("거절: " + ", ".join(detail["rejections"]))
        detail["blocked"] = blocked
        now = self._now()
        detail["progress"] = prog = boardfacts.progress(c, now)
        detail["value"] = val = boardfacts.value_of(self._snapshot(), c.get("key"))
        doing = (prog or {}).get("plan_now") or (prog or {}).get("doing")
        tasks = (prog or {}).get("tasks")
        detail["summary"] = (
            f"{_cut(c.get('title'), 60)} — 지금 「{column_of(c)}」 단계예요."
            + (" 검수에서 받은 피드백에 따라 고치는 중이고, 작업자가 다시 검수를 요청하면 검수 대기로 돌아와요." if c.get("returned") else "")
            + (f" 지금 하는 일: {_cut(doing['text'], 120)}." if doing and c.get("stage") not in CLOSED_STAGES else "")
            + (f" 할 일 {tasks['total']}개 가운데 {tasks['done']}개를 끝냈어요." if tasks and c.get("stage") not in CLOSED_STAGES else "")
            + (" 한동안 움직임이 없어요." if (prog or {}).get("looks_stopped") and not c.get("hold") else "")
            + (f" 영상 {detail['videos']}편." if detail["videos"] else "")
            + (f" 검증 {verdict.replace('판정:', '').strip()}." if verdict else "")
            + (f" 막힌 것: {' · '.join(blocked)}." if blocked else "")
        )
        md = [f"### {c.get('key')} — {c.get('title')}", "",
              f"- 단계: **{column_of(c)}** · 유형: {c.get('type') or '-'} · 바뀐 때: {str(c.get('updatedAt') or '')[:16]}"
              + (f" · 끝난 때: {c.get('archivedAt')}" if c.get("archivedAt") else "")]
        if pr:
            md.append(f"- PR: #{pr.get('number')} {pr.get('state') or ''} {pr.get('url') or ''}")
        if detail["video_links"]:
            md.append("- 영상: " + " · ".join(str(v) for v in detail["video_links"]))
        if verdict:
            md.append(f"- 검증: {verdict}")
        if val:
            md.append(f"- 비즈니스 가치: {val['bv']}점({val['by']})")
        last = (prog or {}).get("last_report") or {}
        for name, label in (("plan_now", "지금 계획"), ("doing", "지금 하는 일"), ("last_report", f"마지막 보고({last.get('kind')})")):
            if (prog or {}).get(name) and not (name == "last_report" and last["text"] == (prog.get("plan_now") or {}).get("text")):
                md.append(f"- {label}: {prog[name]['text']}")
        if (tasks or {}).get("next"):
            md.append(f"- 남은 일: {tasks['next']}")
        if blocked:
            md.append("- 막힌 것: " + " · ".join(blocked))
        if detail["docs"]:
            md.append("- 문서: " + " · ".join(detail["docs"]))
        if recent:
            md += ["", "#### 기록(최근)", "", *recent]
        detail["screen"] = {"title": f"{c.get('key')} 자세히", "md": "\n".join(md), "ref": {"change": c.get("key")}}
        return mask(detail)

    # ---- 문서 · 찾기 · 끝난 것 · 조사 (12-19 사용자: 스펙 등 원천 정보로 답하기) -------------------------
    def change_doc(self, key: str, doc: str = "design", section: str = "") -> dict:
        """change 문서(proposal · design · specs · tasks · record · verify)를 원천에서 읽는다. section 을 주면 그 머리글의 절만."""
        c, err = self._find(key)
        if err:
            return err
        doc = (doc or "design").strip().lower()
        if doc not in DOC_NAMES:
            return {"ok": False, "summary": f"문서는 {' · '.join(DOC_NAMES)} 가운데 하나예요."}
        text, src = self.docs.read(c, doc)
        if not text:
            have = self.docs.available(c)
            return mask({"ok": False, "key": c.get("key"), "available": have,
                         "summary": f"{c.get('key')} 에는 {doc} 문서가 없어요." + (f" 있는 문서: {' · '.join(have)}." if have else "")})
        toc = [("#" * sct.level) + " " + sct.title for sct in sections(text)][:60]
        title = f"{c.get('key')} · {doc}"
        if section:
            hits = find_sections(text, section)
            if not hits:
                return mask({"ok": False, "key": c.get("key"), "doc": doc, "toc": toc,
                             "summary": f"{doc} 에 「{_cut(section, 30)}」 절이 없어요. 절 목록에서 골라 다시 찾아 주세요.",
                             "screen": {"title": title + " · 절 목록", "md": "\n".join(f"- {t}" for t in toc), "ref": {"change": c.get("key"), "doc": doc}}})
            body = "\n\n".join(text[h.start:h.end].strip() for h in hits)
            title += " · " + " / ".join(h.title for h in hits)[:80]
        else:
            body = text
        truncated = len(body) > DOC_TEXT_LIMIT
        shown = body[:DOC_TEXT_LIMIT] + ("\n\n…(이하 줄임 — 절을 골라 다시 보세요)" if truncated else "")
        return mask({
            "ok": True, "key": c.get("key"), "title": c.get("title"), "stage": c.get("stage"), "doc": doc,
            "section": section or None, "toc": toc, "source": src.replace(str(Path.home()), "~"),
            "text": body[:ENGINE_TEXT_LIMIT], "truncated": truncated,
            "summary": f"{c.get('title') or c.get('key')} — {doc}{(' 「' + section + '」 절') if section else ''}을 화면에 띄웠어요.",
            "note": "원문(표 · 그림)은 화면에 그대로 떴다. 말로는 text 를 바탕으로 핵심만 두세 문장으로 요약하고, 그림 코드는 읽지 않는다.",
            "screen": {"title": title, "md": shown, "ref": {"change": c.get("key"), "doc": doc, **({"section": title.split(" · ", 2)[2]} if section else {})}},
        })

    def search_changes(self, query: str, include_closed: bool = True, limit: int = 10) -> dict:
        """change 찾기 — 키 · 제목 · 요청 글과 proposal · design · record 본문에서 낱말을 찾는다(글자 대조)."""
        snap = self._snapshot()
        if snap is None:
            return self._no_snapshot()
        words = [w.lower() for w in (query or "").split() if w.strip()]
        if not words:
            return {"ok": False, "summary": "찾을 낱말을 알려 주세요."}
        limit = max(1, min(int(limit or 10), LIST_MAX))
        scored = []
        for c in self._changes(snap):
            if not include_closed and c.get("stage") in CLOSED_STAGES:
                continue
            head = f"{c.get('key') or ''} {c.get('title') or ''}".lower()
            req = str(c.get("request") or "").lower()
            score, where_hit = 0, []
            for w in words:
                if w in head:
                    score += 3
                    where_hit.append("제목")
                if w in req:
                    score += 1
                    where_hit.append("요청")
            body_hit = ""
            if score < 3 * len(words):
                for d in ("proposal", "design", "record"):
                    t, _ = self.docs.read(c, d)
                    low = (t or "").lower()
                    found = [w for w in words if w in low]
                    if found:
                        score += len(found)
                        where_hit.append(d)
                        i = low.find(found[0])
                        body_hit = " ".join((t or "")[max(0, i - 60): i + 100].split())
                        break
            if score:
                scored.append((score, str(c.get("updatedAt") or ""), c, sorted(set(where_hit)), body_hit))
        scored.sort(key=lambda x: (x[0], x[1]), reverse=True)  # 점수 높은 것 → 같은 점수면 최근 것
        top = scored[:limit]
        items = [{"key": c.get("key"), "title": _cut(c.get("title"), 80), "stage": c.get("stage"),
                  "updated_at": c.get("updatedAt"), "matched": hit, "snippet": _cut(snip, 160) or None}
                 for (_s, _u, c, hit, snip) in top]
        summary = (f"「{_cut(query, 30)}」 로 찾은 change {len(scored)}건" + (f", 가까운 {len(items)}건을 골랐어요." if len(scored) > len(items) else ".")
                   if items else f"「{_cut(query, 30)}」 가 들어간 change 를 찾지 못했어요.")
        md = "\n".join([f"### 찾기: {query}", "", "| change | 제목 | 단계 | 찾은 곳 |", "|---|---|---|---|"]
                        + [f"| `{i['key']}` | {i['title']} | {i['stage']} | {' · '.join(i['matched'])} |" for i in items])
        return mask({"ok": bool(items), "summary": summary, "total": len(scored), "items": items,
                     "screen": {"title": f"찾기 — {query}", "md": md} if items else None})

    def recent_done(self, days: int = 14, limit: int = 20) -> dict:
        """최근 끝난 change — 종료(병합 · archive) · 버림. 끝난 때(archivedAt, 없으면 바뀐 때) 기준 최근 days 일."""
        snap = self._snapshot()
        if snap is None:
            return self._no_snapshot()
        days = max(1, min(int(days or 14), 365))
        limit = max(1, min(int(limit or 20), LIST_MAX))
        cutoff = (self._now() - timedelta(days=days)).strftime("%Y-%m-%d")
        rows = []
        for c in self._changes(snap):
            if c.get("stage") not in CLOSED_STAGES:
                continue
            when = str(c.get("archivedAt") or c.get("updatedAt") or "")[:10]
            if when >= cutoff:
                rows.append((when, str(c.get("updatedAt") or ""), c))
        rows.sort(key=lambda r: (r[0], r[1]), reverse=True)
        items = []
        for when, _u, c in rows[:limit]:
            pr = c.get("pr") if isinstance(c.get("pr"), dict) else None
            items.append({"key": c.get("key"), "title": _cut(c.get("title"), 80), "stage": c.get("stage"), "ended": when,
                          "type": c.get("type"), "pr": pr.get("number") if pr else None, "videos": len(c.get("videos") or [])})
        done = sum(1 for it in items if it["stage"] == "종료")
        summary = (f"최근 {days}일 동안 끝난 change {len(rows)}건(종료 {sum(1 for r in rows if r[2].get('stage') == '종료')} · "
                   f"버림 {sum(1 for r in rows if r[2].get('stage') == '버림')})." if rows else f"최근 {days}일 동안 끝난 change 가 없어요.")
        if items:
            summary += " 가장 최근: " + ", ".join(_cut(it["title"], 40) for it in items[:3]) + "."
        md = "\n".join([f"### 최근 {days}일 끝난 change", "", "| 끝난 때 | change | 제목 | 결과 | PR · 영상 |", "|---|---|---|---|---|"]
                        + [f"| {it['ended']} | `{it['key']}` | {it['title']} | {it['stage']} | "
                           f"{('#' + str(it['pr'])) if it['pr'] else '-'} · 영상 {it['videos']} |" for it in items])
        return mask({"ok": True, "summary": summary, "total": len(rows), "done": done, "items": items,
                     "screen": {"title": "최근 끝난 change", "md": md} if items else None})

    def research_items(self, limit: int = 10) -> dict:
        """조사 에이전트의 조사(scout.json — 시트 「조사」 탭의 원천)."""
        raw = _load_json(self.state_dir / "scout.json")
        items = (raw or {}).get("items") if isinstance(raw, dict) else None
        rows = list(items.values()) if isinstance(items, dict) else (items or [])
        rows = [r for r in rows if isinstance(r, dict)]
        rows.sort(key=lambda r: str(r.get("at") or ""), reverse=True)
        limit = max(1, min(int(limit or 10), LIST_MAX))
        out = [{"id": r.get("id"), "at": r.get("at"), "kind": r.get("kind"), "title": _cut(r.get("title"), 100),
                "status": r.get("status"), "summary": _cut(r.get("summary"), 300), "change": r.get("change")} for r in rows[:limit]]
        summary = f"조사 {len(rows)}건, 최근 {len(out)}건을 골랐어요." if out else "조사 기록이 없어요."
        md = "\n".join([f"### 조사 최근 {len(out)}건", ""] + [f"- **{o['title']}** ({o['kind']} · {o['status'] or '-'})  \n  {o['summary']}" for o in out])
        return mask({"ok": True, "summary": summary, "items": out, "screen": {"title": "조사", "md": md} if out else None})

    def asks(self, include_done: bool = False) -> dict:
        asks = self._asks_items()
        questions = self._qa_items()
        held = sum(1 for a in asks if a["state"] == "보류 중")  # 보류한 change 에 걸려 화면에서 감춘 것 — 재생하면 다시 답을 기다린다
        asks = [a for a in asks if a["state"] != "보류 중"]
        if not include_done:
            asks = [a for a in asks if a["state"] != "끝남"]
            questions = [q for q in questions if q["open"]]
        waiting = [a for a in asks if a["state"] == "답 기다림"]
        summary = (
            f"승인 요청 {len(asks)}건(답을 기다리는 것 {len(waiting)}건), 질문 {len(questions)}건."
            if (asks or questions) else "기다리는 승인 요청과 질문이 없어요."
        )
        mine = [a for a in waiting if a.get("role") == "PO"]
        if waiting and len(mine) < len(waiting):
            summary += f" 기다리는 것 가운데 PO 가 답할 것은 {len(mine)}건."
        auto = [a for a in mine if a.get("auto_at")]
        if auto:
            summary += f" 답이 없으면 추천안으로 진행하는 것이 {len(auto)}건이에요(가장 이른 것 {min(a['auto_at'] for a in auto)})."
        hard = sum(1 for a in mine if a.get("hard_to_undo"))
        if hard:
            summary += f" 되돌리기 어려워 꼭 답을 받아야 하는 것이 {hard}건이에요."
        if held:
            summary += f" 보류한 작업 때문에 숨긴 승인 요청이 {held}건 있어요."
        if waiting:
            summary += " 답은 화면에서 해 주세요 — 말하면 물음 화면을 띄울게요."
        return mask({"ok": True, "summary": summary, "asks": asks[:LIST_LIMIT], "questions": questions[:LIST_LIMIT]})

    def values(self) -> dict:
        """비즈니스 가치 — 이번 주에 만든 것 · 지난주 · 지금까지(대시보드 통계와 같은 셈)."""
        if self.hide_values:
            return {"ok": False, "code": "site-key", "say": VALUES_OFF_SAY, "summary": VALUES_OFF_SAY}
        snap = self._snapshot()
        return self._no_snapshot() if snap is None else mask(boardfacts.values(snap, self._now()))

    def waits(self) -> dict:
        """무엇이 무엇을 기다리는지(대시보드 카드의 「대기 중」과 같은 기록)."""
        snap = self._snapshot()
        return self._no_snapshot() if snap is None else mask(boardfacts.waits(self._changes(snap)))

    def recent_events(self, limit: int = LIST_LIMIT) -> dict:
        limit = max(1, min(int(limit or LIST_LIMIT), 20))
        events = []
        for d in _tail_jsonl(self.state_dir / "inbox.jsonl", limit):
            events.append({
                "at": d.get("at"), "kind": d.get("kind"), "key": d.get("key") or d.get("id"),
                "result": _cut(d.get("result") or d.get("decision"), 80), "text": _cut(d.get("text"), 100),
            })
        for d in _tail_jsonl(self.state_dir / "voice-inbox.jsonl", limit):
            if str(d.get("kind") or "").startswith("discussion"):  # 논의 기록 — 맡긴 일도 질문도 아님
                events.append({"at": d.get("at"), "kind": "논의 기록", "key": d.get("id"),
                               "result": "지움" if d["kind"].endswith("removed") else "넘김", "text": _cut(d.get("text"), 100)})
                continue
            q = d.get("kind") == "question"
            events.append({"at": d.get("at"), "kind": "음성 질문" if q else "음성", "key": d.get("id"), "result": "물음" if q else "맡김",
                           "text": "비공개 일" if d.get("hush") else _cut(d.get("text"), 100)})  # 고객 비공개 장면에서 물은 말은 밖의 엔진에 주지 않는다
        events.sort(key=lambda e: str(e.get("at") or ""))
        events = events[-limit:]
        summary = f"최근 사건 {len(events)}건." if events else "최근 사건이 없어요."
        if events:
            last = events[-1]
            summary += f" 마지막은 {last.get('kind')} {last.get('key') or ''}."
        voice_today = self._voice_today()
        summary += f" 오늘 음성으로 맡긴 일은 {voice_today}건이에요."
        return mask({"ok": True, "summary": summary, "events": events, "voice_today": voice_today})

    def running_agents(self) -> dict:
        """알 수 있는 것만: 진행 기록(agent-progress)이 최근에 바뀐 일 + 「구현 중」 change 수.

        오케스트레이터가 채팅 세션 안에서 띄운 서브 에이전트 목록은 이 장부에 없다 → 요약(사람에게 말하는 글)에는 넣지 않고
        엔진에게만 주는 note 로 「그 부분은 ask_orchestrator 로 작업 채팅에 묻는다」고 안내한다(12-20 ask-orchestrator-when-unknown).
        """
        now = time.time()
        recent = []
        prog = self.state_dir / "agent-progress"
        try:
            entries = list(prog.iterdir())
        except OSError:
            entries = []
        for p in entries:
            if not (p.is_file() and p.suffix == ".log" and not p.name.endswith(".codex.log")):
                continue
            try:
                age = (now - p.stat().st_mtime) / 60
            except OSError:
                continue
            if age > PROGRESS_FRESH_MIN:
                continue
            # 진행 기록의 마지막 한 줄(가림 · 160자)까지 돌려준다
            last = next((ln.strip() for ln in reversed(_read_tail_text(p)) if ln.strip()), "")
            recent.append({"name": p.stem, "minutes_ago": int(age), "last": _cut(last, 160)})
        recent.sort(key=lambda r: r["minutes_ago"])
        snap = self._snapshot()
        implementing = [c.get("key") for c in self._changes(snap) if c.get("stage") == "구현 중"]
        if recent:
            summary = f"최근 {PROGRESS_FRESH_MIN}분 안에 진행 기록이 바뀐 일 {len(recent)}건: " + ", ".join(r["name"] for r in recent[:3]) + "."
        else:
            summary = f"최근 {PROGRESS_FRESH_MIN}분 안에 진행 기록이 바뀐 일은 없어요."
        # (12-20 실제 엔진 A4) 요약은 장부의 사실만 — 「장부에 없어요」 글을 요약에 두면 엔진이 그대로 따라 읽었다
        # (「… 장부에 없어서, 작업 채팅에 물어볼게요」). 작업 채팅의 에이전트 수는 엔진에게만 주는 안내(note)로.
        return mask({
            "ok": True,
            "summary": summary,
            "progress_recent": recent[:LIST_LIMIT],
            "implementing_changes": len(implementing),
            "chat_subagents": None,
            "note": "작업 채팅에서 띄운 에이전트 수는 이 결과에 없다. 사람이 에이전트 수 · 지금 돌고 있는 에이전트를 물었으면 이 결과를 말하지 말고"
                    "(「진행 기록이 바뀐 일은 없어요」 · 「장부에 없어요」 · 「장부에 없어서」라고 하지 않음) 같은 차례에 곧바로 ask_orchestrator 를 부르고 "
                    "그 결과의 say 만 말한다. 이 요약은 사람이 진행 기록 · 진행 상황을 물었을 때만 말한다.",
        })

    def glossary(self, limit: int = 40) -> list[str]:
        """받아쓰기 · 이해를 돕는 용어 — 정해 둔 공장 낱말 + 열린 change 제목 · 키의 로마자 낱말(철자 그대로).
        뜻을 판단하는 것이 아니라 들리는 낱말의 철자를 알려 주는 목록이다."""
        terms: list[str] = list(BASE_TERMS)
        snap = self._snapshot()
        for c in self._changes(snap):
            if c.get("stage") in CLOSED_STAGES:
                continue
            for src in (c.get("title") or "", (c.get("name") or "").replace("-", " ")):
                for w in _LATIN_WORD.findall(src):
                    if len(w) >= 2 and w.lower() not in {t.lower() for t in terms}:
                        terms.append(w)
        return terms[:limit]

    # ---- 보조 ---------------------------------------------------------------
    def _asks_items(self) -> list[dict]:
        raw = _load_json(self.state_dir / "asks.json")
        items = (raw or {}).get("items") if isinstance(raw, dict) else None
        rows = list(items.values()) if isinstance(items, dict) else (items or [])
        held = {c.get("key") for c in self._changes(self._snapshot()) if c.get("hold") and c.get("stage") not in CLOSED_STAGES}
        on_q = {q["id"]: q["change"] for q in self._qa_items()} if held else {}
        out = []
        for a in rows:
            if not isinstance(a, dict):
                continue
            answer = a.get("answer") or ""
            handled = a.get("handled") or ""
            # 장부(collector queues.WAIT)의 기다림은 answer 가 "기다림"(옛 줄은 빈 글) — 취소 · 처리함 · 못 함은 끝남, 그 밖에 답은 왔고 처리가 끝나지 않은 것이 처리 대기
            if answer in ("", "기다림"):
                state = "보류 중" if held & {a.get("change"), on_q.get(a.get("qa"))} else "답 기다림"
            elif answer == "취소" or handled in ("처리함", "못 함"):
                state = "끝남"
            else:
                state = "답함 · 처리 대기"
            out.append({"id": a.get("id"), "kind": a.get("kind"), "title": _cut(a.get("title"), 80),
                        "change": a.get("change") or "", "state": state, "answer": answer,
                        **(boardfacts.ask_facts(a, self._now()) if state == "답 기다림" else {})})
        out.sort(key=lambda a: str(a.get("id") or ""))
        return out

    def _qa_items(self) -> list[dict]:
        raw = _load_json(self.state_dir / "qa.json")
        items = (raw or {}).get("items") if isinstance(raw, dict) else None
        rows = list(items.values()) if isinstance(items, dict) else (items or [])
        out = []
        for q in rows:
            if not isinstance(q, dict):
                continue
            status = q.get("status") or ""
            out.append({"id": q.get("id"), "class": q.get("class"), "text": _cut(q.get("text"), 100),
                        "status": status, "open": status not in QA_CLOSED, "change": q.get("change") or ""})
        out.sort(key=lambda q: str(q.get("id") or ""))
        return out

    def _voice_today(self) -> int:
        today = self._now().strftime("%m%d")
        return sum(1 for d in _tail_jsonl(self.state_dir / "voice-inbox.jsonl", 200)
                   if str(d.get("id") or "").startswith(f"V-{today}-") and not d.get("kind"))



def _read_tail_text(path: Path, max_bytes: int = 4096) -> list[str]:
    try:
        with path.open("rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - max_bytes))
            return f.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return []
