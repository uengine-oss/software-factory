"""(v1.6) Accept = 운영 반영 — deploy.json 꼴 · 운영 SQL 결과 읽기 · accept 상태 기계의 반영 걸음.

운영 SQL(run_prod_sql.py · cdp Chrome) · 배포 실행(gh run list) · 운영 번들(http)은 대역 Ops 로 흉내 낸다.
PR · k8s PR 은 test_events 의 가짜 gh(맨 저장소에서 계산), 홈페이지 push 는 임시 맨 저장소(원격) + 메인 체크아웃(미커밋 파일이 있는)
+ 수집기 전용 작업 트리로 실제 git 을 돌린다. 대시보드 빌드는 그 board 저장소 안의 작은 build.mjs(node)로.
"""
import json
import os
import shutil
import unittest

import helpers as H
from changeboard import config, deployplan, deploys, events
from changeboard.actions import Ops, Planned
from changeboard.sheet import load_json, save_json
from test_events import Base, PrBase, apply, ev, T0

SQL = "create table if not exists t_forks (id int primary key);\nalter table t_forks enable row level security;\n"
VERIFY = ("do $$ begin\n  if not exists (select 1 from pg_tables where tablename = 't_forks') then\n"
          "    raise exception '확인 실패: t_forks 없음';\n  end if;\nend $$;\n")
DEPLOY = {"prod_sql": [{"file": "server/sql/078_forks.sql", "verify": "server/sql/verify/078_forks.sql"}],
          "homepage": [{"branch": "publish/x"}],
          "k8s_prs": ["o/k8s#16"],
          "deploy_check": {"workflow": "app-build-and-deploy", "url": "https://app.example.invalid/app/",
                           "bundle_text": "t_forks 새 화면"}}


class FakeOps(Ops):
    """대역 Ops — 운영 SQL · cdp Chrome · 배포 실행 · 운영 주소만 흉내(git · 가짜 gh 는 그대로)."""

    def __init__(self, fixture_path=None, **kw):
        self.fixture_path = fixture_path
        super().__init__(cli=self._fake_cli, **kw)
        self.cdp = True
        self.sql_mode = {}          # 파일 이름 → ok | error | noconn | login | unknown
        self.sql_calls = []
        self.sql_ports = []
        self.runs = []              # gh run list 가 돌려줄 것
        self.run_calls = []
        self.run_view = None        # (12-25) gh api repos/<저장소>/actions/runs/<번호> 가 돌려줄 것(멈춘 배포 확인 다시 보기)
        self.view_calls = []
        self.pages = {}
        self.ready_calls = []

    def cdp_alive(self, base):
        return self.cdp

    def mut_prod_sql(self, python, runner, path, ref, port=None):
        if self.dry_run:
            raise Planned()
        name = os.path.basename(path)
        with open(path, encoding="utf-8") as f:
            text = f.read()
        self.sql_calls.append((name, ref, text))
        self.sql_ports.append(port)
        mode = self.sql_mode.get(name, "ok")
        shot = os.path.join(os.path.dirname(path), "prod-sql-run.png")
        if mode == "noconn":
            return 1, ("Traceback (most recent call last):\nplaywright._impl._errors.Error: BrowserType.connect_over_cdp: "
                       "connect ECONNREFUSED 127.0.0.1:9400\n")
        if mode == "login":
            return 1, ("playwright._impl._errors.TimeoutError: Page.wait_for_selector: Timeout 60000ms exceeded.\n"
                       "  - waiting for locator(\".monaco-editor\") to be visible\n")
        head = "title: SQL Editor | DB 콘솔\neditor chars: %d file chars: %d\n" % (len(text), len(text))
        if mode == "error":
            return 0, head + "[ERROR] ERROR:  42P01: relation \"x\" does not exist | \nscreenshot: %s\n" % shot
        if mode == "unknown":
            return 0, head + "screenshot: %s\n" % shot
        return 0, head + "[Success] Success. No rows returned | \nscreenshot: %s\n" % shot

    def gh_json(self, args):
        if args[:1] == ["api"] and "/actions/runs/" in args[1]:
            self.view_calls.append(list(args))
            if isinstance(self.run_view, Exception):
                raise self.run_view
            return self.run_view
        self.run_calls.append(list(args))
        return self.runs

    def http_get(self, url, limit=8_000_000, timeout=20):
        if url not in self.pages:
            raise OSError("404")
        return self.pages[url]

    def _fake_cli(self, args):
        if args[:2] == ["pr", "ready"]:
            self.ready_calls.append(list(args))
            with open(self.fixture_path) as f:
                d = json.load(f)
            d["live"]["prs"]["%s#%s" % (args[args.index("-R") + 1], args[2])]["isDraft"] = False
            with open(self.fixture_path, "w") as f:
                json.dump(d, f)
            return 0, "", ""
        return self._run_cli(args)


# ---- 꼴 · 결과 읽기 ---------------------------------------------------------------------------------

class ShapeTest(unittest.TestCase):
    def test_good_shape_and_items_order(self):
        spec, err = deployplan.parse_deploy(json.dumps(DEPLOY))
        self.assertIsNone(err)
        items = deployplan.plan_items(spec)
        self.assertEqual([(x["kind"], x["phase"]) for x in items],
                         [("sql", "pre"), ("homepage", "post"), ("check", "post"), ("k8s", "post")])
        # board 대시보드를 바꾼 change: 홈페이지 push(가지 + 대시보드)가 병합 전으로
        items = deployplan.plan_items(spec, "dashboard")
        self.assertEqual([(x["kind"], x["phase"]) for x in items],
                         [("sql", "pre"), ("homepage", "pre"), ("dashboard", "pre"), ("check", "post"), ("k8s", "post")])

    def test_bad_shapes(self):
        bad = {
            "[]": "맨 위가 객체가 아님",
            "{": "JSON 이 아님",
            '{"prod_sql": [], "homepages": []}': "모르는 칸: homepages",
            '{"prod_sql": [{"file": "../x.sql"}]}': "상대 경로",
            '{"prod_sql": [{"file": "/abs/x.sql"}]}': "상대 경로",
            '{"prod_sql": [{"file": "a/x.txt"}]}': ".sql 파일",
            '{"prod_sql": [{"file": "a/x.sql", "verify": "a/x.sql"}]}': "verify 가 file 과 같음",
            '{"prod_sql": [{"file": "a/x.sql", "why": 1}]}': "prod_sql[0]",
            '{"homepage": ["publish/x"]}': "homepage[0]",
            '{"homepage": [{"branch": "-x"}]}': "쓸 수 없는 가지",
            '{"homepage": [{"branch": "main"}]}': "쓸 수 없는 가지",
            '{"k8s_prs": ["o/k8s 16"]}': "owner/repo#번호",
            '{"deploy_check": {"workflow": ""}}': "workflow",
            '{"deploy_check": {"workflow": "w", "bundle_text": "x"}}': "url 과 함께",
            '{"deploy_check": {"workflow": "w", "url": "http://x"}}': "https://",
        }
        for text, want in bad.items():
            spec, err = deployplan.parse_deploy(text)
            self.assertIsNone(spec, text)
            self.assertIn(want, err, text)
        self.assertEqual(deployplan.parse_deploy(None), (None, None))

    def test_snapshot_and_sheet_text(self):
        self.assertIsNone(deployplan.snapshot(None))
        self.assertIsNone(deployplan.snapshot("{}"))
        snap = deployplan.snapshot(json.dumps(DEPLOY))
        self.assertIsNone(snap["error"])
        self.assertEqual(deployplan.deploy_text(snap).splitlines(), [
            "운영 SQL · server/sql/078_forks.sql(확인 server/sql/verify/078_forks.sql) · 병합 전 · 할 일",
            "홈페이지 · publish/x · 병합 뒤 · 할 일",
            "배포 확인 · app-build-and-deploy · 병합 뒤 · 할 일",
            "k8s PR · o/k8s#16 · 병합 뒤 · 할 일"])
        self.assertEqual(deployplan.deploy_text(deployplan.snapshot(None, "dashboard")),
                         "대시보드 · dashboard/ · 병합 전 · 할 일")
        self.assertEqual(deployplan.deploy_text(deployplan.snapshot('{"x": 1}')), "꼴 틀림 · 모르는 칸: x")

    def test_sql_outcome_reads_tool_marks_only(self):
        n = 10
        ok = "title: SQL | DB 콘솔\neditor chars: 10 file chars: 10\n[Success] Success. No rows returned\n"
        self.assertIsNone(deploys.sql_outcome(0, ok, n))
        self.assertIsNone(deploys.sql_outcome(0, ok.replace("[Success] Success.", "[No rows returned]"), n))
        self.assertEqual(deploys.sql_outcome(0, ok, 11), "편집기에 SQL 이 다 들어가지 않음")
        self.assertIn("SQL 오류", deploys.sql_outcome(0, ok + "[ERROR] ERROR: 42P01\n", n))
        self.assertIn("결과를 알 수 없음", deploys.sql_outcome(0, "editor chars: 10 file chars: 10\n", n))
        self.assertIn("cdp", deploys.sql_outcome(1, "connect ECONNREFUSED 127.0.0.1:9400", n))
        self.assertIn("로그인", deploys.sql_outcome(1, 'waiting for locator(".monaco-editor")', n))
        self.assertIn("로그인", deploys.sql_outcome(0, "title: Sign In | DB 콘솔\n" + ok[ok.index("\n") + 1:], n))
        self.assertIn("--dry", deploys.sql_outcome(0, "editor chars: 10 file chars: 10\ndry run: not executed\n", n))


