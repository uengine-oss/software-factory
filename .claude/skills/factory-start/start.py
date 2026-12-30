"""Check launchd and Codex locks independently. Never replace an active collector."""
import fcntl
import os
from pathlib import Path
import plistlib
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
BOARD = ROOT/'change-board-cs'
STATE = Path.home()/'.claude/change-board'
POLL = STATE/'codex-poll'
LABEL = 'local.changeboard.collector'
PLIST = Path.home()/f'Library/LaunchAgents/{LABEL}.plist'
DOMAIN = f'gui/{os.getuid()}'


def locked():
    try:
        with (POLL/'watch.lock').open('rb') as stream:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except FileNotFoundError:
        return False
    except BlockingIOError:
        return True
    return False


def loaded():
    result = subprocess.run(['launchctl', 'print', DOMAIN+'/'+LABEL], capture_output=True, text=True)
    if result.returncode and 'Could not find service' not in result.stderr:
        raise SystemExit('launchd 상태 확인 실패 · 중복 기동 보류')
    return result.returncode == 0


def start(status):
    live = loaded()
    receiver = locked()
    print('수집기', '등록됨' if live else '중지됨', '· Codex 수신기', '실행 중' if receiver else '중지됨')
    snap = STATE/'snapshot.json'
    print('스냅숏', f'{int(time.time()-snap.stat().st_mtime)}초 전' if snap.exists() else '없음')
    if not status and not receiver:
        watchers = subprocess.run(['pgrep', '-f', r'[/](change|software-factory/scripts)/watch[.]sh( |$)'],
                                  capture_output=True)
        if watchers.returncode != 1:
            raise SystemExit('별도 감시 프로세스 또는 조회 오류 · 수신기 중복 기동 보류')
    if status or (live and receiver):
        return
    if not live:
        if receiver and not PLIST.exists():
            raise SystemExit('기존 수신기가 연결된 작업 공간 확인 필요')
        if PLIST.exists():
            args = plistlib.loads(PLIST.read_bytes())['ProgramArguments']
            if not Path(args[-1]).is_file() or Path(args[-1]).resolve() != (BOARD/'collector/collect.py').resolve():
                raise SystemExit('기존 수집기 경로 확인 필요')
            subprocess.run(['launchctl', 'bootstrap', DOMAIN, str(PLIST)], check=True)
        else:
            if not (BOARD/'collector/repos.json').is_file() or not (Path.home()/'.config/change-board/token.json').is_file():
                raise SystemExit('저장소 목록과 Google 연결 필요 · 설치 절차 진행')
            subprocess.run([sys.executable, 'collector/launchd.py', 'install'], cwd=BOARD, check=True)
        if not loaded():
            raise SystemExit('수집기 등록 미확인')
    if not locked():
        POLL.mkdir(mode=0o700, parents=True, exist_ok=True)
        script = BOARD/'tools/cs/receive.py'
        python = sys.executable
        if (POLL/'python-path').is_file() and script.parent == POLL:
            python = (POLL/'python-path').read_text().strip()
        env = {**os.environ, 'FACTORY_WORKSPACE':str(ROOT.parent)}
        with (POLL/'receive.log').open('ab') as log:
            cmd = [python, '-u', str(script)]
            subprocess.run(cmd + ['--prepare'], cwd=ROOT, env=env, check=True,
                           stdout=log, stderr=log, timeout=60)
            child = subprocess.Popen(cmd, cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
                                     stdout=log, stderr=log, start_new_session=True)
        for _ in range(50):
            time.sleep(.2)
            if locked() or child.poll() is not None:
                break
        if not locked():
            raise SystemExit('수신기 기동 미확인 · codex-poll/receive.log 확인')
    print('수집기 등록 및 Codex 수신기 잠금 확인')


if __name__ == '__main__':
    if sys.argv[1:] not in ([], ['--status']):
        raise SystemExit('start.py [--status]')
    os.umask(0o077)
    if sys.argv[1:]:
        start(True)
    else:
        import fcntl
        with open(__file__, 'rb') as guard:
            fcntl.flock(guard, fcntl.LOCK_EX)
            start(False)
