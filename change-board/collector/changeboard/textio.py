"""Windows 에서 표준 출력 · 오류를 UTF-8 로 — 파이프로 받는 출력(Claude Code · CI · 작업 스케줄러)이 cp1252 · cp949 라
한국어를 찍다가 UnicodeEncodeError 로 죽지 않게. 이 프로세스가 부르는 하위 파이썬도 UTF-8 모드로 돌게 환경 변수를 둔다.
그리고 os.replace 를 잠깐 되풀이하게 — Windows 는 다른 프로세스가 읽으려고 열어 둔 파일을 바꿔 치우지 못한다(PermissionError).
대시보드가 스냅숏을 읽는 동안 수집기가 새 스냅숏을 쓰는 경우다. 그 밖의 까닭이면 2초 뒤 그대로 예외를 낸다.
맥 · 리눅스에서는 아무것도 하지 않는다. changeboard 를 처음 읽을 때 한 번 불린다(__init__).

이 파일은 change 보드 원본과 software-factory 의 change-board/ 사본이 글자까지 같다(사본을 맞추는 법: 사본의 docs/maintainers/sync-from-source.md).
"""
import os
import sys
import time


def utf8_stdio():
    if os.name != "nt":
        return
    os.environ.setdefault("PYTHONUTF8", "1")
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    for name in ("stdout", "stderr"):
        s = getattr(sys, name, None)
        enc = (getattr(s, "encoding", None) or "").lower().replace("-", "").replace("_", "")
        if s is not None and hasattr(s, "reconfigure") and enc != "utf8":
            try:
                s.reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass


def patient(replace, wait=2.0, step=0.02):
    """다른 쪽이 읽는 동안에는 되풀이하는 os.replace."""
    def again(src, dst, **kw):
        end = time.monotonic() + wait
        while True:
            try:
                return replace(src, dst, **kw)
            except PermissionError:
                if time.monotonic() >= end:
                    raise
                time.sleep(step)
    return again


def patient_replace():
    if os.name == "nt":
        os.replace = patient(os.replace)