class RunnerCallTest(unittest.TestCase):
    """실제 Ops.mut_prod_sql — 템플릿의 run_prod_sql.py 꼴(--approved · CHROME_DEBUG_PORT)로 부르는지."""

    def test_runner_gets_approved_and_port(self):
        import sys
        import tempfile
        d = tempfile.mkdtemp()
        runner = os.path.join(d, "run_prod_sql.py")
        with open(runner, "w", encoding="utf-8") as f:
            f.write("import os, sys\nprint('args:', sys.argv[1:])\nprint('port:', os.environ.get('CHROME_DEBUG_PORT'))\n")
        rc, out = Ops().mut_prod_sql(sys.executable, runner, "/x/078.sql", "testref", 9400)
        self.assertEqual(rc, 0)
        self.assertIn("args: ['/x/078.sql', 'testref', '--approved']", out)
        self.assertIn("port: 9400", out)
        self.assertEqual(deployplan.cdp_port({"cdp": "http://127.0.0.1:9400/"}), ("http://127.0.0.1:9400", 9400))
        self.assertEqual(deployplan.cdp_port({}), (None, None))
        self.assertEqual(deployplan.cdp_port({"cdp": "127.0.0.1"}), (None, None))
        with self.assertRaises(Planned):
            Ops(dry_run=True).mut_prod_sql(sys.executable, runner, "/x/078.sql", "testref", 9400)


# ---- 상태 기계: PR 이 있는 저장소 -----------------------------------------------------------------------

class HomeMixin:
    """홈페이지: 맨 저장소(원격) · 메인 체크아웃(남의 미커밋 파일이 있음) · 가지 publish/x."""

    def make_home(self, conflict=False):
        root = self.root
        self.home_origin = os.path.join(root, "home.git")
        H.git(root, "init", "-q", "--bare", self.home_origin)
        self.home = os.path.join(root, "home")
        H.git(root, "clone", "-q", self.home_origin, self.home)
        H.write(os.path.join(self.home, "docs/x.html"), "<p>옛 글</p>\n")
        H.commit_all(self.home, "home")
        H.git(self.home, "push", "-q", "origin", "main")
        H.git(self.home, "checkout", "-q", "-b", "publish/x")
        H.write(os.path.join(self.home, "docs/x.html"), "<p>새 교재</p>\n")
        H.commit_all(self.home, "교재")
        H.git(self.home, "checkout", "-q", "main")
        # 남의 커밋이 원격 main 에 먼저 들어옴(충돌이면 같은 줄을 다르게)
        other = os.path.join(root, "home-other")
        H.git(root, "clone", "-q", self.home_origin, other)
        H.write(os.path.join(other, "docs/x.html" if conflict else "docs/other.html"), "<p>남의 글</p>\n")
        H.commit_all(other, "남의 커밋")
        H.git(other, "push", "-q", "origin", "main")
        self.other_tip = H.git(other, "rev-parse", "HEAD").strip()
        H.write(os.path.join(self.home, "draft-by-someone.md"), "쓰는 중\n")      # 메인 체크아웃의 미커밋 — 건드리면 안 됨
        self.home_head0 = H.git(self.home, "rev-parse", "HEAD").strip()

    def home_tip(self):
        return H.git(self.root, "--git-dir", self.home_origin, "rev-parse", "refs/heads/main").strip()

    def home_show(self, path, rev="main"):
        return H.git(self.root, "--git-dir", self.home_origin, "show", "%s:%s" % (rev, path)).rstrip("\n")

    def assert_main_checkout_untouched(self):
        self.assertEqual(H.git(self.home, "rev-parse", "HEAD").strip(), self.home_head0)
        self.assertEqual(H.git(self.home, "status", "--porcelain").strip(), "?? draft-by-someone.md")

    def machine(self, **over):
        d = {"prod_sql": {"r": {"project_ref": "testref"}, "b": {"project_ref": "testref"}},
             "sql_runner": self.runner, "sql_python": "/usr/bin/python3", "cdp": "http://127.0.0.1:9400",
             "homepage": {"repo": self.home},
             "dashboard": {"client_id": "test.apps.googleusercontent.com", "domain": "corp.example",
                           "sheet_id": "TESTSHEET0000000000000000"},
             "k8s_repos": ["o/k8s"]}
        d.update(over)
        os.makedirs(config.CONFIG_DIR, exist_ok=True)
        save_json(config.deploy_config_file(), d)

    def make_runner(self):
        self.runner = os.path.join(self.root, "run_prod_sql.py")
        H.write(self.runner, "# 대역 Ops 가 부르지 않음\n")


class PrDeployBase(HomeMixin, PrBase):
    def setUp(self):
        super().setUp()
        self.make_runner()
        # k8s 매니페스트 저장소(가짜 gh 가 맨 저장소에서 PR 을 계산)
        self.k8s = os.path.join(self.root, "k8s.git")
        H.git(self.root, "init", "-q", "--bare", self.k8s)
        kc = os.path.join(self.root, "k8s-clone")
        H.git(self.root, "clone", "-q", self.k8s, kc)
        H.write(os.path.join(kc, "values.yaml"), "a: 1\n")
        H.commit_all(kc, "main")
        H.git(kc, "push", "-q", "origin", "main")
        H.git(kc, "checkout", "-q", "-b", "feat/env")
        H.write(os.path.join(kc, "values.yaml"), "a: 2\n")
        H.commit_all(kc, "env")
        H.git(kc, "push", "-q", "origin", "feat/env")
        self.fixture["live"]["repos"]["o/k8s"] = {"bare": self.k8s}
        self.fixture["live"]["prs"]["o/k8s#16"] = {"headRefName": "feat/env", "baseRefName": "main", "state": "OPEN",
                                                   "isDraft": True, "ci": None}

    def make(self, deploy=DEPLOY, conflict=False, **machine):
        self.make_home(conflict=conflict)
        self.machine(**machine)

        def extra(wt):
            H.write(os.path.join(wt, "server/sql/078_forks.sql"), SQL)
            H.write(os.path.join(wt, "server/sql/verify/078_forks.sql"), VERIFY)
            H.write(os.path.join(wt, "openspec/changes/x/deploy.json"),
                    deploy if isinstance(deploy, str) else json.dumps(deploy, ensure_ascii=False))
        self.make_branch(extra=extra)
        self.ops = FakeOps(fixture_path=self.gh.fixture_path, log=self.logs.append)
        self.ops.runs = [{"databaseId": 1, "status": "completed", "conclusion": "success", "url": "https://gh/run/1"}]
        self.ops.pages = {"https://app.example.invalid/app/": '<script type="module" src="/app/assets/index-abc.js"></script>',
                          "https://app.example.invalid/app/assets/index-abc.js": "var a='t_forks 새 화면';"}

    def go(self, rows, t, crash=False):
        proc = events.Processor(self.repos, self.changes, ops=self.ops, now=t, log=self.logs.append)
        writes = proc.run(rows)
        if not crash:            # 회차가 끊김: 상태 파일을 쓰기 전에 죽음
            proc.save()
        apply(rows, writes)
        return self.action("r/x")

    def k8s_merges(self):
        return [c for c in self.gh.calls() if c.startswith("pr merge 16")]


