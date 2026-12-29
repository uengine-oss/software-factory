#!/bin/bash
# change 보드 — 오케스트레이터가 이어받을 때 보는 것(읽기만 · 아무것도 바꾸지 않음).
#   bash .claude/tools/change/check.sh
# 감시가 도는지 · 지난 감시 뒤 놓친 사건 · 받았는데 아직 change 나 질문으로 잇지 않은 새 요청 · 열린 승인 요청과 질문을 보인다.
# 설치 상태는 bash install/doctor.sh, 다음에 할 설정은 bash install/setup.sh 가 본다.
# 끝 코드: 0 = 손볼 것 없음 · 1 = 「!」 줄이 하나 이상
set -u
source "$(dirname "${BASH_SOURCE[0]}")/_env.sh"
STATE="$(python3 -c 'import os,sys; sys.path.insert(0, os.path.dirname(sys.argv[1])); from changeboard import config; print(config.STATE_DIR)' "$CHANGEBOARD_COLLECT" 2>/dev/null)"
[ -n "$STATE" ] || { echo "change 보드 상태 폴더를 찾지 못함(수집기 $CHANGEBOARD_COLLECT)" >&2; exit 2; }
WARN=0

echo "== 감시(watch.sh)"
WPID="$(cat "$STATE/.watch-pid" 2>/dev/null || true)"
if [ -n "$WPID" ] && kill -0 "$WPID" 2>/dev/null; then echo "  · 돌고 있음"
else echo "  ! 꺼져 있음 — bash .claude/tools/change/watch.sh 를 백그라운드로 켠다"; WARN=1; fi

python3 - "$STATE" <<'PY' || WARN=1
import json, os, sys
st, warn = sys.argv[1], False


def lines(name):
    try:
        with open(os.path.join(st, name), encoding="utf-8") as f:
            return f.read().splitlines()
    except OSError:
        return []


def rows(ls):
    for ln in ls:
        try:
            d = json.loads(ln)
        except ValueError:
            continue
        if isinstance(d, dict):
            yield d


def head(t, n):
    return str(t or "")[:n].replace("\n", " ")


inbox = lines("inbox.jsonl")
print("== 놓친 사건(지난 감시가 본 자리 뒤)")
try:
    seen = int((lines(".watch-seen") or ["x"])[0])
except ValueError:
    seen = None
if seen is None:
    print("  · 본 자리 기록 없음(감시를 처음 켬)")
else:
    new = list(rows(inbox[seen:]))
    warn = warn or bool(new)
    print("  · 없음" if not new else "\n".join("  ! %s %s %s — %s" % (str(d.get("at") or "")[5:16], d.get("kind"), d.get("key") or d.get("id") or "", head(d.get("result") or d.get("decision"), 90)) for d in new[-50:]))
print("== 잇지 않은 새 요청(받았는데 change 나 질문으로 아직 만들지 않음)")
try:
    linked = json.loads("\n".join(lines("requests.json")) or "{}").get("requests") or {}
except ValueError:
    linked = {}
todo = {}
for d in rows(inbox):
    if d.get("kind") != "propose" or not d.get("fp"):
        continue
    res = str(d.get("result") or "")
    if d["fp"] in linked or res.startswith(("실패", "거절", "change 만듦")) or "으로 접수" in res:
        todo.pop(d["fp"], None)
    else:
        todo[d["fp"]] = d
warn = warn or bool(todo)
print("  · 없음" if not todo else "\n".join("  ! %s key=%s fp=%s — 글: %s" % (str(d.get("at") or "")[5:16], d.get("key"), fp, head(d.get("text"), 100)) for fp, d in todo.items()))
sys.exit(1 if warn else 0)
PY

echo "== 열린 승인 요청 · 질문"
for k in ask qa; do
  out="$(python3 "$CHANGEBOARD_ROOT/tools/$k.py" list --open 2>/dev/null)"
  [ "$k" = ask ] && n="승인 요청" || n="질문"
  if [ -n "$out" ] && [ "$out" != "(없음)" ]; then printf '%s\n' "$out" | cut -c1-160 | sed "s/^/  · $n /"; else echo "  · $n 없음"; fi
done
exit $WARN
