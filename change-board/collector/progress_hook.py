#!/usr/bin/env python3
"""(v1.26) 작업 진행 훅 — Claude Code 전역 PostToolUse · PostToolUseFailure 에 거는 짧은 스크립트.

    설치 · 제거: python3 collector/progress_install.py install | uninstall | status

도구 호출마다(서브 에이전트 포함) 표준 입력으로 그 호출의 JSON 을 받아, 호출이 change 작업 트리 안이면 진행 파일
(<상태 폴더>/progress/<약칭>__<이름>.jsonl)에 한 줄을 덧붙인다 — 몸은 changeboard/progress_event.py.
늘 끝 코드 0 · 출력 없음(표준 출력의 JSON 은 Claude Code 가 지시로 읽으므로 아무것도 쓰지 않는다) · 어떤 오류도 삼킨다.
설치는 비동기(async: true)로 건다 — 에이전트는 이 훅을 기다리지 않는다.
"""
import os
import sys


def main():
    try:
        raw = sys.stdin.buffer.read() if sys.stdin is not None else b""
    except Exception:
        raw = b""
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from changeboard import progress_event
        progress_event.run(raw)
    except BaseException:       # 훅은 절대 실패하지 않는다(에이전트 일을 막지 않음)
        pass


if __name__ == "__main__":
    main()
    try:
        sys.stdout.flush()
    except Exception:
        pass
    os._exit(0)
