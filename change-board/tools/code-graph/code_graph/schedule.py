"""Hourly `code-graph update` on macOS (launchd) · Linux (cron) · Windows (Task Scheduler).

Why a tick and not a hook into the collector: `update` costs one `git rev-parse` per repository when nothing moved, so
an hourly tick is the lightest reliable trigger — it also catches merges made outside the board. The collector can still
call `code-graph update --repo <short>` after a merge / archive when you want it sooner (optional, documented).
"""
import os, plistlib, subprocess, sys
from pathlib import Path

from .paths import home, tool_dir

LABEL = 'local.changeboard.code-graph'
TASK = 'ChangeBoardCodeGraph'
MARK = '# change-board code-graph'

def _cmd():
    launcher = tool_dir() / 'bin' / 'code-graph'
    return [sys.executable, str(launcher), 'update', '--quiet']

def _plist():
    return Path.home() / 'Library' / 'LaunchAgents' / f'{LABEL}.plist'

def spec(every_min=60):
    return {'Label': LABEL, 'ProgramArguments': _cmd(), 'StartInterval': every_min * 60, 'RunAtLoad': False, 'ProcessType': 'Background',
            'Nice': 10, 'LowPriorityIO': True, 'StandardOutPath': str(home() / 'update.log'), 'StandardErrorPath': str(home() / 'update.log'),
            'EnvironmentVariables': {'PATH': '/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin', 'PYTHONDONTWRITEBYTECODE': '1'}}

def install(every_min=60, dry=False):
    home().mkdir(parents=True, exist_ok=True)
    if sys.platform == 'darwin':
        if dry:
            return plistlib.dumps(spec(every_min)).decode()
        p = _plist()
        p.parent.mkdir(parents=True, exist_ok=True)
        domain = f'gui/{os.getuid()}'
        if p.exists():
            subprocess.run(['launchctl', 'bootout', f'{domain}/{LABEL}'], capture_output=True)
        p.write_bytes(plistlib.dumps(spec(every_min)))
        r = subprocess.run(['launchctl', 'bootstrap', domain, str(p)], capture_output=True, encoding='utf-8', errors='replace')
        return 'launchd 에 올렸어요' if r.returncode == 0 else f'launchctl 실패: {r.stderr.strip()}'
    if os.name == 'nt':
        cmd = ' '.join(f'"{c}"' for c in _cmd())
        args = ['schtasks', '/Create', '/F', '/SC', 'MINUTE', '/MO', str(every_min), '/TN', TASK, '/TR', cmd]
        if dry:
            return ' '.join(args)
        r = subprocess.run(args, capture_output=True, encoding='utf-8', errors='replace')
        return '작업 스케줄러에 올렸어요' if r.returncode == 0 else f'schtasks 실패: {r.stderr.strip()}'
    line = f"0 * * * * nice -n 10 {' '.join(_cmd())} >> {home() / 'update.log'} 2>&1 {MARK}"
    if dry:
        return line
    cur = subprocess.run(['crontab', '-l'], capture_output=True, encoding='utf-8', errors='replace')
    keep = [l for l in (cur.stdout.splitlines() if cur.returncode == 0 else []) if MARK not in l]
    r = subprocess.run(['crontab', '-'], input='\n'.join(keep + [line]) + '\n', encoding='utf-8', errors='replace', capture_output=True)
    return 'cron 에 올렸어요' if r.returncode == 0 else f'crontab 실패: {r.stderr.strip()}'

def uninstall():
    if sys.platform == 'darwin':
        subprocess.run(['launchctl', 'bootout', f'gui/{os.getuid()}/{LABEL}'], capture_output=True)
        try:
            _plist().unlink()
        except OSError:
            pass
        return '내렸어요'
    if os.name == 'nt':
        r = subprocess.run(['schtasks', '/Delete', '/F', '/TN', TASK], capture_output=True, encoding='utf-8', errors='replace')
        return '내렸어요' if r.returncode == 0 else r.stderr.strip()
    cur = subprocess.run(['crontab', '-l'], capture_output=True, encoding='utf-8', errors='replace')
    keep = [l for l in (cur.stdout.splitlines() if cur.returncode == 0 else []) if MARK not in l]
    subprocess.run(['crontab', '-'], input='\n'.join(keep) + ('\n' if keep else ''), encoding='utf-8', errors='replace', capture_output=True)
    return '내렸어요'

def status():
    if sys.platform == 'darwin':
        r = subprocess.run(['launchctl', 'print', f'gui/{os.getuid()}/{LABEL}'], capture_output=True, encoding='utf-8', errors='replace')
        return {'scheduled': r.returncode == 0, 'kind': 'launchd'}
    if os.name == 'nt':
        r = subprocess.run(['schtasks', '/Query', '/TN', TASK], capture_output=True, encoding='utf-8', errors='replace')
        return {'scheduled': r.returncode == 0, 'kind': 'schtasks'}
    cur = subprocess.run(['crontab', '-l'], capture_output=True, encoding='utf-8', errors='replace')
    return {'scheduled': cur.returncode == 0 and MARK in cur.stdout, 'kind': 'cron'}
