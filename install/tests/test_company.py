"""학습용 회사 켜기 · 끄기(company.py) — 임시 폴더에 설치 폴더를 흉내 내 명령 그대로 부른다. 지금 쓰는 보드 · git 설정은 건드리지 않는다.

제품 셋과 방문 기록 수집 도구는 작은 대역이다. 진짜 제품의 시험은 templates/company/<제품> 에 있다.
"""
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
NODE = shutil.which("node")
COMPANY = json.loads((ROOT / "templates/company/company.json").read_text(encoding="utf-8"))
JAVA = next(p for p in COMPANY["projects"] if p["id"] == "server")               # 대역은 Maven 대신 아래의 mvnw 가 켠다
SHORTS = [p["short"] for p in COMPANY["projects"]]
# 켜지면 받은 환경을 그대로 답하는 서버 — 어느 포트와 주소를 받았는지 본다
SERVER = """import { createServer } from 'node:http'
const at = process.argv.indexOf('--port'), { PORT, GROWTH_TO, SERVICE_URL, SITE_URL } = process.env
createServer((req, res) => res.end(JSON.stringify({ PORT, GROWTH_TO, SERVICE_URL, SITE_URL, args: process.argv.slice(2) }))).listen(Number(at > 0 ? process.argv[at + 1] : PORT), '127.0.0.1')
"""
FILES = {
    JAVA["dir"]: {"mvnw": "#!/bin/sh\nnode app.mjs\n", "mvnw.cmd": "@node app.mjs\r\n", "app.mjs": SERVER, "README.md": "기업용\n", ".gitignore": "/target/\n/data/\n", "target/old.class": "x"},
    "service": {"server.mjs": SERVER, "growth.plan.json": "{}", ".gitignore": "/data/\n"},
    "site": {"preview.mjs": SERVER, "growth.plan.json": "{}", ".gitignore": "node_modules/\n", "node_modules/big.js": "x",
             "package.json": '{"name":"s","version":"1.0.0","scripts":{"preview":"node preview.mjs"}}',
             "package-lock.json": '{"name":"s","version":"1.0.0","lockfileVersion":3,"packages":{"":{"name":"s","version":"1.0.0"}}}'},
}


def write(path, text, run=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))
    if run:
        path.chmod(0o755)