class PrDeployTest(PrDeployBase):
    def test_sql_merge_k8s_homepage_check(self):
        self.make()
        rows = [ev("accept", "r/x", "head=%s" % self.head)]
        a = self.go(rows, T0)
        self.assertEqual(a["step"], "archive")
        self.assertEqual([(x["kind"], x["phase"], x["state"]) for x in a["deploy"]["items"]],
                         [("sql", "pre", "todo"), ("homepage", "post", "todo"), ("check", "post", "todo"), ("k8s", "post", "todo")])
        self.go(rows, T0 + 60)                                   # archive · 푸시
        self.go(rows, T0 + 130)                                  # CI 없음 → 병합 전 반영 차례
        a = self.action("r/x")
        self.assertEqual((a["step"], rows[0][6]), ("pre", "진행 중 — 병합 전 반영 차례(운영 SQL 078_forks.sql)"))
        self.assertEqual(self.merges(), [])
        a = self.go(rows, T0 + 190)                              # SQL 적용 + 확인 질의
        self.assertEqual(rows[0][6], "진행 중 — 운영 SQL 078_forks.sql 적용 · 확인 끝 · 병합할 차례")
        self.assertEqual([c[0] for c in self.ops.sql_calls], ["078_forks.sql", "078_forks.sql"])
        self.assertEqual(self.ops.sql_calls[0][1:], ("testref", SQL))     # 병합할 커밋의 글 그대로
        self.assertEqual(self.ops.sql_calls[1][2], VERIFY)
        self.assertEqual(self.merges(), [])                     # 아직 병합 전
        sql = a["deploy"]["items"][0]
        self.assertEqual((sql["state"], sql["note"]), ("done", "적용 · 확인 끝"))
        self.assertTrue(sql["shot"].endswith("prod-sql-run.png"))
        self.assertIn("[Success]", sql["out"])
        led = load_json(config.prod_sql_ledger(), {})["applied"]["o/r:server/sql/078_forks.sql"]
        self.assertTrue(led["verified"])
        a = self.go(rows, T0 + 250)                              # 병합 → 병합 뒤 반영 차례
        self.assertEqual(len(self.merges()), 1)
        merged = a["deploy"]["merged"]
        self.assertRegex(merged, r"^병합됨 [0-9a-f]{7} · archive openspec/changes/archive/.+-x$")
        # (v1.18 · 12-12) 병합 뒤: 홈페이지 → 배포 확인 → k8s PR — k8s PR 은 배포 워크플로의 이미지 태그 push 가 끝난 뒤에 병합
        self.assertEqual(rows[0][6], "진행 중 — %s · 병합 뒤 반영 차례(홈페이지 publish/x)" % merged)
        a = self.go(rows, T0 + 310)                              # 홈페이지: 남의 커밋 위에 merge → push(force 없음)
        tip = self.home_tip()
        self.assertEqual(rows[0][6], "진행 중 — %s · 홈페이지 %s 푸시 · 다음 배포 확인(app-build-and-deploy)" % (merged, tip[:7]))
        self.assertEqual(H.git(self.root, "--git-dir", self.home_origin, "merge-base", "--is-ancestor", self.other_tip, tip), "")
        self.assertEqual(self.home_show("docs/x.html"), "<p>새 교재</p>")
        self.assertEqual(self.home_show("docs/other.html"), "<p>남의 글</p>")
        self.assert_main_checkout_untouched()
        self.assertEqual((len(self.ops.ready_calls), len(self.k8s_merges())), (0, 0))   # 아직 k8s 를 건드리지 않음
        a = self.go(rows, T0 + 370)                              # 배포 실행 성공 · 번들 확인
        self.assertEqual(rows[0][6], "진행 중 — %s · 배포 성공 · 번들 확인 · 다음 k8s PR #16" % merged)
        self.assertEqual(self.ops.run_calls[0][:9], ["run", "list", "-R", "o/r", "--workflow", "app-build-and-deploy",
                                                     "--commit", a["mergeSha"], "--json"])
        self.assertEqual((len(self.ops.ready_calls), len(self.k8s_merges())), (0, 0))
        self.go(rows, T0 + 430)                                  # k8s 초안 해제
        self.assertEqual(len(self.ops.ready_calls), 1)
        self.assertEqual(rows[0][6], "진행 중 — %s · k8s PR #16 초안 해제 · 병합 기다림" % merged)
        a = self.go(rows, T0 + 490)                              # k8s 병합 → 끝
        self.assertEqual(len(self.k8s_merges()), 1)
        self.assertEqual(a["step"], "done")
        self.assertEqual(rows[0][6], "%s · 반영됨 — 운영 SQL 078_forks.sql · 홈페이지 %s(가지 1) · 배포 성공 · 번들 확인 · k8s PR #16"
                         % (merged, tip[:7]))
        snap = [{"key": "r/x"}]
        events.annotate(snap)
        self.assertEqual(deployplan.deploy_text(snap[0]["deploy"]).splitlines()[0],
                         "운영 SQL · server/sql/078_forks.sql(확인 server/sql/verify/078_forks.sql) · 병합 전 · 끝 · 적용 · 확인 끝")
        kinds = [(x["status"], x["result"][:12]) for x in self.inbox()]
        self.assertEqual(kinds[-1][0], "병합")

    def test_sql_failure_never_merges(self):
        self.make()
        self.ops.sql_mode["078_forks.sql"] = "error"
        rows = [ev("accept", "r/x")]
        for i in range(5):
            self.go(rows, T0 + 60 * i + (10 if i >= 3 else 0))
        a = self.action("r/x")
        self.assertEqual(a["step"], "stopped")
        self.assertRegex(rows[0][6], r"^실패: 운영 SQL 078_forks\.sql — SQL 오류 — \[ERROR\]")
        self.assertEqual(self.merges(), [])
        self.assertEqual(a["deploy"]["items"][0]["state"], "fail")
        self.assertFalse(os.path.exists(config.prod_sql_ledger()))   # 적용하지 못한 것은 「적용함」이 아님
        self.go(rows, T0 + 600)
        self.assertEqual(self.merges(), [])                          # 다시 시도하지 않음

    def test_no_cdp_chrome_never_merges(self):
        self.make()
        self.ops.cdp = False
        rows = [ev("accept", "r/x")]
        for t in (T0, T0 + 60, T0 + 130, T0 + 190, T0 + 250):
            self.go(rows, t)
        self.assertEqual(rows[0][6], "실패: 운영 SQL 078_forks.sql — SQL 실행 Chrome(cdp http://127.0.0.1:9400) 없음")
        self.assertEqual((self.ops.sql_calls, self.merges()), ([], []))

    def test_login_expired_never_merges(self):
        self.make()
        self.ops.sql_mode["078_forks.sql"] = "login"
        rows = [ev("accept", "r/x")]
        for t in (T0, T0 + 60, T0 + 130, T0 + 190, T0 + 250):
            self.go(rows, t)
        self.assertIn("로그인 풀림", rows[0][6])
        self.assertEqual(self.merges(), [])

    def test_interrupted_round_resumes_and_sql_runs_once(self):
        self.make()
        rows = [ev("accept", "r/x")]
        for t in (T0, T0 + 60, T0 + 130):
            self.go(rows, t)
        self.assertEqual(self.action("r/x")["step"], "pre")
        self.go(rows, T0 + 190, crash=True)                      # SQL 은 됐는데 상태를 쓰기 전에 끊김
        self.assertEqual(len(self.ops.sql_calls), 2)
        self.assertEqual(self.action("r/x")["step"], "pre")      # 상태 파일은 앞 회차 그대로
        self.go(rows, T0 + 250)                                  # 이어서 — 「적용함」 기록을 보고 다시 돌리지 않음
        self.assertEqual(len(self.ops.sql_calls), 2)
        a = self.action("r/x")
        self.assertEqual(a["deploy"]["items"][0]["state"], "skip")
        self.assertTrue(a["deploy"]["items"][0]["note"].startswith("이미 적용함 "))
        self.assertEqual(rows[0][6], "진행 중 — 운영 SQL 078_forks.sql 이미 적용함 · 병합할 차례")
        for t in (T0 + 310, T0 + 370, T0 + 430, T0 + 490, T0 + 550):
            self.go(rows, t)
        self.assertEqual(self.action("r/x")["step"], "done")
        self.assertIn("운영 SQL 078_forks.sql(이미 적용)", rows[0][6])
        self.assertEqual(len(self.ops.sql_calls), 2)

    def test_homepage_conflict_after_merge(self):
        self.make(conflict=True)
        rows = [ev("accept", "r/x")]
        for i in range(9):
            self.go(rows, T0 + 60 * i + 10)
            if self.action("r/x")["step"] in ("done", "stopped"):
                break
        a = self.action("r/x")
        self.assertEqual(a["step"], "stopped")
        self.assertEqual(rows[0][6], "병합 실패 — 홈페이지 충돌(publish/x) · 코드는 병합됨 %s" % a["mergeSha"][:7])
        self.assertEqual(self.home_tip(), self.other_tip)        # 홈페이지는 그대로(push 없음)
        wt = os.path.join(config.deploy_work_dir(), "homepage")
        self.assertEqual(H.git(wt, "status", "--porcelain"), "")   # merge --abort
        self.assert_main_checkout_untouched()

    def test_bad_deploy_json_stops_before_archive(self):
        self.make(deploy='{"prod_sql": [{"file": "../../etc/x.sql"}]}')
        rows = [ev("accept", "r/x")]
        self.go(rows, T0)
        self.assertEqual(self.action("r/x")["step"], "stopped")
        self.assertIn("실패: deploy.json — prod_sql[0].file 은 저장소 안 상대 경로", rows[0][6])
        self.assertEqual(self.origin_tip(), self.head)            # archive 커밋도 없음

    def test_missing_machine_config_stops_before_archive(self):
        self.make(prod_sql={})
        rows = [ev("accept", "r/x")]
        self.go(rows, T0)
        self.assertEqual(rows[0][6], "실패: 반영 준비 — 이 맥 설정에 r 의 운영 SQL project_ref 가 없음")
        self.assertEqual(self.origin_tip(), self.head)

    def test_no_machine_config_means_deploy_off(self):
        """이 맥 설정이 없으면 운영 반영은 꺼져 있다 — 반영 항목이 있는 Accept 만 「설정 없음」으로 멈춘다(바꾸기 전)."""
        self.make()
        os.remove(config.deploy_config_file())
        rows = [ev("accept", "r/x")]
        self.go(rows, T0)
        self.assertEqual(self.action("r/x")["step"], "stopped")
        self.assertEqual(rows[0][6], "실패: 반영 준비 — 설정 없음(%s)" % deployplan._home(config.deploy_config_file()))
        self.assertEqual(self.origin_tip(), self.head)            # archive 커밋도 없음
        self.assertEqual((self.ops.sql_calls, self.merges()), ([], []))

    def test_no_machine_config_without_items_merges_as_before(self):
        """설정이 없어도 반영 항목이 없는 Accept 는 예전처럼 병합만 한다."""
        self.make(deploy="{}")
        os.remove(config.deploy_config_file())
        rows = [ev("accept", "r/x")]
        for t in (T0, T0 + 60, T0 + 130):
            self.go(rows, t)
        self.assertRegex(rows[0][6], r"^병합됨 [0-9a-f]{7} · archive openspec/changes/archive/.+-x$")
        self.assertIsNone(self.action("r/x")["deploy"])

    def test_sql_needs_cdp(self):
        self.make(cdp="")
        rows = [ev("accept", "r/x")]
        self.go(rows, T0)
        self.assertEqual(rows[0][6], "실패: 반영 준비 — 이 맥 설정에 cdp(운영 SQL 을 돌릴 Chrome 의 원격 디버깅 주소)가 없음")
        self.assertEqual(self.origin_tip(), self.head)

    def test_k8s_repo_not_allowed(self):
        self.make(k8s_repos=["o/other"])
        rows = [ev("accept", "r/x")]
        self.go(rows, T0)
        self.assertIn("k8s PR 저장소가 이 맥 설정의 허용 목록에 없음(o/k8s)", rows[0][6])

    def test_sql_with_result_words_refused(self):
        self.make(deploy={"prod_sql": [{"file": "server/sql/078_forks.sql"}]})
        rows = [ev("accept", "r/x")]
        H.write(os.path.join(self.wt, "server/sql/078_forks.sql"), SQL)
        for t in (T0, T0 + 60, T0 + 130):
            self.go(rows, t)
        # 파일 글은 병합할 커밋의 것 — 여기서는 확인 걸음 전에 커밋된 SQL 에 낱말이 없으니 통과, 낱말이 있는 경우를 따로
        a = self.action("r/x")
        it = a["deploy"]["items"][0]
        it["state"] = "todo"
        bad = "select 'Failed' as x;\n"
        m = events.Processor(self.repos, self.changes, ops=self.ops, now=T0, log=self.logs.append).machine
        orig = deploys.read_at
        deploys.read_at = lambda m_, a_, p, rev=None: bad
        try:
            with self.assertRaises(Exception) as cm:
                deploys.run_sql(m, a, it)
        finally:
            deploys.read_at = orig
        self.assertIn("결과 표시 낱말(Failed)", str(cm.exception))

    def test_deploy_run_failure_and_wait(self):
        self.make(deploy={"deploy_check": {"workflow": "app-build-and-deploy"}})
        self.ops.runs = []
        rows = [ev("accept", "r/x")]
        for t in (T0, T0 + 60, T0 + 130):
            self.go(rows, t)
        a = self.action("r/x")
        self.assertEqual(a["step"], "post")                       # 병합 뒤 · 배포 확인 차례
        self.go(rows, T0 + 190)
        self.assertEqual(rows[0][6], "진행 중 — %s · 배포 실행 기다림(app-build-and-deploy)" % a["deploy"]["merged"])
        self.ops.runs = [{"status": "in_progress", "conclusion": "", "url": "https://gh/run/2"}]
        self.go(rows, T0 + 250)
        self.assertIn("배포 실행 중(app-build-and-deploy)", rows[0][6])
        self.ops.runs = [{"status": "completed", "conclusion": "failure", "url": "https://gh/run/2"}]
        self.go(rows, T0 + 310)
        a = self.action("r/x")
        self.assertEqual(a["step"], "stopped")
        self.assertEqual(rows[0][6], "실패: 배포 실행 failure(https://gh/run/2) · 코드는 병합됨 %s" % a["mergeSha"][:7])

    def test_no_deploy_json_keeps_old_result(self):
        self.make(deploy="{}")
        rows = [ev("accept", "r/x")]
        for t in (T0, T0 + 60, T0 + 130):
            self.go(rows, t)
        self.assertRegex(rows[0][6], r"^병합됨 [0-9a-f]{7} · archive openspec/changes/archive/.+-x$")
        self.assertIsNone(self.action("r/x")["deploy"])


