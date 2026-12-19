#!/usr/bin/env python3
"""Add entries to an English-mode dictionary (translate.js format) — safe to run from several
recordings at once (file lock). Existing entries are kept unless --replace.
The dictionary path: $I18N_DICT, or src/renderer/i18n/ko-en.json under the current directory.

    python3 scripts/i18n-add.py '<Korean>' '<English>'              exact entry
    python3 scripts/i18n-add.py --pattern '<Korean {0}>' '<English {0}>'
    python3 scripts/i18n-add.py --replace '<Korean>' '<English>'    change an existing exact entry
    python3 scripts/i18n-add.py --context '<css selector>' '<Korean>' '<English>'
                                                where that Korean means something else
"""
try:
    import fcntl
except ImportError:  # Windows — 같은 배타 잠금을 msvcrt 로(파일 첫 1바이트 · 닫거나 프로세스가 끝나면 풀림)
    import msvcrt

    class fcntl:  # noqa: N801 — 이 파일이 쓰는 fcntl.flock 꼴만
        LOCK_EX, LOCK_NB, LOCK_UN = 2, 4, 8

        @staticmethod
        def flock(f, op):
            import os as _os
            import time as _time
            fd = f if isinstance(f, int) else f.fileno()
            _os.lseek(fd, 0, _os.SEEK_SET)
            if op & 8:
                try:
                    msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                except OSError:
                    pass
                return
            while True:
                try:
                    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                    return
                except OSError:
                    if op & 4:
                        raise BlockingIOError("잠겨 있음")
                    _time.sleep(0.05)
import json
import os
import sys

DICT = os.environ.get("I18N_DICT") or os.path.join(os.getcwd(), "src", "renderer", "i18n", "ko-en.json")


def main():
    args = sys.argv[1:]
    mode = args[0] if args and args[0].startswith("--") else ""
    if mode:
        args = args[1:]
    if len(args) != (3 if mode == "--context" else 2):
        raise SystemExit(__doc__)
    pattern = mode == "--pattern"
    ko, en = args[-2:]
    with open(DICT + ".lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        d = json.load(open(DICT, encoding="utf-8"))
        if mode == "--context":
            entry = [args[0], ko, en]
            ctx = d.setdefault("context", [])
            if entry in ctx:
                print(f"exists: {entry}")
                return
            ctx.append(entry)
        elif mode == "--replace":
            print(f"replaced: {ko!r}: {d['exact'].get(ko)!r} → {en!r}")
            d["exact"][ko] = en
        elif pattern:
            have = {p[0]: p[1] for p in d["patterns"]}
            if ko in have:
                print(f"exists: {ko!r} → {have[ko]!r}")
                return
            lit = len(ko.replace("{0}", "").replace("{1}", "").replace("{2}", ""))
            # keep the order translate.js tries them in: most fixed text first
            at = next((i for i, p in enumerate(d["patterns"]) if len(p[0]) - p[0].count("{") * 3 < lit), len(d["patterns"]))
            d["patterns"].insert(at, [ko, en])
        else:
            if ko in d["exact"]:
                print(f"exists: {ko!r} → {d['exact'][ko]!r}")
                return
            d["exact"][ko] = en
        tmp = DICT + ".tmp"
        json.dump(d, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        os.replace(tmp, DICT)
        print(f"added: {ko!r} → {en!r}")


if __name__ == "__main__":
    main()
