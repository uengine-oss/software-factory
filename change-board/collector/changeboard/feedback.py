"""피드백 한 줄을 그 change 의 record.md 「## 피드백」 끝에 덧붙인다(작업 트리 · record.md 가 없으면 `<장부>/feedback/<key>.md` 에 따로 둠).

대시보드 feedback 사건(events._on_feedback)과 음성 검토 줄(voice/bin/review-feedback — 2026-12-19 voice-front-video-review)이
이 한 곳을 쓴다(두 번째 구현 없음). 글의 뜻은 읽지 않는다 — 그대로 덧붙인다. 커밋하지 않는다.
"""
import os
import re

from . import config, gitlocal
from .github import ARCHIVE_RE, CHANGES

END_STAGES = ("종료", "버림")  # 끝난 change — 다시 열지 않음(v1.19)
RESULT_RECORD = "피드백 받음 — record.md 에 덧붙임"
RESULT_APART = "피드백 받음 — 따로 둠(작업 트리 · record.md 없음)"
RESULT_ENDED = "피드백 받음 — 끝난 change(%s) · 후속 change 로 이어 감"  # (v1.19) 종료 · 버림 — 작업 트리가 남아도 따로 둠


def record_path(wt, name):
    """작업 트리의 그 change record.md — changes/<이름>/, 없으면 브랜치 안에서 archive 한 가장 늦은
    changes/archive/<날짜>-<이름>/(노트 앱 는 PR 안에서 archive 한다). 없으면 None."""
    if not wt:
        return None
    p = os.path.normpath(os.path.join(wt, CHANGES, name, "record.md"))
    if os.path.isfile(p):
        return p
    adir = os.path.join(wt, CHANGES, "archive")
    if not os.path.isdir(adir):
        return None
    hits = sorted(d for d in os.listdir(adir) if ARCHIVE_RE.match(d) and ARCHIVE_RE.match(d).group(2) == name)
    p = os.path.join(adir, hits[-1], "record.md") if hits else None
    return p if p and os.path.isfile(p) else None


def safe_name(key):
    return re.sub(r"[^A-Za-z0-9._-]+", "_", key.replace("/", "__")) or "_"


def plan(key, name, worktree, text, when, ended_stage=None):
    """(덧붙일 파일, 처리 결과 글, 덧붙일 글). 첫 줄은 「- <때> — <첫 줄>」, 나머지 줄은 두 칸 들여 씀.
    ended_stage(종료 · 버림)를 주면 작업 트리가 남아 있어도 record.md 에 쓰지 않고 따로 둔다(v1.19 — 끝난 change 는 다시 열지 않음)."""
    lines = (text or "(빈 글)").splitlines() or ["(빈 글)"]
    entry = "- %s — %s\n" % (when, lines[0]) + "".join("  %s\n" % x for x in lines[1:])
    rec_path = None if ended_stage else record_path(worktree, name)
    if rec_path:
        body = gitlocal.read_text(rec_path) or ""
        heads = [ln.strip() for ln in body.splitlines() if ln.startswith("## ")]
        add = entry if heads and heads[-1] == "## 피드백" else "\n## 피드백\n\n" + entry
        if body and not body.endswith("\n"):
            add = "\n" + add
        return rec_path, RESULT_RECORD, add
    path = os.path.join(config.feedback_dir(), safe_name(key) + ".md")
    add = entry if os.path.isfile(path) else "# 피드백 — %s\n\n## 피드백\n\n%s" % (key, entry)
    return path, (RESULT_ENDED % ended_stage) if ended_stage else RESULT_APART, add


def append(path, add):
    """끝에 덧붙인다. 같은 줄을 처리하다 꺼져 다시 온 것(때 · 사람 · 글이 모두 같음)은 두 번 적지 않는다."""
    if add.strip() in (gitlocal.read_text(path) or ""):
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        f.write(add)