# ---- (12-25) 멈춘 배포 확인 다시 보기 — 배포 실행이 failure 로 끝나 멈춘 뒤 그 실행을 다시 돌림(gh run rerun) -----------------

RUN_URL = "https://github.com/o/r/actions/runs/2"
EVERY = config.DEPLOY_RECHECK_EVERY_SEC


class DeployRecheckTest(PrDeployBase):
    def stop_on_failed_run(self, deploy=None):
        """확인 → archive → 병합 → 배포 실행 failure 로 멈춤. → (받은 사건 줄, accept 상태, 멈춘 때)."""
        self.make(deploy=deploy or {"deploy_check": {"workflow": "app-build-and-deploy"}})
        self.ops.runs = [{"databaseId": 2, "status": "completed", "conclusion": "failure", "url": RUN_URL}]
        rows = [ev("accept", "r/x")]
        for t in (T0, T0 + 60, T0 + 130, T0 + 190):
            self.go(rows, t)
        a = self.action("r/x")
        self.assertEqual(a["step"], "stopped")
        self.assertEqual(rows[0][6], "실패: 배포 실행 failure(%s) · 코드는 병합됨 %s" % (RUN_URL, a["mergeSha"][:7]))
        check = next(x for x in a["deploy"]["items"] if x["kind"] == "check")
        self.assertEqual((check["state"], check["runId"], check["runFailed"]), ("fail", 2, "failure"))
        self.assertEqual(self.ops.view_calls, [])                 # 멈춘 그 회차에는 다시 보지 않음
        return rows, a, T0 + 190

    def view(self, a, **kw):
        d = {"status": "completed", "conclusion": "success", "run_attempt": 2, "head_sha": a["mergeSha"],
             "updated_at": "2026-12-05T12:34:56Z", "html_url": RUN_URL}
        d.update(kw)
        return d

    def test_rerun_success_becomes_done(self):
        rows, a, t = self.stop_on_failed_run()
        n_inbox, n_list = len(self.inbox()), len(self.ops.run_calls)
        self.ops.run_view = self.view(a)
        a = self.go(rows, t + 60)
        self.assertEqual(self.ops.view_calls, [["api", "repos/o/r/actions/runs/2", "--jq", deploys.RUN_FIELDS]])
        self.assertEqual(len(self.ops.run_calls), n_list)        # gh run list 는 다시 부르지 않음
        merged = a["deploy"]["merged"]
        self.assertEqual(a["step"], "done")
        self.assertEqual(rows[0][6], "%s · 반영됨 — 배포 성공(다시 실행 · 12-05 21:34)" % merged)   # 받은 사건 결과 칸
        it = a["deploy"]["items"][0]
        self.assertEqual((it["state"], it["note"], it.get("runFailed")), ("done", "배포 성공(다시 실행 · 12-05 21:34)", None))
        new = self.inbox()[n_inbox:]
        self.assertEqual([(x["kind"], x["key"], x["status"], x["result"]) for x in new], [("accept", "r/x", "병합", rows[0][6])])
        snap = [{"key": "r/x", "stage": "종료"}]
        events.annotate(snap)
        self.assertEqual((snap[0]["action"]["step"], snap[0]["action"]["result"]), ("done", rows[0][6]))
        self.assertEqual(deployplan.deploy_text(snap[0]["deploy"]),
                         "배포 확인 · app-build-and-deploy · 병합 뒤 · 끝 · 배포 성공(다시 실행 · 12-05 21:34)")
        self.go(rows, t + 60 + EVERY + 1)                        # 끝난 것은 다시 읽지 않음 · inbox 도 한 줄뿐
        self.assertEqual((len(self.ops.view_calls), len(self.inbox())), (1, n_inbox + 1))

    def test_rerun_success_continues_k8s_with_normal_gates(self):
        """배포 확인 뒤 k8s PR 이 남았으면 다시 연 걸음이 평소처럼 잇는다(초안 해제 → 병합) — 끝 결과는 그 뒤에."""
        rows, a, t = self.stop_on_failed_run({"k8s_prs": ["o/k8s#16"], "deploy_check": {"workflow": "app-build-and-deploy"}})
        self.assertEqual((len(self.ops.ready_calls), len(self.k8s_merges())), (0, 0))
        n_inbox = len(self.inbox())
        self.ops.run_view = self.view(a)
        a = self.go(rows, t + 60)
        merged = a["deploy"]["merged"]
        self.assertEqual(a["step"], "post")
        self.assertEqual(rows[0][6], "진행 중 — %s · 배포 성공(다시 실행 · 12-05 21:34) · 다음 k8s PR #16" % merged)
        self.assertEqual([(x["status"], x["result"]) for x in self.inbox()[n_inbox:]], [("진행", rows[0][6])])
        self.assertEqual((len(self.ops.ready_calls), len(self.k8s_merges())), (0, 0))
        self.go(rows, t + 120)                                   # k8s 초안 해제
        self.assertEqual(len(self.ops.ready_calls), 1)
        a = self.go(rows, t + 180)                               # k8s 병합 → 끝
        self.assertEqual(len(self.k8s_merges()), 1)
        self.assertEqual(a["step"], "done")
        self.assertEqual(rows[0][6], "%s · 반영됨 — 배포 성공(다시 실행 · 12-05 21:34) · k8s PR #16" % merged)
        self.assertEqual(len(self.ops.view_calls), 1)

    def test_still_failed_or_rerunning_stays_stopped(self):
        rows, a, t = self.stop_on_failed_run()
        result, n_inbox = rows[0][6], len(self.inbox())

        def check():
            return next(x for x in self.action("r/x")["deploy"]["items"] if x["kind"] == "check")

        self.ops.run_view = self.view(a, conclusion="failure", run_attempt=1)       # 아직 아무도 다시 돌리지 않음
        a = self.go(rows, t + 60)
        self.assertEqual(len(self.ops.view_calls), 1)
        self.assertEqual((a["step"], rows[0][6]), ("stopped", result))
        self.assertEqual((check()["state"], check()["note"]), ("fail", "실패: 배포 실행 failure(%s)" % RUN_URL))
        self.go(rows, t + 120)                                   # 간격(5분) 안 — 읽지 않음
        self.assertEqual(len(self.ops.view_calls), 1)
        self.ops.run_view = self.view(a, status="in_progress", conclusion=None)    # 다시 실행 중
        a = self.go(rows, t + 60 + EVERY)
        self.assertEqual(len(self.ops.view_calls), 2)
        self.assertEqual((a["step"], rows[0][6]), ("stopped", result))
        self.assertEqual((check()["state"], check()["note"]), ("fail", "배포 다시 실행 중(2번째 시도 · %s)" % RUN_URL))
        self.ops.run_view = self.view(a, conclusion="cancelled")                   # 다시 실행도 성공 말고 끝남
        a = self.go(rows, t + 60 + 2 * EVERY)
        self.assertEqual((a["step"], rows[0][6]), ("stopped", result))
        self.assertEqual((check()["state"], check()["note"]), ("fail", "실패: 배포 실행 cancelled(%s)" % RUN_URL))
        self.ops.run_view = self.view(a, head_sha="0" * 40)                         # 다른 커밋의 실행 — 건드리지 않음
        a = self.go(rows, t + 60 + 3 * EVERY)
        self.assertEqual((a["step"], check()["state"]), ("stopped", "fail"))
        from changeboard.github import GhError
        self.ops.run_view = GhError("gh api: API rate limit exceeded")             # 읽기 오류 — 로그만 · 멈춤 그대로
        a = self.go(rows, t + 60 + 4 * EVERY)
        self.assertEqual((a["step"], rows[0][6], a["errors"]), ("stopped", result, 0))
        self.assertTrue(any("배포 다시 보기 읽기 오류" in x for x in self.logs))
        self.go(rows, t + 120 + 4 * EVERY)                       # 읽기 오류도 간격을 지킨다
        self.assertEqual(len(self.ops.view_calls), 5)
        self.assertEqual(len(self.inbox()), n_inbox)             # 멈춤 그대로인 회차는 inbox 에 쓰지 않음
        self.ops.run_view = self.view(a)                         # 그 뒤 성공 — 반영됨
        a = self.go(rows, t + 60 + 5 * EVERY)
        self.assertEqual(a["step"], "done")

    def test_past_window_not_queried(self):
        rows, a, t = self.stop_on_failed_run()
        self.ops.run_view = self.view(a)
        a = self.go(rows, t + config.DEPLOY_RECHECK_SEC + 1)
        self.assertEqual(self.ops.view_calls, [])
        self.assertEqual(a["step"], "stopped")

    def test_held_change_not_queried(self):
        rows, a, t = self.stop_on_failed_run()
        self.ops.run_view = self.view(a)
        rows.append(ev("hold", "r/x"))
        a = self.go(rows, t + 60)
        self.assertEqual((self.ops.view_calls, a["step"]), ([], "stopped"))

    def test_other_deploy_check_stops_not_queried(self):
        """배포 실행이 안 보임 · 시간 초과로 멈춘 것은 다시 보지 않는다(실행 결론으로 멈춘 것만)."""
        self.make(deploy={"deploy_check": {"workflow": "app-build-and-deploy"}})
        self.ops.runs = [{"databaseId": 2, "status": "in_progress", "conclusion": "", "url": RUN_URL}]
        rows = [ev("accept", "r/x")]
        for t in (T0, T0 + 60, T0 + 130, T0 + 190):
            self.go(rows, t)
        a = self.go(rows, T0 + 190 + config.DEPLOY_RUN_TIMEOUT_SEC + 1)
        self.assertEqual((a["step"], rows[0][6]), ("stopped", "실패: 배포 실행 시간 초과(app-build-and-deploy · 60분) · 코드는 병합됨 %s"
                                                     % a["mergeSha"][:7]))
        self.ops.run_view = self.view(a)
        for i in range(1, 4):
            self.go(rows, T0 + 190 + config.DEPLOY_RUN_TIMEOUT_SEC + i * EVERY)
        self.assertEqual((self.ops.view_calls, self.action("r/x")["step"]), ([], "stopped"))

    def test_sql_failure_stop_not_queried(self):
        self.make(deploy={"prod_sql": [{"file": "server/sql/078_forks.sql", "verify": "server/sql/verify/078_forks.sql"}],
                          "deploy_check": {"workflow": "app-build-and-deploy"}})
        self.ops.sql_mode["078_forks.sql"] = "error"
        rows = [ev("accept", "r/x")]
        for i in range(5):
            self.go(rows, T0 + 60 * i)
        a = self.action("r/x")
        self.assertEqual((a["step"], self.merges()), ("stopped", []))
        self.ops.run_view = {"status": "completed", "conclusion": "success"}
        for i in range(1, 4):
            self.go(rows, T0 + 300 + i * EVERY)
        self.assertEqual((self.ops.view_calls, self.action("r/x")["step"]), ([], "stopped"))


