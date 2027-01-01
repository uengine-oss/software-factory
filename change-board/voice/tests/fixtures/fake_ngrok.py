"""가짜 ngrok — 시험에서 VOICE_NGROK_BIN 으로 쓴다(진짜 ngrok · 네트워크 없이 켜기 · 끄기 · 오류 · 시간 초과).

  fake_ngrok.py http http://127.0.0.1:<포트> --log stdout --log-format json --inspect=false

진짜 ngrok 3.x 처럼 JSON 기록 줄을 stdout 에 쓰고 「started tunnel」 줄의 url 로 「공개 주소」를 알린다.
공개 주소는 내보내라고 받은 주소 그대로(http://127.0.0.1:<포트>) — 시험이 그 주소로 외부 전용 서버에 닿는다.
FAKE_NGROK_MODE: ok(기본) · error108(계정 한도 오류로 끝) · hang(주소를 주지 않음) · die(주소를 준 뒤 FAKE_NGROK_DIE_AFTER 초에 끝)
FAKE_NGROK_ARGS: 받은 인자 · pid · 환경 변수 이름을 JSON 한 줄씩 덧붙일 파일.
"""
import json
import os
import signal
import sys
import time


def log(**row):
    row.setdefault("t", time.strftime("%Y-%m-%dT%H:%M:%S"))
    sys.stdout.write(json.dumps(row) + "\n")
    sys.stdout.flush()


def main() -> int:
    args = sys.argv[1:]
    mode = os.environ.get("FAKE_NGROK_MODE", "ok")
    rec = os.environ.get("FAKE_NGROK_ARGS")
    if rec:
        with open(rec, "a") as f:
            f.write(json.dumps({"pid": os.getpid(), "args": args, "env": sorted(os.environ)}) + "\n")
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    addr = args[1] if len(args) > 1 else "http://127.0.0.1:0"
    log(lvl="info", msg="no configuration paths supplied")
    log(lvl="info", msg="client session established", obj="tunnels.session")
    if mode == "error108":
        log(lvl="eror", msg="session closing", obj="tunnels.session",
            err="authentication failed: Your account is limited to 1 simultaneous ngrok agent sessions.\n\nERR_NGROK_108\n")
        return 1
    if mode == "hang":
        while True:
            time.sleep(1)
    log(lvl="info", msg="tunnel session started", obj="tunnels.session")
    log(lvl="info", msg="started tunnel", obj="tunnels", name="command_line", addr=addr, url=addr)
    die_after = float(os.environ.get("FAKE_NGROK_DIE_AFTER", "0") or 0)
    t0 = time.time()
    while True:
        time.sleep(0.2)
        log(lvl="info", msg="join connections", obj="join", id="x", l=addr, r="203.0.113.9:443")
        if mode == "die" and time.time() - t0 >= die_after:
            return 3


if __name__ == "__main__":
    sys.exit(main())
