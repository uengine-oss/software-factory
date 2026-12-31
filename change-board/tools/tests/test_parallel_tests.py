"""board/parallel-screen-tests — 나란히 도는 시험(test-all.mjs) · 여럿이 쓰는 시험 자리(reclock.sh) · 기다림의 몫(wait-share.py).
브라우저도 진짜 잠금 폴더도 쓰지 않는다. 자리는 임시 폴더에 옮겨 온 reclock.sh 로 본다."""
import datetime
import importlib.util
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
ROOT = os.path.dirname(TOOLS)
ALL = os.path.join(ROOT, "dashboard", "tools", "test-all.mjs")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def until(ok, sec=15):
    end = time.time() + sec
    while time.time() < end:
        if ok():
            return True
        time.sleep(0.05)
    return False


# test.mjs 와 같은 약속(--list · SHARD · RESULTS · --shots)을 지키는 작은 시험 파일. MODE 로 고장을 낸다
FAKE = r"""
import fs from 'node:fs'
import path from 'node:path'
const argv = process.argv, list = argv.includes('--list'), [k, n] = (process.env.SHARD || '1/1').split('/').map(Number)
const names = ['a', 'b', 'c', 'd', 'e', 'f', 'g'], mode = process.env.MODE || ''
if (list) { console.log(JSON.stringify(names)); process.exit(0) }
process.stdin.on('end', () => process.exit(3)).resume()
const note = (o) => fs.appendFileSync(process.env.RESULTS, JSON.stringify(o) + '\n')
const shots = argv[argv.indexOf('--shots') + 1]; fs.mkdirSync(shots, { recursive: true })
fs.appendFileSync(process.env.SEEN, JSON.stringify({ tmp: process.env.TMPDIR, shots, pid: process.pid }) + '\n')
const problems = []
for (let i = 0; i < names.length; i++) {
  if (i % n !== k - 1) continue
  if (mode === 'die' && i === 4) process.kill(process.pid, 'SIGKILL')
  if (mode === 'quit' && i === 4) process.exit(0)
  if (mode === 'skip' && i === 4) continue
  if (mode === 'hang' && i === 4) await new Promise((r) => setTimeout(r, 60000))
  if (mode === 'slow') await new Promise((r) => setTimeout(r, 60000))
  if (mode === 'problem' && i === 4) problems.push('화면이 넘침')
  const bad = mode === 'fail' && i === 4
  fs.writeFileSync(path.join(shots, (mode === 'clash' ? 'same' : names[i]) + '.png'), 'x')
  note({ i, name: mode === 'rename' && i === 4 ? 'z' : names[i], state: bad ? 'FAIL' : 'ok', why: bad ? '까닭' : undefined, ms: 1 })
}
if (mode !== 'noend') note({ end: true, problems })
process.exit(mode === 'fail' && 4 % n === k - 1 ? 1 : 0)
"""