class RecheckDueTest(unittest.TestCase):
    """다시 볼 것을 고르는 쪽(읽지 않음) — 실행 결론으로 실패한 배포 확인만. 다른 까닭으로 멈춘 것은 모두 None."""
    NOW = T0 + 3600
    SHA = "fc48226ab17bedc1a8b35a9fbc42a5c6914c3a68"
    URL = "https://github.com/o/notes/actions/runs/51718812172"
    MERGED = "병합됨 fc48226 · archive openspec/changes/archive/2026-12-25-x"

    def acc(self, items, merged=MERGED, step="stopped", result="실패: …", stop=None):
        return {"kind": "accept", "key": "notes/x", "step": step, "result": result, "stepAt": stop or self.NOW - 1800,
                "repo": "o/notes", "mergeSha": self.SHA if merged else None,
                "deploy": {"items": items, "merged": merged} if items is not None else None}

    def chk(self, **kw):
        d = {"id": "check", "kind": "check", "target": "w", "phase": "post", "state": "fail",
             "note": "실패: 배포 실행 failure(%s)" % self.URL, "run": self.URL, "startedAt": self.NOW - 2000}
        d.update(kw)
        return d

    def test_legacy_record_shape_is_due(self):
        a = self.acc([{"id": "sql:0", "kind": "sql", "phase": "pre", "state": "done"}, self.chk()])
        it = deploys.recheck_due(a, self.NOW)
        self.assertIs(it, a["deploy"]["items"][1])
        self.assertEqual(deploys.run_id(a, it), "51718812172")
        self.assertEqual(deploys.run_failed(it), "failure")

    def test_not_due(self):
        cases = {
            "끝남": self.acc([self.chk(state="done", note="배포 성공")], step="done"),
            "진행 중": self.acc([self.chk(state="run")], step="post"),
            "충돌 멈춤(반영 없음)": self.acc(None, merged=None, result="실패: 충돌"),
            "홈페이지 충돌": self.acc([{"kind": "homepage", "phase": "post", "state": "fail", "note": "병합 실패 — 홈페이지 충돌(publish/x)"},
                                 self.chk(state="todo", note="", run=None)], result="병합 실패 — 홈페이지 충돌(publish/x) · 코드는 병합됨 fc48226"),
            "병합 전 SQL 실패": self.acc([{"kind": "sql", "phase": "pre", "state": "fail", "note": "실패: 운영 SQL 078_x.sql — SQL 오류"},
                                    self.chk(state="todo", note="", run=None)], merged=None),
            "시간 초과": self.acc([self.chk(note="실패: 배포 실행 시간 초과(w · 60분)")]),
            "실행이 안 보임": self.acc([self.chk(note="실패: 배포 실행이 보이지 않음(w · fc48226)", run=None)]),
            "번들 없음": self.acc([self.chk(note="실패: 운영 번들에 「x」 없음(https://a.invalid/)", runDoneAt=self.NOW - 1900)]),
            "읽기 오류로 멈춤": self.acc([self.chk(state="run", note="")], result="실패: 읽기 오류가 이어짐(x)"),
            "다른 저장소 주소": self.acc([self.chk(run="https://github.com/o/other/actions/runs/5",
                                           note="실패: 배포 실행 failure(https://github.com/o/other/actions/runs/5)")]),
            "24시간 지남": self.acc([self.chk()], stop=self.NOW - config.DEPLOY_RECHECK_SEC - 1),
            "간격 안": self.acc([self.chk(recheckedAt=self.NOW - EVERY + 1)]),
        }
        for why, a in cases.items():
            self.assertIsNone(deploys.recheck_due(a, self.NOW), why)

    def test_structured_fields_after_first_read(self):
        """첫 읽기 뒤에는 runId · runFailed 칸으로 — 메모(다시 실행 중)가 바뀌어도 계속 다시 본다."""
        it = self.chk(runId=51718812172, runFailed="failure", note="배포 다시 실행 중(2번째 시도 · %s)" % self.URL,
                      recheckedAt=self.NOW - EVERY)
        a = self.acc([it])
        self.assertIs(deploys.recheck_due(a, self.NOW), it)


