"""운영체제별 주기 실행(changeboard/scheduler.py) · 파일 잠금(changeboard/filelock.py).

설치 내용(plist · systemd 유닛 · crontab 줄 · 작업 스케줄러 XML)은 만들기만 해서 견주고, crontab 은 PATH 앞에 둔 가짜 crontab 으로
설치 · 다시 설치 · 해제까지 돈다(진짜 launchd · systemd · 작업 스케줄러는 건드리지 않음). 잠금은 같은 프로세스 · 다른 프로세스 둘 다 본다.
"""
import contextlib
import io
import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
import xml.etree.ElementTree as ET

import helpers as H
from changeboard import config, filelock, scheduler

HERE = os.path.dirname(os.path.abspath(__file__))
COLLECTOR = os.path.dirname(HERE)
SCHEDULE = os.path.join(COLLECTOR, "schedule.py")
NS = {"t": "http://schemas.microsoft.com/windows/2004/02/mit/task"}


class ShapesTest(unittest.TestCase):
    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.saved = dict(os.environ)
        os.environ["CHANGEBOARD_STATE_DIR"] = config.STATE_DIR
        os.environ["CHANGEBOARD_GOOGLE_TOKEN"] = "비밀"           # 비밀값 낱말이 든 이름은 옮기지 않는다
        os.environ["CHANGEBOARD_NO_KICK"] = "1"                  # 시험용 깨우기 끔도 옮기지 않는다

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.saved)
        self.env.__exit__()

    def test_choose(self):
        for v in scheduler.METHODS:
            self.assertEqual(scheduler.choose(v), v)
        with self.assertRaises(ValueError):
            scheduler.choose("windows")
        if sys.platform == "darwin":
            self.assertEqual(scheduler.choose(), "launchd")
        elif os.name == "nt":
            self.assertEqual(scheduler.choose(), "schtasks")
        else:
            self.assertIn(scheduler.choose(), ("systemd", "cron", None))

    def test_board_env(self):
        env = scheduler.board_env()
        self.assertEqual(env["CHANGEBOARD_LABEL"], config.LAUNCHD_LABEL)
        self.assertEqual(env["CHANGEBOARD_STATE_DIR"], config.STATE_DIR)
        self.assertNotIn("CHANGEBOARD_GOOGLE_TOKEN", env)
        self.assertNotIn("CHANGEBOARD_NO_KICK", env)

    def test_plist(self):
        d = scheduler.plist_dict()
        self.assertEqual((d["Label"], d["StartInterval"], d["RunAtLoad"], d["Nice"]), (config.LAUNCHD_LABEL, 60, True, 5))
        self.assertEqual(d["ProgramArguments"][1:], ["-W", "ignore", scheduler.COLLECT])
        self.assertEqual(d["EnvironmentVariables"]["LANG"], "ko_KR.UTF-8")
        self.assertTrue(d["EnvironmentVariables"]["PATH"].startswith("/") or ":" in d["EnvironmentVariables"]["PATH"])
        plistlib.loads(plistlib.dumps(d))                         # plist 로 쓸 수 있다

    def test_systemd_units(self):
        svc, tmr = scheduler.systemd_units()
        self.assertIn("Type=oneshot", svc)
        self.assertIn("\nKillMode=process\n", svc)               # 회차가 끝나도 따로 띄운 채점기는 남는다
        self.assertIn(scheduler._sd_quote(scheduler.COLLECT, True), svc)
        self.assertIn('Environment="CHANGEBOARD_LABEL=%s"' % config.LAUNCHD_LABEL, svc)
        self.assertIn('Environment="PYTHONUTF8=1"', svc)
        self.assertIn("StandardOutput=append:%s" % config.LAUNCHD_OUT, svc)
        self.assertNotIn("GOOGLE_TOKEN", svc)
        self.assertIn("OnUnitActiveSec=60s", tmr)
        self.assertIn("Unit=%s.service" % config.LAUNCHD_LABEL, tmr)
        self.assertIn("WantedBy=timers.target", tmr)
        # 지정자 · 변수 꼴은 그대로 남게
        self.assertEqual(scheduler._sd_quote('a%b "c" $d', True), '"a%%b \\"c\\" $$d"')

    def test_cron_line(self):
        line = scheduler.cron_line()
        self.assertTrue(line.startswith("* * * * * cd "))
        self.assertTrue(line.endswith("# changeboard:" + config.LAUNCHD_LABEL))
        self.assertIn(scheduler.COLLECT, line)
        self.assertIn(">> %s 2>&1" % config.LAUNCHD_OUT, line.replace("'", ""))
        self.assertIn("PYTHONUTF8=1", line)
        self.assertNotIn("GOOGLE_TOKEN", line)

    def test_cron_escapes_percent(self):
        saved = config.LAUNCHD_OUT
        config.LAUNCHD_OUT = os.path.join(config.STATE_DIR, "a%b.out")
        try:
            self.assertIn("a\\%b.out", scheduler.cron_line())
        finally:
            config.LAUNCHD_OUT = saved

    def test_task_xml(self):
        root = ET.fromstring(scheduler.task_xml().replace('encoding="UTF-16"', ""))
        g = lambda p: root.find(p, NS).text                     # noqa: E731
        self.assertEqual(g("t:Triggers/t:TimeTrigger/t:Repetition/t:Interval"), "PT1M")
        self.assertEqual(g("t:Settings/t:MultipleInstancesPolicy"), "IgnoreNew")
        self.assertEqual(g("t:Settings/t:DisallowStartIfOnBatteries"), "false")      # 노트북 배터리에서도 돈다
        self.assertEqual(g("t:Settings/t:StopIfGoingOnBatteries"), "false")
        self.assertEqual(g("t:Principals/t:Principal/t:LogonType"), "InteractiveToken")
        args = g("t:Actions/t:Exec/t:Arguments")
        self.assertTrue(args.startswith("-X utf8 -W ignore "))
        self.assertIn('"%s" run --env "%s"' % (scheduler.SCHEDULE, scheduler.env_file()), args)
        self.assertEqual(g("t:Actions/t:Exec/t:WorkingDirectory"), scheduler.COLLECTOR_DIR)
        self.assertEqual(scheduler.task_name('a\\b/c:d*e?"f<g>h|i'), "a-b-c-d-e-f-g-h-i")

    def test_decode_command_output(self):
        xml = '<?xml version="1.0" encoding="UTF-16"?><Task><Arguments>"C:\\공장\\schedule.py" run</Arguments></Task>'
        self.assertEqual(scheduler._decode(xml.encode("utf-16")), xml)          # BOM 있는 UTF-16
        self.assertEqual(scheduler._decode(xml.encode("utf-16-le")), xml)       # BOM 없는 UTF-16
        self.assertEqual(scheduler._decode(xml.encode("utf-8")), xml)

    def test_kick_cmd(self):
        lab = "com.example.changeboard.collector"
        self.assertEqual(scheduler.kick_cmd(lab, "systemd"), ["systemctl", "--user", "start", "--no-block", lab + ".service"])
        self.assertEqual(scheduler.kick_cmd(lab, "schtasks"), ["schtasks", "/Run", "/TN", lab])
        self.assertIsNone(scheduler.kick_cmd(lab, "cron"))       # crontab 은 깨울 수 없다 — 1분 안에 저절로
        if hasattr(os, "getuid"):
            self.assertEqual(scheduler.kick_cmd(lab, "launchd"), ["launchctl", "kickstart", "gui/%d/%s" % (os.getuid(), lab)])

    def test_print_does_not_install(self):
        for via in scheduler.METHODS:
            r = subprocess.run([sys.executable, SCHEDULE, "install", "--via", via, "--print"], cwd=COLLECTOR,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=dict(os.environ, CHANGEBOARD_STATE_DIR=config.STATE_DIR),
                               encoding="utf-8", errors="replace")
            self.assertEqual(r.returncode, 0, via + r.stderr)
            self.assertIn("collect.py" if via != "schtasks" else "schedule.py", r.stdout)
        self.assertFalse(os.path.exists(os.path.join(config.STATE_DIR, "schedule-env.json")))

    def test_old_name_same_commands(self):
        r = subprocess.run([sys.executable, os.path.join(COLLECTOR, "launchd.py"), "nope"], stdout=subprocess.PIPE,
                           encoding="utf-8", errors="replace")
        self.assertEqual(r.returncode, 2)
        self.assertIn("install", r.stdout)


