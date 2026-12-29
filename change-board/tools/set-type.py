#!/usr/bin/env python3
"""(v1.13) change 의 유형을 이 맥의 types.json 에 적는다 — 수집기가 읽는 세 번째 자리(시트 「유형」 칸 > proposal `- 유형:` 줄 > types.json).

  python3 tools/set-type.py                       지금 적힌 것과 마지막 스냅숏의 유형을 목록으로(key · 유형 · 출처)
  python3 tools/set-type.py --types               고를 수 있는 유형
  python3 tools/set-type.py <key> <유형>          적기(예: notes/dictation-no-repeat 결함 수정 — 「문서」 · 「영상」은 「문서 · 영상」)
  python3 tools/set-type.py <key> --clear         지우기

유형은 사람 · 모델이 proposal 을 읽고 정한다(이 도구는 뜻을 읽지 않는다 — 약속한 낱말인지만 본다). 모르는 유형 · 꼴이 틀린 key 는 거절(종료 코드 2).
파일: CHANGEBOARD_STATE_DIR(기본 <상태 폴더>)의 types.json `{key: 유형}`. 다음 수집 회차(1분 안)에 보드 · 시트에 보인다.
"""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "collector"))

from changeboard import config, people  # noqa: E402
from changeboard.sheet import load_json  # noqa: E402

KEY_RE = re.compile(r"^[A-Za-z0-9._-]+/[a-z0-9][a-z0-9-]*$")


def show():
    types = people.load_types()
    snap = load_json(config.SNAPSHOT_FILE, None) or {}
    seen = set()
    rows = []
    for c in snap.get("changes") or []:
        seen.add(c["key"])
        rows.append((c["key"], c.get("type") or types.get(c["key"]) or "", c.get("typeFrom") or ("types.json" if c["key"] in types else "")))
    for k in sorted(types):
        if k not in seen:
            rows.append((k, types[k], "types.json(보드에 없음)"))
    for k, t, src in sorted(rows):
        print("%-55s %-8s %s" % (k, t or "—", src))
    print("유형 있음 %d · 없음 %d · types.json %d줄 — %s" % (sum(1 for r in rows if r[1]), sum(1 for r in rows if not r[1]), len(types),
                                                          people.types_file()))
    return 0


def main(argv):
    if not argv:
        return show()
    if argv == ["--types"]:
        print("\n".join(people.TYPES))
        return 0
    if len(argv) != 2 or argv[0].startswith("-"):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    key, val = argv
    if not KEY_RE.match(key):
        print("꼴이 틀린 key: %s — <저장소 약칭>/<change 이름>" % key, file=sys.stderr)
        return 2
    types = people.load_types()
    if val == "--clear":
        if types.pop(key, None) is None:
            print("적힌 유형이 없음: %s" % key)
            return 0
        people.save_types(types)
        print("지움: %s" % key)
        return 0
    t = people.norm_type(val)
    if not t:
        print("모르는 유형: %s — 고를 수 있는 것: %s" % (val, " · ".join("「%s」" % x for x in people.TYPES)), file=sys.stderr)
        return 2
    types[key] = t
    people.save_types(types)
    print("%s → %s" % (key, t))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