class RecheckRealRecordTest(Base):
    """12-25 실제 기록(notes/process-board-first-workitem-view)의 꼴 그대로 — runId · runFailed 칸이 없던 때의 옛 기록이 첫 회차에 반영됨으로."""

    def test_first_round_after_merge(self):
        url = "https://github.com/o/notes/actions/runs/51718812172"
        sha = "fc48226ab17bedc1a8b35a9fbc42a5c6914c3a68"
        merged = "병합됨 fc48226 · archive openspec/changes/archive/2026-12-25-x"
        stop = T0
        a = {"kind": "accept", "key": "notes/x", "fp": "b" * 40, "short": "notes", "name": "x", "headSeen": "0d45ef4",
             "mode": "pr", "step": "stopped", "result": "실패: 배포 실행 failure(%s) · 코드는 병합됨 fc48226" % url,
             "startedAt": stop - 800, "stepAt": stop, "at": stop, "errors": 0, "repo": "o/notes", "pr": 327, "branch": "feat/x",
             "base": "main", "url": "https://github.com/o/notes/pull/327", "hadChecks": False, "worktree": None, "tmp": False,
             "deploy": {"items": [
                 {"id": "sql:0", "kind": "sql", "target": "server/sql/094_instance_projects.sql",
                  "verify": "server/sql/verify/094_instance_projects.sql", "phase": "pre", "state": "done", "note": "적용 · 확인 끝",
                  "startedAt": stop - 600},
                 {"id": "check", "kind": "check", "target": "notes-app-build-and-deploy", "url": None, "text": None,
                  "phase": "post", "state": "fail", "note": "실패: 배포 실행 failure(%s)" % url, "startedAt": stop - 150, "run": url}],
                 "source": "openspec/changes/x/deploy.json", "resume": "ci", "merged": merged},
             "archiveDir": "openspec/changes/archive/2026-12-25-x", "archivedInBranch": True, "head": "0d45ef4", "mergeSha": sha}
        save_json(config.actions_file(), {"version": 1, "actions": {"notes/x": a}})
        ops = FakeOps(log=self.logs.append)
        ops.run_view = {"status": "completed", "conclusion": "success", "run_attempt": 3, "head_sha": sha,
                        "updated_at": "2026-12-25T04:04:37Z", "html_url": url}
        proc = events.Processor([{"short": "notes", "repo": "o/notes", "paths": [self.root]}], [{"key": "notes/x", "stage": "종료"}],
                                ops=ops, now=stop + 1800, log=self.logs.append)
        proc.run(None)
        proc.save()
        a = self.action("notes/x")
        self.assertEqual(ops.view_calls, [["api", "repos/o/notes/actions/runs/51718812172", "--jq", deploys.RUN_FIELDS]])
        self.assertEqual(ops.run_calls, [])
        want = merged + " · 반영됨 — 운영 SQL 094_instance_projects.sql · 배포 성공(다시 실행 · 12-25 13:04)"
        self.assertEqual((a["step"], a["result"]), ("done", want))
        it = a["deploy"]["items"][1]
        self.assertEqual((it["state"], it["note"], it["runId"]), ("done", "배포 성공(다시 실행 · 12-25 13:04)", 51718812172))
        self.assertEqual([(x["kind"], x["key"], x["status"], x["result"]) for x in self.inbox()], [("accept", "notes/x", "병합", want)])
        self.assertIsNone(events.Processor([], [], ops=ops, now=stop + 1860)._deploy_unfinished("notes/x"))   # 홍보 단추도 열림


# ---- 상태 기계: 원격 없는 board 저장소(대시보드 먼저) ------------------------------------------------------

