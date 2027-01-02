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
  echo "오류: $*" >&2
  exit 1
}

# 켜기 전에 무엇이 모자라는지 본다
check() {
  if [ -n "${JAVA_HOME:-}" ]; then JAVA="$JAVA_HOME/bin/java"; else JAVA=java; fi
  command -v "$JAVA" >/dev/null 2>&1 || stop_with "자바 실행 파일을 찾을 수 없습니다. 자바 $OLDEST_JAVA 이상(21 이나 25 권장)을 설치하거나 JAVA_HOME 에 자바 설치 경로를 지정해 주세요."
  # version "17.0.12" 는 17, 옛 version "1.8.0_402" 는 1 이 된다
  version=$("$JAVA" -version 2>&1 | sed -n 's/.*version "\([0-9]*\).*/\1/p' | head -n 1)
  [ "${version:-0}" -ge "$OLDEST_JAVA" ] || stop_with "자바 $OLDEST_JAVA 이상이 필요합니다. 현재 버전: $("$JAVA" -version 2>&1 | head -n 1). 자바 버전을 올린 뒤 다시 실행해 주세요."
  [ -r "$CONFIG" ] || stop_with "설정 파일을 읽을 수 없습니다: $CONFIG
  config/application.properties.example 을 복사해 데이터베이스 주소와 비밀번호를 입력해 주세요. (INSTALL.md 3)"
  mkdir -p "$DATA" 2>/dev/null && [ -w "$DATA" ] || stop_with "폴더에 파일을 쓸 수 없습니다: $DATA. 폴더 경로와 쓰기 권한을 확인해 주세요."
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
    if running; then echo "물당번 기업용이 이미 실행 중입니다. (프로그램 번호 $pid)"; exit 0; fi
    check
    began=$([ -f "$LOG" ] && wc -l < "$LOG" || echo 0)
    (run "--logging.file.name=$LOG" --logging.threshold.console=OFF) > "$DATA/start.log" 2>&1 < /dev/null &
    echo $! > "$PID_FILE"
    echo "물당번 기업용을 시작하고 있습니다. 서버 실행 기록: $LOG"
    waited=0
    while [ "$waited" -lt 120 ]; do
      if [ -f "$LOG" ] && tail -n "+$((began + 1))" "$LOG" | grep -q "Started App in"; then echo "물당번 기업용을 시작했습니다."; exit 0; fi
      if ! running && [ "$waited" -gt 1 ]; then break; fi
      sleep 1
      waited=$((waited + 1))
    done
    running && stop_with "2분이 지나도 물당번 기업용이 시작되지 않았습니다. 서버 실행 기록을 확인해 주세요: $LOG"
    rm -f "$PID_FILE"
    { cat "$DATA/start.log"; [ -f "$LOG" ] && tail -n "+$((began + 1))" "$LOG" | sed -n '/^Description:/,$p'; } >&2 || true
    stop_with "물당번 기업용을 시작하지 못했습니다. 서버 실행 기록을 확인해 주세요: $LOG"
    ;;
  stop)
    if ! running; then rm -f "$PID_FILE"; echo "물당번 기업용이 실행 중이 아닙니다."; exit 0; fi
    kill "$pid"
    waited=0
    while running; do
      [ "$waited" -lt 40 ] || stop_with "40초가 지나도 물당번 기업용이 종료되지 않았습니다. 실행 중인 프로그램을 확인해 주세요. (프로그램 번호 $pid)"
      sleep 1
      waited=$((waited + 1))
    done
    rm -f "$PID_FILE"
    echo "물당번 기업용을 종료했습니다."
    ;;
  status)
    if running; then echo "물당번 기업용이 실행 중입니다. (프로그램 번호 $pid)"; else echo "물당번 기업용이 실행 중이 아닙니다."; exit 3; fi
    ;;
  *)
    sed -n '2,7p' "$0"
    exit 2
    ;;
esac
