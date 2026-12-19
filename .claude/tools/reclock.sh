#!/bin/bash
# Shared test / recording lock for Playwright / Electron runs (one at a time on this machine).
# Use it for every long test run or screen recording that shares a browser, a dev server or the screen:
#   bash "$CLAUDE_PROJECT_DIR/.claude/tools/reclock.sh" run my-e2e -- npx playwright test
# The lock lives next to this script (rec.lock/); keep it out of git.
#   reclock.sh run <name> -- <command…>   wait for the lock, run the command, release only our own lock
# The lock is a directory; its owner file holds a token only this run knows. Never remove a lock you do not own.
set -u
L="$(dirname "$0")/rec.lock"
[ "${1:-}" = run ] || { echo "usage: reclock.sh run <name> -- <command…>" >&2; exit 2; }
NAME="$2"; shift 2; [ "${1:-}" = "--" ] && shift
TOKEN="$NAME $$ $(date +%s) $RANDOM"
until mkdir "$L" 2>/dev/null; do
  # a lock whose owner process is gone for more than 30 minutes is stale — say so, but still never remove it here
  sleep 5
done
echo "$TOKEN" > "$L/owner"
release() { [ "$(cat "$L/owner" 2>/dev/null)" = "$TOKEN" ] && rm -rf "$L"; }
trap release EXIT INT TERM
"$@"
