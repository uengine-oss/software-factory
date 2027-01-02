#!/bin/sh
# 물당번 기업용 켜고 끄기
#   bin/muldang.sh run      앞에서 켠다. systemd 가 이것을 쓴다
#   bin/muldang.sh start    뒤에서 켠다
#   bin/muldang.sh stop
#   bin/muldang.sh status
# 바꿀 수 있는 것: JAVA_HOME, JAVA_OPTS, MULDANG_CONFIG(설정 파일), MULDANG_DATA(기록과 설정 번호를 두는 폴더)
set -eu

HERE=$(cd "$(dirname "$0")/.." && pwd)
JAR="$HERE/lib/muldang-server.jar"
CONFIG="${MULDANG_CONFIG:-$HERE/config/application.properties}"
DATA="${MULDANG_DATA:-$HERE/data}"
PID_FILE="$DATA/muldang.pid"
LOG="$DATA/server.log"
OLDEST_JAVA=17

stop_with() {
  echo "멈춤: $*" >&2
  exit 1
}

# 켜기 전에 무엇이 모자라는지 본다
check() {
  if [ -n "${JAVA_HOME:-}" ]; then JAVA="$JAVA_HOME/bin/java"; else JAVA=java; fi
  command -v "$JAVA" >/dev/null 2>&1 || stop_with "자바가 없습니다. 자바 $OLDEST_JAVA 이상(21 이나 25 권장)을 설치하거나 JAVA_HOME 을 정해 주세요."
  # version "17.0.12" 는 17, 옛 version "1.8.0_402" 는 1 이 된다
  version=$("$JAVA" -version 2>&1 | sed -n 's/.*version "\([0-9]*\).*/\1/p' | head -n 1)
  [ "${version:-0}" -ge "$OLDEST_JAVA" ] || stop_with "자바 $OLDEST_JAVA 이상이 필요합니다. 지금은 $("$JAVA" -version 2>&1 | head -n 1) 입니다."
  [ -r "$CONFIG" ] || stop_with "설정 파일을 읽을 수 없습니다: $CONFIG
  config/application.properties.example 을 복사해 데이터베이스 주소와 비밀번호를 적어 주세요. (INSTALL.md 3)"
  mkdir -p "$DATA" 2>/dev/null && [ -w "$DATA" ] || stop_with "폴더에 쓸 수 없습니다: $DATA"
}

# 적어 둔 번호의 프로그램이 정말 물당번인지까지 본다
running() {
  [ -s "$PID_FILE" ] || return 1
  pid=$(cat "$PID_FILE")
  kill -0 "$pid" 2>/dev/null || return 1
  if [ -r "/proc/$pid/cmdline" ]; then args=$(tr '\0' ' ' < "/proc/$pid/cmdline"); else args=$(ps -o args= -p "$pid"); fi
  case "$args" in *muldang-server.jar*) return 0 ;; *) return 1 ;; esac
}

run() {
  # shellcheck disable=SC2086  # JAVA_OPTS 는 여러 낱말이다
  exec "$JAVA" ${JAVA_OPTS:-} -jar "$JAR" "--spring.config.additional-location=file:$CONFIG" "--muldang.data-dir=$DATA" "$@"
}

case "${1:-}" in
  run)
    check
    run
    ;;
  start)
    if running; then echo "이미 켜져 있습니다. (번호 $pid)"; exit 0; fi
    check
    began=$([ -f "$LOG" ] && wc -l < "$LOG" || echo 0)
    (run "--logging.file.name=$LOG" --logging.threshold.console=OFF) > "$DATA/start.log" 2>&1 < /dev/null &
    echo $! > "$PID_FILE"
    echo "켜는 중입니다. 기록: $LOG"
    waited=0
    while [ "$waited" -lt 120 ]; do
      if [ -f "$LOG" ] && tail -n "+$((began + 1))" "$LOG" | grep -q "Started App in"; then echo "켰습니다."; exit 0; fi
      if ! running && [ "$waited" -gt 1 ]; then break; fi
      sleep 1
      waited=$((waited + 1))
    done
    running && stop_with "2분이 지나도 켜지지 않았습니다. 기록을 확인해 주세요: $LOG"
    rm -f "$PID_FILE"
    { cat "$DATA/start.log"; [ -f "$LOG" ] && tail -n "+$((began + 1))" "$LOG" | sed -n '/^Description:/,$p'; } >&2 || true
    stop_with "켜지지 않았습니다. 기록: $LOG"
    ;;
  stop)
    if ! running; then rm -f "$PID_FILE"; echo "켜져 있지 않습니다."; exit 0; fi
    kill "$pid"
    waited=0
    while running; do
      [ "$waited" -lt 40 ] || stop_with "40초가 지나도 멈추지 않았습니다. (번호 $pid)"
      sleep 1
      waited=$((waited + 1))
    done
    rm -f "$PID_FILE"
    echo "멈췄습니다."
    ;;
  status)
    if running; then echo "켜져 있습니다. (번호 $pid)"; else echo "켜져 있지 않습니다."; exit 3; fi
    ;;
  *)
    sed -n '2,7p' "$0"
    exit 2
    ;;
esac
