#!/bin/bash
# 스펙 · 설계 · 구현의 독립 검증 — 몸통은 spec-check.py. 도움말: spec-check.sh -h
source "$(dirname "${BASH_SOURCE[0]}")/_env.sh"
python3 "$CHANGE_TOOLS_DIR/spec-check.py" "$@"