class RunAll(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)
        self.fake, self.seen = os.path.join(self.d, "fake.mjs"), os.path.join(self.d, "seen")
        with open(self.fake, "w") as f:
            f.write(FAKE)

    def env(self, mode, **kw):
        return dict(os.environ, TEST_FILE=self.fake, SEEN=self.seen, MODE=mode, **kw)

    def go(self, mode="", *args, **kw):
        r = subprocess.run(["node", ALL, "--groups", "3", *args], capture_output=True, text=True, env=self.env(mode, **kw), timeout=60)
        return r.returncode, r.stdout

    def rows(self):
        with open(self.seen) as f:
            return [json.loads(l) for l in f]

    def test_all_pass_same_order_and_own_folders(self):
        shots = os.path.join(self.d, "shots")
        code, out = self.go("", "--shots", shots)
        self.assertEqual(code, 0, out)
        self.assertEqual([l[5:] for l in out.splitlines() if l.startswith("ok  ")], list("abcdefg"))
        self.assertIn("7/7 ok · 묶음 3", out)
        self.assertEqual(sorted(os.listdir(shots)), [c + ".png" for c in "abcdefg"])
        rows = self.rows()
        self.assertEqual((len({r["tmp"] for r in rows}), len({r["shots"] for r in rows})), (3, 3))
        self.assertFalse(any(os.path.exists(r["tmp"]) for r in rows))       # 끝나면 남기지 않는다

    def test_each_runs_every_test_alone(self):
        code, out = self.go("", "--each")
        self.assertEqual((code, len(self.rows())), (0, 7), out)

    def test_every_breakage_fails_the_whole(self):
        for mode, word in (("fail", "FAIL e"), ("problem", "화면이 넘침"), ("die", "도중에 죽음(SIGKILL)"), ("quit", "도중에 죽음"), ("skip", "시험 이름이 나누기 전과 다름"),
                           ("rename", "시험 이름이 나누기 전과 다름"), ("noend", "도중에 죽음")):
            code, out = self.go(mode)
            self.assertEqual(code, 1, mode)
            self.assertIn(word, out, mode)
        code, out = self.go("clash", "--shots", os.path.join(self.d, "s"))
        self.assertEqual(code, 1)
        self.assertIn("사진 이름이 겹침", out)

    def test_hung_group_is_stopped_and_fails(self):
        t = time.time()
        code, out = self.go("hang", QUIET_MS="1500")
        self.assertEqual(code, 1)
        self.assertIn("끝난 시험이 없어 멈춤", out)
        self.assertLess(time.time() - t, 30)

    def test_groups_end_when_the_runner_is_stopped_or_killed(self):
        for sig in (signal.SIGTERM, signal.SIGKILL):
            open(self.seen, "w").close()
            p = subprocess.Popen(["node", ALL, "--groups", "3"], env=self.env("slow"), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.assertTrue(until(lambda: len(self.rows()) == 3))
            pids = [r["pid"] for r in self.rows()]
            p.send_signal(sig)
            self.assertNotEqual(p.wait(20), 0)

            def gone():
                return not any(subprocess.run(["ps", "-p", str(x)], capture_output=True).returncode == 0 for x in pids)
            self.assertTrue(until(gone), sig)
            if sig == signal.SIGKILL:
                shutil.rmtree(os.path.dirname(os.path.dirname(self.rows()[0]["tmp"])), True)      # 강제로 끝나면 임시 폴더는 남는다


class Seats(unittest.TestCase):
    """임시 폴더의 reclock.sh — 실제 자리(~/.claude/tools/notes)는 건드리지 않는다. 상한은 둘로 바꿔 본다(여럿이 쓰는 길까지)."""
    cap = 2

    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.sh = os.path.join(self.d, "reclock.sh")
        with open(os.path.join(TOOLS, "change-tools", "reclock.sh")) as f:
            code, n = re.subn(r"(= test \] && SLOTS=)\d+", r"\g<1>%d" % self.cap, f.read())
        self.assertEqual(n, 1)
        with open(self.sh, "w") as f:
            f.write(code)
        self.log, self.ps = os.path.join(self.d, "log"), []
        self.addCleanup(self.end)

    def end(self):
        for p in self.ps:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except OSError:
                pass
            p.wait()
        shutil.rmtree(self.d, True)

    def run_(self, name, cmd, lock="test", **env):
        p = subprocess.Popen(["/bin/bash", self.sh, "run", name, "--", "/bin/bash", "-c", "echo %s >> %s; %s" % (name, self.log, cmd)],
                             env=dict(os.environ, RECLOCK_LOCK=lock, **env), start_new_session=True)
        self.ps.append(p)
        return p

    def started(self):
        try:
            with open(self.log) as f:
                return f.read().split()
        except OSError:
            return []

    def hold(self, name):
        """파일이 생길 때까지 자리를 잡고 있는 시험. → 놓게 하는 함수"""
        gate = os.path.join(self.d, "go-" + name)
        p = self.run_(name, "while [ ! -e %s ]; do sleep 0.05; done" % gate)
        self.assertTrue(until(lambda: name in self.started()), name)
        return p, lambda: open(gate, "w").close()

    def fill(self):
        return [self.hold("h%d" % i) for i in range(self.cap)]

    def test_cap_then_next_and_exit_code(self):
        held = self.fill()
        late = self.run_("late", "exit 7")
        time.sleep(2.5)
        self.assertNotIn("late", self.started())
        held[0][1]()
        self.assertEqual(late.wait(15), 7)

    def test_recording_seat_is_separate_and_single(self):
        self.fill()
        a = self.run_("rec1", "sleep 2", "rec")
        self.assertTrue(until(lambda: "rec1" in self.started()))         # 시험 자리가 꽉 차도 녹화는 들어간다
        b = self.run_("rec2", "true", "rec")
        time.sleep(1)
        self.assertNotIn("rec2", self.started())
        self.assertEqual((a.wait(15), b.wait(15)), (0, 0))
        self.assertFalse(os.path.exists(os.path.join(self.d, "rec.lock")))

    def test_higher_value_goes_first(self):
        held = self.fill()
        self.run_("low", "sleep 0.1", RECLOCK_BV="5")
        time.sleep(1.2)
        self.run_("high", "sleep 0.1", RECLOCK_BV="30")
        time.sleep(1.2)
        held[0][1]()
        self.assertTrue(until(lambda: {"low", "high"} <= set(self.started())))
        got = self.started()
        self.assertLess(got.index("high"), got.index("low"))

    def test_killed_run_frees_the_seat_but_not_while_its_command_lives(self):
        held = self.fill()
        os.kill(held[0][0].pid, signal.SIGKILL)                            # 셸만 강제로 끝남 — 시험은 살아 있다
        held[0][0].wait()
        late = self.run_("late", "true")
        time.sleep(2.5)
        self.assertNotIn("late", self.started())
        held[0][1]()                                                       # 시험까지 끝나면 지우는 사람이 없어도 풀린다
        self.assertEqual(late.wait(15), 0)

    def test_finished_run_frees_the_seat_even_if_it_left_a_program(self):
        for i in range(self.cap):
            self.assertEqual(self.run_("left%d" % i, "sleep 30 & true").wait(15), 0)
        self.assertEqual(self.run_("next", "true").wait(15), 0)

    def test_leftover_ticket_of_another_program_does_not_block(self):
        q = os.path.join(self.d, "test.lock.wait")
        os.makedirs(q)
        other = subprocess.Popen(["/bin/sleep", "30"], start_new_session=True)
        self.ps.append(other)
        with open(os.path.join(q, str(other.pid)), "w") as f:
            f.write("1000 1 gone\n")                                       # 끝난 일의 이름표와 같은 번호를 다른 프로그램이 쓰고 있다
        self.assertEqual(self.run_("me", "true").wait(15), 0)

    def test_reader_shows_live_seats_only(self):
        rw = load("resource_watch", os.path.join(TOOLS, "resource-watch.py"))
        cg = load("congestion", os.path.join(TOOLS, "congestion.py"))
        rw.LOCKS = self.d
        held = self.fill()
        late = self.run_("late", "true")
        self.assertTrue(until(lambda: late.pid in rw.waiting_at()))
        see = lambda: cg.gather([p for p in rw.procs()], rw.locks(rw.procs())["held"], {}, {}, [], time.time(), rw.waiting_at())
        s = see()["test"]
        self.assertEqual(sorted(r["name"] for r in [s["held"]] + s.get("also", [])), ["h%d" % i for i in range(self.cap)])
        self.assertIn("late", [r["name"] for r in s["wait"]])
        self.assertEqual(cg.holding(s).count("BV"), self.cap)
        for p, _ in held:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait()
        late.wait(15)
        with open(os.path.join(self.d, "test.1.lock", "owner"), "w") as f:
            f.write("gone %d 1 1\n" % os.getpid())                         # 끝난 일의 번호를 살아 있는 다른 프로그램이 쓰는 경우
        self.assertIsNone(see()["test"]["held"])                           # 강제로 끝난 이름은 남아 있어도 잡은 것이 아니다



class SeatsAsShipped(Seats):
    """설치할 상한(하나)으로 같은 것을 본다."""
    cap = 1


class WaitShare(unittest.TestCase):
    def test_short_dates_after_new_year(self):
        ws, d = load("wait_share", os.path.join(TOOLS, "wait-share.py")), datetime.date(2027, 1, 2)
        self.assertEqual([ws.full(s, d) for s in ("12-30", "01-02", "2026-12-26")], ["2026-12-30", "2027-01-02", "2026-12-26"])

    def test_numbers_only_and_overlap_once(self):
        ws = load("wait_share", os.path.join(TOOLS, "wait-share.py"))
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        sub = os.path.join(d, "p", "s", "subagents")
        os.makedirs(sub)
        at = lambda m: "2026-12-30T03:%02d:00.000Z" % m
        use = lambda m, i, cmd, **kw: {"type": "assistant", "timestamp": at(m), "message": {"content": [{"type": "tool_use", "id": i, "name": "Bash", "input": dict(command=cmd, **kw)}]}}
        res = lambda m, i: {"type": "user", "timestamp": at(m), "message": {"content": [{"type": "tool_result", "tool_use_id": i, "content": "SECRET-OUT"}]}}
        rows = [use(0, "a", "until [ -e rec.lock ]; do sleep 5; done; echo SECRET"), use(5, "b", "sleep 300; cat test.log"), res(10, "a"), res(20, "b"),   # 20분(겹침 한 번)
                use(20, "c", "node x.js"), res(30, "c"),                                                                                              # 일한 10분
                use(30, "d", "node dashboard/tools/test-all.mjs", run_in_background=True), res(30, "d"),
                {"type": "user", "timestamp": at(40), "message": {"content": "<task-notification> done"}},                                          # 알림 10분
                use(40, "e", "RECLOCK_LOCK=test reclock.sh run x -- y"), res(50, "e")]
        with open(os.path.join(sub, "agent-1.jsonl"), "w") as f:
            f.write("\n".join(json.dumps(r) for r in rows) + "\n깨진 줄\n")
        r = ws.tally([ws.read(os.path.join(sub, "agent-1.jsonl"))], "2026-12-30", "2026-12-30")["2026-12-30"]
        self.assertEqual([r[k] / 60 for k in ("tool", "loop", "notice", "seat")], [40, 20, 10, 10])
        self.assertAlmostEqual(ws.share(r), 30 / 50)
        out = subprocess.run([sys.executable, os.path.join(TOOLS, "wait-share.py"), "--root", d, "--from", "2026-12-30", "--to", "2026-12-30"], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("60%", out.stdout)
        for w in ("SECRET", "agent-1", "node"):
            self.assertNotIn(w, out.stdout)


if __name__ == "__main__":
    unittest.main()