BUILD_MJS = r"""import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
const here = path.dirname(path.dirname(fileURLToPath(import.meta.url)))
const out = process.argv[2]
fs.mkdirSync(out, { recursive: true })
fs.copyFileSync(path.join(here, 'app.js'), path.join(out, 'app.js'))
fs.writeFileSync(path.join(out, 'args.json'), JSON.stringify(process.argv.slice(3)) + '\n')
"""


class BoardDeployTest(HomeMixin, Base):
    def setUp(self):
        super().setUp()
        self.make_runner()
        self.repo = H.make_repo(self.root, "board")
        H.write(os.path.join(self.repo, "dashboard/app.js"), "// v1\n")
        H.write(os.path.join(self.repo, "dashboard/tools/build.mjs"), BUILD_MJS)
        H.commit_all(self.repo, "main")
        self.repos = [{"short": "b", "repo": None, "paths": [self.repo], "dashboard": "dashboard"}]
        self.gh = H.FakeGh(self.root, {"live": {}}).__enter__()

    def branch(self, dash=True, deploy=None):
        self.wt = os.path.join(self.root, "wt-y")
        H.git(self.repo, "worktree", "add", "-q", "-b", "feat/y", self.wt)
        H.write(os.path.join(self.wt, "collector.txt"), "새 수집기\n")
        if dash:
            H.write(os.path.join(self.wt, "dashboard/app.js"), "// v2 — 반영 목록\n")
        H.write_change(self.wt, "y", "와이", record="# 기록\n")
        if deploy is not None:
            H.write(os.path.join(self.wt, "openspec/changes/y/deploy.json"), json.dumps(deploy))
        self.head = H.commit_all(self.wt, "y")
        self.changes = [{"key": "b/y", "stage": "검수 대기", "archivedAt": None, "pr": None,
                         "where": {"worktree": self.wt, "branch": "feat/y"}, "sources": ["worktree"]}]
        self.ops = FakeOps(log=self.logs.append)

    def go(self, rows, t):
        proc = events.Processor(self.repos, self.changes, ops=self.ops, now=t, log=self.logs.append)
        apply(rows, proc.run(rows))
        proc.save()
        return self.action("b/y")

    def main_tip(self):
        return H.git(self.repo, "rev-parse", "main").strip()

    @unittest.skipUnless(shutil.which("node"), "node 가 없음 — 대시보드 빌드(build.mjs)를 실제로 돌리는 시험")
    def test_dashboard_pushed_before_main_merge(self):
        self.make_home()
        self.machine()
        self.branch(deploy={"homepage": [{"branch": "publish/x"}]})
        main0 = self.main_tip()
        rows = [ev("accept", "b/y")]
        a = self.go(rows, T0)
        self.assertEqual([(x["kind"], x["phase"]) for x in a["deploy"]["items"]], [("homepage", "pre"), ("dashboard", "pre")])
        self.go(rows, T0 + 60)                                   # archive 커밋
        a = self.go(rows, T0 + 120)                              # 병합 바로 앞 → 병합 전 반영
        self.assertEqual(rows[0][6], "진행 중 — 병합 전 반영 차례(홈페이지 publish/x)")
        self.assertEqual(self.main_tip(), main0)
        a = self.go(rows, T0 + 180)                              # 홈페이지 push(가지 + 대시보드) — board main 은 아직
        tip = self.home_tip()
        self.assertEqual(rows[0][6], "진행 중 — 홈페이지 %s 푸시(대시보드) · 병합할 차례" % tip[:7])
        self.assertEqual(self.main_tip(), main0)                 # 대시보드 먼저
        self.assertEqual(self.home_show("factory/app.js"), "// v2 — 반영 목록")
        args = json.loads(self.home_show("factory/args.json"))
        self.assertEqual(args, ["--client-id", "test.apps.googleusercontent.com", "--domain", "corp.example",
                                "--base", "/factory/", "--sheet-id", "TESTSHEET0000000000000000"])
        self.assertEqual(self.home_show("docs/x.html"), "<p>새 교재</p>")
        self.assertEqual(H.git(self.root, "--git-dir", self.home_origin, "log", "-1", "--format=%s", "main").strip(),
                         "change 보드 대시보드 — b/y(%s)" % a["head"][:7])
        self.assert_main_checkout_untouched()
        a = self.go(rows, T0 + 240)                              # 그다음 main 병합
        self.assertEqual(a["step"], "done")
        self.assertNotEqual(self.main_tip(), main0)
        self.assertRegex(rows[0][6], r"^병합됨 [0-9a-f]{7} · archive openspec/changes/archive/.+-y · 반영됨 — 홈페이지 %s\(가지 1 · 대시보드\)$"
                         % tip[:7])

    def test_dashboard_build_passes_cs_ids_when_configured(self):
        self.make_home()
        self.machine(dashboard={"client_id": "test.apps.googleusercontent.com", "sheet_id": "TESTSHEET0000000000000000",
                                "cs_sheet_id": "CSSHEET0000000000000000", "cs_wiki_folder_id": "CSWIKI00000000000000000"})
        self.branch(deploy={"homepage": [{"branch": "publish/x"}]})
        main0 = self.main_tip()
        rows = [ev("accept", "b/y")]
        a = self.go(rows, T0)
        self.assertEqual([(x["kind"], x["phase"]) for x in a["deploy"]["items"]], [("homepage", "pre"), ("dashboard", "pre")])
        self.go(rows, T0 + 60)                                   # archive 커밋
        a = self.go(rows, T0 + 120)                              # 병합 바로 앞 → 병합 전 반영
        self.assertEqual(rows[0][6], "진행 중 — 병합 전 반영 차례(홈페이지 publish/x)")
        self.assertEqual(self.main_tip(), main0)
        a = self.go(rows, T0 + 180)                              # 홈페이지 push(가지 + 대시보드) — board main 은 아직
        tip = self.home_tip()
        self.assertEqual(rows[0][6], "진행 중 — 홈페이지 %s 푸시(대시보드) · 병합할 차례" % tip[:7])
        self.assertEqual(self.main_tip(), main0)                 # 대시보드 먼저
        self.assertEqual(self.home_show("factory/app.js"), "// v2 — 반영 목록")
        args = json.loads(self.home_show("factory/args.json"))
        self.assertEqual(args, ["--client-id", "test.apps.googleusercontent.com", "--domain", "example.com",
                                "--base", "/factory/", "--sheet-id", "TESTSHEET0000000000000000",
                                "--cs-sheet-id", "CSSHEET0000000000000000", "--cs-wiki-folder-id", "CSWIKI00000000000000000"])
        self.assertEqual(self.home_show("docs/x.html"), "<p>새 교재</p>")
        self.assertEqual(H.git(self.root, "--git-dir", self.home_origin, "log", "-1", "--format=%s", "main").strip(),
                         "change 보드 대시보드 — b/y(%s)" % a["head"][:7])
        self.assert_main_checkout_untouched()
        a = self.go(rows, T0 + 240)                              # 그다음 main 병합
        self.assertEqual(a["step"], "done")
        self.assertNotEqual(self.main_tip(), main0)
        self.assertRegex(rows[0][6], r"^병합됨 [0-9a-f]{7} · archive openspec/changes/archive/.+-y · 반영됨 — 홈페이지 %s\(가지 1 · 대시보드\)$"
                         % tip[:7])

    def test_legacy_dir_gets_redirect_and_last_sw(self):
        """옛 폴더(change-board/)에는 넘김 페이지 · 마지막 sw.js · manifest 만 — 앞 판 파일은 지워지고 아이콘은 남음(dashboard-factory-url)."""
        self.make_home()
        self.machine()
        self.branch(deploy={"homepage": [{"branch": "publish/x"}]})
        old = os.path.join(self.root, "home-old")
        H.git(self.root, "clone", "-q", self.home_origin, old)
        H.write(os.path.join(old, "change-board/app.js"), "// 옛 판\n")
        H.write(os.path.join(old, "change-board/icon-192.png"), "png")
        H.commit_all(old, "옛 대시보드")
        H.git(old, "push", "-q", "origin", "main")
        rows = [ev("accept", "b/y")]
        for t in (T0, T0 + 60, T0 + 120, T0 + 180):
            self.go(rows, t)
        idx = self.home_show("change-board/index.html")
        self.assertIn('location.replace("/factory/" + location.search + location.hash)', idx)
        self.assertIn('http-equiv="refresh"', idx)
        self.assertIn('href="/factory/"', idx)
        sw = self.home_show("change-board/sw.js")
        self.assertIn('const NEW_BASE = "/factory/"', sw)
        self.assertIn('"change-board-"', sw)
        self.assertIn("registration.unregister()", sw)
        man = json.loads(self.home_show("change-board/manifest.webmanifest"))
        self.assertEqual((man["start_url"], man["scope"]), ("/change-board/", "/change-board/"))
        self.assertEqual(self.home_show("change-board/icon-192.png"), "png")
        with self.assertRaises(Exception):
            self.home_show("change-board/app.js")
        self.assertEqual(self.home_show("factory/app.js"), "// v2 — 반영 목록")

    def test_dashboard_cfg_cs_ids(self):
        """(CS) deploy.json dashboard 의 cs_sheet_id · cs_wiki_folder_id 를 읽는다(없으면 빈 글 — 메뉴 없이 빌드)."""
        c = deployplan.dashboard_cfg({})
        self.assertEqual((c["cs_sheet_id"], c["cs_wiki_folder_id"]), ("", ""))
        c = deployplan.dashboard_cfg({"dashboard": {"cs_sheet_id": " CSSHEET0000000000000000 ", "cs_wiki_folder_id": "CSWIKI00000000000000000"}})
        self.assertEqual((c["cs_sheet_id"], c["cs_wiki_folder_id"]), ("CSSHEET0000000000000000", "CSWIKI00000000000000000"))

    def test_dashboard_cfg_defaults(self):
        c = deployplan.dashboard_cfg({})
        self.assertEqual((c["base"], c["dir"], c["legacy_dirs"]), ("/factory/", "factory", ["change-board"]))
        c = deployplan.dashboard_cfg({"dashboard": {"legacy_dirs": ["a", "/b/"]}})
        self.assertEqual(c["legacy_dirs"], ["a", "b"])
        c = deployplan.dashboard_cfg({"dashboard": {"legacy_dirs": [".", "..", "a/b", "", "../x", "ok-1"]}})
        self.assertEqual(c["legacy_dirs"], ["ok-1"])           # 홈페이지 맨 위를 지울 수 있는 값은 받지 않음

    def test_homepage_conflict_before_merge_keeps_main(self):
        self.make_home(conflict=True)
        self.machine()
        self.branch(deploy={"homepage": [{"branch": "publish/x"}]})
        main0 = self.main_tip()
        rows = [ev("accept", "b/y")]
        for t in (T0, T0 + 60, T0 + 120, T0 + 180, T0 + 240):
            self.go(rows, t)
        self.assertEqual(rows[0][6], "병합 실패 — 홈페이지 충돌(publish/x)")
        self.assertEqual(self.main_tip(), main0)                 # 병합하지 않음
        self.assertEqual(self.home_show("docs/x.html"), "<p>남의 글</p>")     # 가지도 이 change 의 화면도 올라가지 않음
        self.assertEqual(self.home_show("factory/app.js"), "// v1")           # 멈춘 뒤에는 병합된 main 의 판
        a = self.action("b/y")
        self.assertEqual([x["state"] for x in a["deploy"]["items"]], ["fail", "fail"])
        self.assert_main_checkout_untouched()

    def test_no_dashboard_change_no_deploy(self):
        self.make_home()
        self.machine()
        self.branch(dash=False)
        rows = [ev("accept", "b/y")]
        for t in (T0, T0 + 60, T0 + 120):
            self.go(rows, t)
        self.assertRegex(rows[0][6], r"^병합됨 [0-9a-f]{7} · archive openspec/changes/archive/.+-y$")

    def test_dashboard_needs_client_id(self):
        self.make_home()
        self.machine(dashboard={})
        self.branch()
        rows = [ev("accept", "b/y")]
        saved = os.environ.pop("CHANGEBOARD_CLIENT_ID", None)
        try:
            self.go(rows, T0)
        finally:
            if saved is not None:
                os.environ["CHANGEBOARD_CLIENT_ID"] = saved
        self.assertEqual(rows[0][6], "실패: 반영 준비 — 이 맥 설정에 대시보드 client_id 가 없음")

    def test_dashboard_client_id_from_workspace_env(self):
        """이 맥 설정에 client_id 가 없으면 작업 공간 .env 의 CHANGEBOARD_CLIENT_ID(대시보드 빌드와 같은 값)."""
        saved = os.environ.get("CHANGEBOARD_CLIENT_ID")
        os.environ["CHANGEBOARD_CLIENT_ID"] = "envid.apps.googleusercontent.com"
        try:
            self.assertEqual(deployplan.dashboard_cfg({"dashboard": {}})["client_id"], "envid.apps.googleusercontent.com")
            self.assertEqual(deployplan.dashboard_cfg({"dashboard": {"client_id": "x.apps.googleusercontent.com"}})["client_id"],
                             "x.apps.googleusercontent.com")
        finally:
            if saved is None:
                os.environ.pop("CHANGEBOARD_CLIENT_ID", None)
            else:
                os.environ["CHANGEBOARD_CLIENT_ID"] = saved

    @unittest.skipUnless(shutil.which("node"), "node 가 없음 — 대시보드 빌드(build.mjs)를 실제로 돌리는 시험")
    def test_second_publish_reuses_worktree_and_cleans_leftovers(self):
        self.make_home()
        self.machine()
        self.branch()
        rows = [ev("accept", "b/y")]
        for t in (T0, T0 + 60, T0 + 120, T0 + 180, T0 + 240):
            self.go(rows, t)
        self.assertEqual(self.action("b/y")["step"], "done")
        wt = os.path.join(config.deploy_work_dir(), "homepage")
        H.write(os.path.join(wt, "factory/junk.txt"), "앞 회차 찌꺼기\n")   # 끊긴 빌드가 남긴 것
        mc = deployplan.machine_config()
        from changeboard.actions import AcceptMachine
        m = AcceptMachine(self.ops, self.repos, self.changes, now=T0 + 300)
        deploys._ensure_worktree(m, deployplan.homepage_cfg(mc))
        self.assertEqual(H.git(wt, "status", "--porcelain"), "")