class RunJobTest(unittest.TestCase):
    """작업 스케줄러가 부르는 한 회차(run) — 출력은 launchd.out 에, 종료 코드는 그대로."""

    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.saved = scheduler.COLLECT
        scheduler.COLLECT = os.path.join(config.STATE_DIR, "fake_collect.py")
        os.makedirs(config.STATE_DIR, exist_ok=True)
        with open(scheduler.COLLECT, "w", encoding="utf-8") as f:
            f.write("import sys, os\nprint('한 회차 · %s' % os.path.basename(os.getcwd()))\nsys.stderr.write('경고 줄\\n')\nsys.exit(3)\n")

    def tearDown(self):
        scheduler.COLLECT = self.saved
        self.env.__exit__()

    def test_run_job(self):
        out0 = sys.stdout
        self.assertEqual(scheduler.run_job(), 3)
        self.assertIs(sys.stdout, out0)
        with open(config.LAUNCHD_OUT, encoding="utf-8") as f:
            text = f.read()
        self.assertIn("한 회차 · collector", text)
        self.assertIn("경고 줄", text)


@unittest.skipIf(os.name == "nt", "가짜 crontab 은 POSIX 셸 스크립트")
class CronInstallTest(unittest.TestCase):
    """가짜 crontab(PATH 앞) — 다른 줄은 지키고, 다시 설치하면 한 줄, 해제하면 그 줄만 지운다."""

    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.bin = tempfile.mkdtemp(prefix="cb-cron-")
        self.tab = os.path.join(self.bin, "tab")
        with open(os.path.join(self.bin, "crontab"), "w") as f:
            f.write(textwrap.dedent("""\
                #!/bin/sh
                T="%s"
                if [ "$1" = "-l" ]; then [ -f "$T" ] || { echo "no crontab for tester" >&2; exit 1; }; cat "$T"; exit 0; fi
                if [ "$1" = "-" ]; then cat > "$T"; exit 0; fi
                exit 2
                """ % self.tab))
        os.chmod(os.path.join(self.bin, "crontab"), 0o755)
        self.path = os.environ["PATH"]
        os.environ["PATH"] = self.bin + os.pathsep + self.path

    def tearDown(self):
        os.environ["PATH"] = self.path
        shutil.rmtree(self.bin, ignore_errors=True)
        self.env.__exit__()

    def lines(self):
        with open(self.tab, encoding="utf-8") as f:
            return f.read().splitlines()

    def test_install_reinstall_uninstall(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(scheduler.install("cron"), 0)
        self.assertIn("올림: %s" % config.LAUNCHD_LABEL, out.getvalue())
        self.assertEqual(len(self.lines()), 1)
        with open(self.tab, "a", encoding="utf-8") as f:
            f.write("0 3 * * * echo 남의 줄\n")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(scheduler.install("cron"), 0)               # 다시 설치해도 한 줄
        mine = [x for x in self.lines() if x.endswith("# changeboard:" + config.LAUNCHD_LABEL)]
        self.assertEqual(len(mine), 1)
        d = scheduler.describe("cron")
        self.assertTrue(d["installed"])
        self.assertIn(scheduler.COLLECT, d["target"])
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(scheduler.uninstall("cron"), 0)
        self.assertEqual(self.lines(), ["0 3 * * * echo 남의 줄"])
        self.assertFalse(scheduler.describe("cron")["installed"])


class FileLockTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="cb-lock-")
        self.path = os.path.join(self.dir, "sub", "x.lock")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_same_process_second_open_is_blocked(self):
        with filelock.held(self.path):
            with self.assertRaises(BlockingIOError):
                with filelock.held(self.path, blocking=False):
                    pass
        with filelock.held(self.path, blocking=False):           # 풀린 뒤에는 잡힌다
            pass

    def test_other_process_waits(self):
        code = ("import sys; sys.path.insert(0, %r)\nfrom changeboard import filelock\n"
                "try:\n    filelock.lock(filelock.open_lock(%r), blocking=False)\nexcept BlockingIOError:\n    sys.exit(7)\n"
                "sys.exit(0)\n") % (COLLECTOR, self.path)
        with filelock.held(self.path):
            self.assertEqual(subprocess.call([sys.executable, "-c", code]), 7)
        self.assertEqual(subprocess.call([sys.executable, "-c", code]), 0)

    def test_windows_branch_with_fake_msvcrt(self):
        """Windows 갈래(msvcrt.locking) — 가짜 msvcrt 로: 첫 바이트를 잠그고, 못 잡으면 BlockingIOError, 기다리면 다시 시도."""
        import importlib.util
        import types
        held = {}
        fake = types.SimpleNamespace(LK_NBLCK=2, LK_UNLCK=0, calls=[], release_after=None)

        def locking(fd, mode, n):
            fake.calls.append((fd, mode, os.lseek(fd, 0, os.SEEK_CUR), n))
            if mode == fake.LK_UNLCK:
                held.pop("owner", None)
                return
            if held.get("owner") not in (None, fd):
                if fake.release_after is not None:
                    fake.release_after -= 1
                    if fake.release_after <= 0:
                        held.pop("owner")
                raise PermissionError(13, "Permission denied")
            held["owner"] = fd
        fake.locking = locking
        saved = {k: sys.modules.get(k) for k in ("fcntl", "msvcrt")}
        sys.modules["fcntl"], sys.modules["msvcrt"] = None, fake      # import fcntl → ImportError(Windows 처럼)
        try:
            spec = importlib.util.spec_from_file_location("filelock_nt", os.path.join(COLLECTOR, "changeboard", "filelock.py"))
            nt = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(nt)
        finally:
            for k, v in saved.items():
                if v is None:
                    sys.modules.pop(k, None)
                else:
                    sys.modules[k] = v
        self.assertIsNone(nt.fcntl)
        nt.WAIT_STEP = 0.001
        a, b = nt.open_lock(self.path), nt.open_lock(self.path)
        try:
            a.write("x")                                       # "a+" 라 위치가 끝이어도 잠금은 첫 바이트
            a.flush()
            nt.lock(a)
            self.assertEqual(fake.calls[-1][1:], (fake.LK_NBLCK, 0, 1))
            with self.assertRaises(BlockingIOError):
                nt.lock(b, blocking=False)
            fake.release_after = 3                              # 세 번째 시도에 풀림 — 기다리는 잠금은 다시 시도해 잡는다
            nt.lock(b)
            self.assertEqual(held["owner"], b.fileno())
            nt.unlock(b)
            self.assertNotIn("owner", held)
            nt.unlock(b)                                       # 두 번 풀어도 오류 없음
        finally:
            a.close()
            b.close()

    def test_lock_file_is_not_truncated(self):
        os.makedirs(os.path.dirname(self.path))
        with open(self.path, "w") as f:
            f.write("x")
        with filelock.held(self.path):
            pass
        with open(self.path) as f:
            self.assertEqual(f.read(), "x")


if __name__ == "__main__":
    unittest.main()
