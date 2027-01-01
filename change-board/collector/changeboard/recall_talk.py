"""(design-recall) 작업 대화 기록(~/.claude/projects 아래)에서 까닭을 뽑을 조각만 추린다 — 읽기만 하고, 추린 조각은 가린 뒤에만 밖으로 나간다.

추리는 것은 줄의 종류로만 정한다(글의 뜻은 보지 않는다):
  맡긴 말 · 대화 요약(길어진 대화를 AI 가 줄인 글) · 에이전트의 말 · 한 일(도구 설명 한 줄) · 실패(오류로 끝난 도구 결과의 끝) · 보고(마지막 보고 · 보낸 말).
도구가 돌려준 글(파일 내용 · 명령 출력)과 모델의 생각 칸은 읽지 않는다. 생각 칸은 거의 비어 있고(12-30 확인), 출력에는 비밀값이 섞이기 쉽다.
고객 비공개 저장소의 이름이나 폴더가 나오는 조각은 통째로 버린다.
"""
import json
import os

from . import effort_time, textutil
from .core import to_epoch
from .progress_event import short_text

ORDER, SUMMARY, SAID, DID, FAILED, REPORT = "맡긴 말", "대화 요약", "에이전트", "한 일", "실패", "보고"
CAP = {ORDER: 1600, SUMMARY: 1600, SAID: 1200, DID: 160, FAILED: 300, REPORT: 3800}
MIN_SAID = 12                         # 「네」 같은 말은 뺀다
SENDS = ("SubagentHandback", "SendMessage")


def private_words(repos):
    """비공개 저장소를 가리키는 글자 — 폴더 이름 · `<약칭>/`."""
    out = set()
    for r in repos:
        if r.get("customer_private"):
            out.add(r["short"] + "/")
            out |= {os.path.basename(p.rstrip("/")) for p in r.get("paths") or []}
    return out


def _parts(d):
    """줄 하나 → [(종류, 글)]. 가리기 전."""
    kind = d.get("type")
    if kind == "attachment":
        a = d.get("attachment") or {}
        t = str(a.get("prompt") or "") if a.get("type") == "queued_command" else ""
        return [(ORDER, t)] if t and not t.lstrip().startswith(effort_time.NOTICES) else []
    content = (d.get("message") or {}).get("content")
    if kind == "user":
        if effort_time._spoken(d):
            # 대화가 길어져 AI 가 스스로 줄인 글도 사람의 말 자리에 온다 — 맡긴 말로 읽히지 않게 가른다
            return [(SUMMARY if d.get("isCompactSummary") else ORDER, effort_time._text(content))]
        out = []
        for x in content if isinstance(content, list) else []:
            if isinstance(x, dict) and x.get("type") == "tool_result" and x.get("is_error"):
                c = x.get("content")
                out.append((FAILED, (c if isinstance(c, str) else effort_time._text(c) or "")[-900:]))
        return out
    out = []
    for x in content if kind == "assistant" and isinstance(content, list) else []:
        if not isinstance(x, dict):
            continue
        if x.get("type") == "text" and len((x.get("text") or "").strip()) >= MIN_SAID:
            out.append((SAID, x["text"]))
        elif x.get("type") == "tool_use":
            i = x.get("input") or {}
            if x.get("name") in SENDS:
                out.append((REPORT, str(i.get("message") or "")))
            elif i.get("description"):
                out.append((DID, str(i["description"])))
    return out


def pieces(path, private=(), home=None):
    """대화 기록 하나 → [{"at": 초, "who": 종류, "text": 가린 글, "line": 줄 번호}] (시각 차례)."""
    home = home or os.path.expanduser("~")
    out = []
    with open(path, encoding="utf-8", errors="replace") as f:
        for n, line in enumerate(f, 1):
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if not isinstance(d, dict) or d.get("type") not in ("user", "assistant", "attachment"):
                continue
            at = to_epoch(d.get("timestamp"))
            for who, text in _parts(d):
                if not text or any(w in text for w in private):
                    continue
                text = clean(text, CAP[who], home)
                if text:
                    out.append({"at": at, "who": who, "text": text, "line": n})
    return out


def clean(text, limit, home=None):
    """가린 한 줄 글. short_text 가 4000자까지만 읽으므로 긴 글은 나눠 가린다(나누는 자리는 빈칸 — 비밀값이 둘로 잘리지 않게)."""
    text, out = textutil.mask(" ".join(text.split())), []
    while text and sum(map(len, out)) < limit:
        cut = len(text) if len(text) <= 3500 else (text.rfind(" ", 0, 3500) + 1 or 3500)
        out.append(short_text(text[:cut], home, 4000) or "")
        text = text[cut:]
    s = " ".join(x for x in out if x)
    return s if len(s) <= limit else s[:limit - 1].rstrip() + "…"


def ref(path):
    """대화 기록 파일을 가리키는 이름 — 세션 앞 8자/에이전트 파일 이름(홈 경로 · 폴더 이름은 넣지 않음)."""
    parts = path.split(os.sep)
    name = os.path.splitext(parts[-1])[0]
    return "%s/%s" % (parts[-3][:8], name) if len(parts) > 2 and parts[-2] == "subagents" else name


def of_change(key, keys, repos, root=None, since=None):
    """그 change 의 일로 셀 수 있는 대화 기록들(effort_time 의 규칙 그대로) → [경로]. since(초)보다 먼저 끝난 파일은 열지 않는다."""
    names, out = effort_time.folder_names(sorted(set(keys) | {key}), repos), []
    mine = {n for n, k in names.items() if k == key}
    for p in effort_time.transcripts(root):
        try:
            if since and os.path.getmtime(p) < since:
                continue
            with open(p, encoding="utf-8", errors="replace") as f:      # 이름이 한 번도 안 나오는 파일은 풀어 읽지 않는다
                if not any(any(n in line for n in mine) for line in f):
                    continue
            if effort_time.owner(effort_time.read(p, names)) == key:
                out.append(p)
        except OSError:
            continue
    return sorted(out, key=os.path.getmtime)