@unittest.skipUnless(NODE and shutil.which("npm"), "Node 가 없음")
class CompanyTests(unittest.TestCase):
    def setUp(self):
        self.ws = Path(os.path.realpath(tempfile.mkdtemp()))
        self.addCleanup(self.clean)
        skip = shutil.ignore_patterns("__pycache__", "node_modules", "tests", "repos.json", ".venv", "private")
        for d in ("install", "change-board/collector", "change-board/loop", "templates/company/contracts", "maintainers"):
            shutil.copytree(ROOT / d, self.ws / d, ignore=skip)
        write(self.ws / "templates/company/company.json", json.dumps(COMPANY, ensure_ascii=False))
        for product, files in FILES.items():
            for name, text in files.items():
                write(self.ws / "templates/company" / product / name, text)
        write(self.ws / "change-board/growth/growth.mjs", SERVER)
        for name in ("growth.js", "growth.css"):
            write(self.ws / "change-board/growth/web" / name, "/* 방문 기록 수집 */\n")
        self.tool("javac", "echo javac 99.0.1", "@echo javac 99.0.1")
        self.tool("unzip", "exit 0", "@exit /b 0")
        self.tool("openspec", 'case "$4" in *"$(cat "$0.broken" 2>/dev/null || echo none)"*) exit 1;; esac; mkdir -p "$4/openspec"', '@mkdir "%~4\\openspec"')
        write(self.ws / "gitconfig", "")
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("CHANGEBOARD_", "CHANGE_", "GIT_")) and k != "JAVA_HOME"}
        self.env.update(PATH=str(self.ws / "bin") + os.pathsep + os.environ["PATH"], CHANGEBOARD_ENV_FILE=os.devnull, CHANGEBOARD_NO_KICK="1", PYTHONUTF8="1",
                        GIT_CONFIG_GLOBAL=str(self.ws / "gitconfig"), GIT_CONFIG_NOSYSTEM="1")
        self.repos = self.ws / "change-board/collector/repos.json"
        self.repos.write_text(json.dumps({"repos": [{"short": "practice", "repo": None, "paths": [str(self.ws / "practice")]}]}), encoding="utf-8")

    def clean(self):
        if (self.ws / ".change-board/company/run.json").exists():
            self.company("stop")

        def writable(fn, name, _):
            os.chmod(name, stat.S_IWRITE)
            fn(name)
        shutil.rmtree(self.ws, onerror=writable)

    def tool(self, name, sh, cmd):
        write(self.ws / "bin" / name, "#!/bin/sh\n%s\n" % sh, run=True)
        write(self.ws / "bin" / (name + ".cmd"), cmd + "\r\n")

    def company(self, *args, code=0):
        r = subprocess.run([sys.executable, str(self.ws / "install/setup.py"), "company"] + list(args), cwd=self.ws, env=self.env, capture_output=True, encoding="utf-8", timeout=180)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        return r.stdout

    def status(self):
        return json.loads(self.company("--json"))

    def rows(self):
        return json.loads(self.repos.read_text(encoding="utf-8"))["repos"]

    def shorts(self):
        return [r["short"] for r in self.rows()]

    def git(self, name, *args):
        r = subprocess.run(["git", "-C", str(self.ws / "company" / name)] + list(args), env=self.env, capture_output=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()

    def commit(self, name, file, text):
        write(self.ws / "company" / name / file, text)
        self.git(name, "add", "-A")
        self.git(name, "commit", "-q", "-m", "고침")

    def test_on_makes_three_local_repositories_once(self):
        self.company("on")
        self.assertEqual(self.shorts(), ["practice"] + SHORTS)
        for name in FILES:
            self.assertEqual((self.git(name, "remote"), self.git(name, "status", "--porcelain"), self.git(name, "rev-list", "--count", "HEAD")), ("", "", "1"))
            self.assertIn("openspec/specs/.gitkeep", self.git(name, "ls-files"))
        self.assertEqual({r["repo"] for r in self.rows()}, {None})
        self.assertIn("public/growth.js", self.git("service", "ls-files"))
        self.assertTrue(self.git(JAVA["dir"], "ls-files", "-s", "mvnw").startswith("100755"))
        self.assertFalse((self.ws / "company" / JAVA["dir"] / "target").exists())  # 원본에서 시험하며 생긴 것
        self.assertFalse((self.ws / "company/site/node_modules/big.js").exists())
        self.assertFalse((self.ws / "company/.making").exists())
        self.assertEqual((self.ws / "gitconfig").read_text(), "")                # 내 컴퓨터의 git 설정은 그대로
        self.commit("service", "server.mjs", "// 내가 고침\n")
        write(self.ws / "company/site/memo.md", "적는 중\n")
        self.company("on")
        self.assertEqual(self.shorts(), ["practice"] + SHORTS)
        self.assertEqual((self.git("service", "rev-list", "--count", "HEAD"), (self.ws / "company/site/memo.md").exists()), ("2", True))

    def test_without_java_the_other_two_and_later_the_third(self):
        self.tool("javac", "exit 1", "@exit /b 1")
        self.assertIn("Java %s 이상(JDK)" % JAVA["needs"][0]["min"], self.company("on"))
        self.assertEqual(self.shorts(), ["practice"] + [s for s in SHORTS if s != JAVA["short"]])
        self.assertFalse((self.ws / "company" / JAVA["dir"]).exists())
        self.commit("service", "a.txt", "내 것\n")
        self.tool("javac", "echo javac 99", "@echo javac 99")
        self.company("on")
        self.assertEqual(sorted(self.shorts()), sorted(["practice"] + SHORTS))
        self.assertEqual(self.git("service", "rev-list", "--count", "HEAD"), "2")

    @unittest.skipIf(os.name == "nt", "Windows 의 mvnw.cmd 는 unzip 을 쓰지 않음")
    def test_java_product_says_it_needs_unzip(self):
        code = ("import shutil, sys; sys.path.insert(0, 'install'); import company; which = shutil.which\n"
                "shutil.which = lambda name, *a, **k: None if name == 'unzip' else which(name, *a, **k)\n"
                "print([len(company.lacking(p)) for p in company.projects()], company.lacking(company.project('%s')))" % JAVA["id"])
        r = subprocess.run([sys.executable, "-c", code], cwd=self.ws, env=self.env, capture_output=True, encoding="utf-8", timeout=60)
        self.assertIn("unzip", r.stdout, r.stderr)
        self.assertTrue(r.stdout.startswith("[1, 0, 0]"), r.stdout)

    def test_taken_names_stop_everything(self):
        mine = {"short": "sample-site", "repo": None, "paths": [str(self.ws / "my-site")]}
        self.repos.write_text(json.dumps({"repos": [mine]}), encoding="utf-8")
        write(self.ws / "company/service/memo.txt", "내 폴더\n")
        out = self.company("on", code=1)
        self.assertIn("짧은 이름(약칭) sample-site", out)
        self.assertIn("폴더 company/service", out)
        self.assertEqual((self.rows(), os.listdir(self.ws / "company"), os.listdir(self.ws / "company/service")), ([mine], ["service"], ["memo.txt"]))

    @unittest.skipIf(os.name == "nt", "대역 openspec 을 셸로 고장 낸다")
    def test_cut_short_then_called_again(self):
        write(self.ws / "bin/openspec.broken", "company/.making/site")
        self.company("on", code=1)
        self.assertEqual(self.shorts(), ["practice"])                            # 셋을 다 만들기 전에는 보드에 올리지 않는다
        self.assertFalse((self.ws / "company/site").exists())
        (self.ws / "bin/openspec.broken").unlink()
        self.company("on")
        self.assertEqual(self.shorts(), ["practice"] + SHORTS)
        self.assertFalse((self.ws / "company/.making").exists())

    def asked(self, url):
        return json.loads(urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url, timeout=5).read())

    def addresses(self):
        s = self.status()
        return {**{p["id"]: p["url"] for p in s["projects"]}, "growth": s["collector"]}

    def test_open_again_restart_and_stop(self):
        self.company("open", "--no-browser", code=1)                             # 켜기 전
        self.company("on")
        with socket.socket() as other:                                           # 4330 을 쓰는 다른 프로그램(이미 누가 쓰고 있으면 그것)
            other.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            with contextlib.suppress(OSError):
                other.bind(("127.0.0.1", 4330))
                other.listen()
            out = self.company("open", "--no-browser")
            at = self.addresses()
            self.assertNotEqual(at["service"], "http://127.0.0.1:4330/")
        self.assertEqual(len(set(at.values())), 4)
        for address in at.values():
            self.assertIn(address, out)
        got = {k: self.asked(v) for k, v in at.items()}
        self.assertEqual([got[k]["GROWTH_TO"] for k in ("service", "site", JAVA["id"])], [at["growth"], at["growth"], ""])      # 기업용 서버의 반응은 모으지 않는다
        self.assertEqual((got["site"]["SERVICE_URL"] + "/", got["site"]["SITE_URL"]), (at["service"], at["site"]))
        self.assertIn("service=" + at["service"].rstrip("/"), got["growth"]["args"])
        self.assertNotIn(JAVA["id"] + "=", " ".join(got["growth"]["args"]))
        self.assertIn("이미 실행 중이에요", self.company("open", "--no-browser"))
        self.commit("service", "new.txt", "병합된 것\n")
        self.assertIn("다시 실행해요", self.company("open", "--no-browser"))
        at = self.addresses()
        self.assertIn("멈췄어요", self.company("stop"))
        for address in at.values():
            with self.assertRaises(OSError):
                self.asked(address)
        self.assertIn("실행 중인 학습용 제품과 방문 기록 수집이 없어요", self.company("stop"))

    def test_addresses_come_as_each_one_is_ready(self):
        self.company("on")
        late = 30000 if os.name == "nt" else 8000                                 # Windows 는 닫힌 포트를 확인하는 데만 2초씩 걸린다
        write(self.ws / "company" / JAVA["dir"] / "app.mjs", "await new Promise((ok) => setTimeout(ok, %d))\n" % late + SERVER.replace("import { createServer } from 'node:http'", "const { createServer } = await import('node:http')"))
        out = self.company("open", "--no-browser")                                # 기업용만 늦게 켜진다
        at = self.addresses()
        waiting = out.index("실행 준비를 기다리고 있어요: %s. 준비되면" % JAVA["title"])
        for name in ("service", "site", "growth"):
            self.assertLess(out.index(at[name] + "  "), waiting)
        self.assertLess(waiting, out.index(at[JAVA["id"]]))
        self.assertEqual(out.count("기다리고 있어요"), 1)

    def test_products_open_without_the_collector(self):
        self.company("on")
        write(self.ws / "change-board/growth/growth.mjs", "process.exit(1)\n")
        code = self.ws / "company" / JAVA["dir"] / "data/setup-code.txt"          # 기업용 서버가 첫 관리자를 기다릴 때 두는 파일
        write(code, "AAAA-BBBB\n")
        out = self.company("open", "--no-browser", code=1)
        self.assertIn("기록을 수집하지 않고", out)
        self.assertIn(str(code), out)
        self.assertNotIn("AAAA", out)                                             # 번호 자체는 보이지 않는다
        at = self.addresses()
        self.assertEqual((at["growth"], self.asked(at["service"])["GROWTH_TO"]), (None, ""))

    def test_one_broken_product_leaves_the_others_open(self):
        self.company("on")
        write(self.ws / "company" / JAVA["dir"] / "app.mjs", "console.log('DB 를 열 수 없음'); process.exit(1)\n")
        out = self.company("open", "--no-browser", code=1)
        self.assertIn("DB 를 열 수 없음", out)                                     # 로그의 끝을 보인다
        at = self.addresses()
        self.assertEqual((at[JAVA["id"]], self.asked(at["site"])["GROWTH_TO"]), (None, at["growth"]))

    def test_stop_leaves_other_programs_alone(self):
        self.company("on")
        other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        self.addCleanup(other.wait)
        self.addCleanup(other.kill)
        run = self.ws / ".change-board/company/run.json"                          # 컴퓨터를 다시 켠 뒤 같은 번호를 남이 쓰는 것처럼
        write(run, json.dumps({"programs": {"service": {"pid": other.pid, "port": 4330, "born": "Thu Jan  1 00:00:00 2026"}}, "heads": {}}))
        self.company("stop")
        time.sleep(0.2)
        self.assertIsNone(other.poll())

    def test_off_keeps_folders_and_says_what_is_left(self):
        self.company("on")
        self.commit("service", "mine.txt", "내 것\n")
        write(self.ws / "company/service/more.txt", "쓰던 것\n")
        write(self.ws / "company/service/data/rooms.json", "{}")
        self.git("site", "worktree", "add", "-q", "-b", "feat/a", str(self.ws / "company/site-a"))
        out = self.company("off")
        self.assertEqual(self.shorts(), ["practice"])
        self.assertIn("company/service · 남아 있는 작업과 자료: 커밋하지 않은 파일 1개, 추가한 커밋 1개, 제품에 저장한 자료 data/", out)
        self.assertIn("company/site · 남아 있는 작업과 자료: 작업 중인 폴더 1개", out)
        self.assertIn("company/%s · 처음 만든 상태 그대로예요" % JAVA["dir"], out)
        self.assertNotIn("이 컴퓨터에 남은 방문 기록", out)
        self.assertTrue((self.ws / "company/service/more.txt").exists() and (self.ws / "company" / JAVA["dir"] / "README.md").exists())
        self.assertIn("대시보드에 등록된 학습용 저장소가 없어요", self.company("off"))
        self.company("on")                                                        # 다시 켜면 그 폴더 그대로
        self.assertEqual((self.shorts(), self.git("service", "rev-list", "--count", "HEAD")), (["practice"] + SHORTS, "2"))

    def test_off_tells_the_visits_that_stay_and_how_to_erase_them(self):
        self.company("on")
        kept = self.ws / ".change-board/growth/service/practice/2026-11-01.jsonl"  # 서른 날이 훨씬 지난 것도 꺼 둔 동안에는 남는다
        write(kept, "{}\n")
        write(kept.with_name("2026-11-02.jsonl"), "{}\n")
        write(self.ws / ".change-board/growth/site/real/2027-01-01.jsonl", "{}\n")
        out = self.company("off")
        self.assertIn("꺼진 동안 보관 기간이 지나도 지워지지 않아요", out)
        self.assertIn("growth.mjs wipe --app service --source practice   # 연습용 기록 2일치", out)
        self.assertIn("growth.mjs wipe --app site --source real   # 실제 기록 1일치", out)
        self.assertEqual(out.count("growth.mjs wipe"), 2)
        self.assertTrue(kept.exists())

    def test_without_node_nothing_is_made_and_node_is_named(self):
        code = ("import sys; sys.path.insert(0, 'install'); import company; real = company.version\n"
                "company.version = lambda tool: (0, 0) if tool == 'node' else real(tool)\n"
                "sys.exit(company.on())")
        r = subprocess.run([sys.executable, "-c", code], cwd=self.ws, env=self.env, capture_output=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.stdout.count("https://nodejs.org"), 3, r.stdout + r.stderr)
        self.assertNotIn("openspec", r.stdout + r.stderr)
        self.assertEqual((self.shorts(), (self.ws / "company").exists()), (["practice"], False))

    def test_auto_writing_tells_the_cost(self):
        self.company("auto", "on", code=1)
        self.company("on")
        self.assertIn("꺼짐", self.company("auto"))
        out = self.company("auto", "on")
        self.assertIn("모델 사용료", out)
        self.assertIn("Accept 를 눌러야", out)
        self.assertTrue(self.status()["autoWrite"])
        self.company("auto", "off")
        self.assertFalse(self.status()["autoWrite"])
        self.company("auto", "maybe", code=2)

    def test_link_site_warns_checks_and_never_pushes(self):
        self.company("link", "site", code=1)
        self.company("on")
        out = self.company("link", "site")
        for word in ("요청의 원문", "모든 커밋", "gh repo create", "practice@example.invalid"):
            self.assertIn(word, out)
        self.assertEqual((self.git("site", "remote"), [r["repo"] for r in self.rows()]), ("", [None] * 4))
        mail = "someone" + "@" + "shop.co.kr"
        self.commit("site", "contact.md", "문의 %s\n" % mail)
        self.commit("site", "contact.md", "문의는 전화로\n")                        # 지워도 이력에는 남는다
        out = self.company("link", "site", code=1)
        self.assertIn("contact.md:1  메일", out)
        self.assertNotIn(mail, out)
        self.git("site", "reset", "-q", "--hard", "HEAD~2")
        self.git("site", "remote", "add", "origin", "https://github.com/example/dooip-site.git")
        self.company("link", "site")
        self.assertEqual([r["repo"] for r in self.rows() if r["repo"]], ["example/dooip-site"])