# ---- 수집기 스냅숏: deploy.json 과 대시보드 폴더 -------------------------------------------------------

class SnapshotTest(Base):
    def test_board_dashboard_change_shows_deploy(self):
        from changeboard.core import collect
        repo = H.make_repo(self.root, "board")
        H.write(os.path.join(repo, "dashboard/app.js"), "// v1\n")
        H.commit_all(repo, "main")
        wt = os.path.join(self.root, "wt-z")
        H.git(repo, "worktree", "add", "-q", "-b", "feat/z", wt)
        H.write(os.path.join(wt, "dashboard/app.js"), "// v2\n")
        H.write_change(wt, "z", "제트")
        H.write(os.path.join(wt, "openspec/changes/z/deploy.json"), json.dumps({"homepage": [{"branch": "publish/z"}]}))
        H.commit_all(wt, "z")
        wt2 = os.path.join(self.root, "wt-w")
        H.git(repo, "worktree", "add", "-q", "-b", "feat/w", wt2)
        H.write_change(wt2, "w", "더블유")
        H.write(os.path.join(wt2, "openspec/changes/w/deploy.json"), '{"prod_sql": 1}')
        H.commit_all(wt2, "w")
        repos = [{"short": "b", "repo": None, "paths": [repo], "dashboard": "dashboard"}]
        cache = {}
        changes, _, _ = collect(repos, cache, None, now=H.NOW)
        by = {c["key"]: c for c in changes}
        self.assertEqual(deployplan.deploy_text(by["b/z"]["deploy"]).splitlines(),
                         ["홈페이지 · publish/z · 병합 전 · 할 일", "대시보드 · dashboard/ · 병합 전 · 할 일"])
        self.assertEqual(by["b/w"]["deploy"], {"items": [], "error": "prod_sql 은 목록이어야 함"})
        self.assertTrue(any(v for v in cache["dashTouch"].values()))
        from changeboard.sheet import change_row, HEADERS, TAB_CHANGES
        row = change_row(by["b/z"])
        self.assertEqual(len(row), len(HEADERS[TAB_CHANGES]))
        self.assertEqual(row[27], "홈페이지 · publish/z · 병합 전 · 할 일\n대시보드 · dashboard/ · 병합 전 · 할 일")


if __name__ == "__main__":
    unittest.main()