class GuideTests(unittest.TestCase):
    """초기 설정 안내에는 맨 끝에 한 줄만 더해진다."""

    def setUp(self):
        os.environ["CHANGEBOARD_ENV_FILE"] = os.devnull
        sys.path[:0] = [str(ROOT / "install"), str(ROOT / "change-board/collector")]
        import setup
        self.setup = setup

    def shown(self, left=()):
        steps = [{"n": i, "id": s[0], "name": s[1], "ok": s[0] not in left, "now": "", "why": "이유", "who": "사람", "do": "일", "check": "본다", "fail": "고친다"} for i, s in enumerate(self.setup.STEPS, 1)]
        out = io.StringIO()
        with patch.object(self.setup, "later_on", return_value=False), contextlib.redirect_stdout(out):
            self.setup.show(steps)
        return out.getvalue()

    def test_the_last_line_of_later_and_the_same_eight_steps(self):
        self.assertEqual([s[0] for s in self.setup.STEPS], ["tools", "base", "repo", "collector", "dashboard", "role", "first", "own"])
        self.assertEqual([x[0] for x in self.setup.LATER][-2:], ["회사 값 채우기", "학습용 회사"])
        self.assertIn("Node %s 이상" % COMPANY["projects"][1]["needs"][0]["min"], self.setup.LATER[-1][1])      # 적힌 판이 company.json 과 같다
        self.assertIn("Java %s 이상" % JAVA["needs"][0]["min"], self.setup.LATER[-1][1])

    def test_next_thing_only_after_the_required_steps(self):
        out = self.shown()
        for word in ("이어서 해 볼 것: 학습용 회사", "company on", "Node", "Java"):
            self.assertIn(word, out)
        out = self.shown(left=("first", "own"))
        self.assertNotIn("이어서 해 볼 것", out)
        self.assertIn("학습용 회사", out.split("나중에 해도 되는 것")[1])

    def test_sample_repositories_are_not_my_own(self):
        rows = [{"short": s, "repo": None, "paths": ["/x/" + s]} for s in ["practice"] + SHORTS]
        with patch.object(self.setup, "repos_or_none", return_value=rows):
            self.assertFalse(self.setup.st_own()[0])
            self.assertTrue(self.setup.later_on("company"))
        with patch.object(self.setup, "repos_or_none", return_value=rows + [{"short": "shop", "repo": None, "paths": ["/x/shop"]}]):
            self.assertEqual(self.setup.st_own()[:2], (True, "등록: shop"))


if __name__ == "__main__":
    unittest.main()
