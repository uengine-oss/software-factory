"""(v1.6) review-request.sh 의 deploy.json 미리 보기 — Accept 하면 운영에 나가는 것을 검수 요청 전에 본다.

꼴 규칙은 수집기 deployplan.parse_deploy 와 같아야 하고(같은 까닭 글), 결과 표시 낱말은 deploys.SQL_MARKS 와 같아야 한다.
운영 SQL 은 두 번 돌려도 되는 꼴인지(도구 꼴만), 확인 질의는 raise exception 을 가지는지 본다. 실패하면 종료 2 · 줄을 쓰지 않는다.
새 판 경로는 CHANGEBOARD_REVIEW_REQUEST(기본 .claude/tools/change/review-request.sh). 옛 판(미리 보기 없음)이면 건너뛴다.
archive 미리 보기는 CHANGEBOARD_OPENSPEC 을 없는 경로로 두어 건너뛴다(그쪽은 test_archive_precheck).
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest

import helpers as H
from changeboard import config, deployplan, deploys

REVIEW_SCRIPT = os.environ.get("CHANGEBOARD_REVIEW_REQUEST") or os.path.join(config.TOOLS_DIR, "review-request.sh")


def _new_script():
    try:
        with open(REVIEW_SCRIPT, encoding="utf-8") as f:
            return "DEPLOY_SQL_MARKS=" in f.read()
    except OSError:
        return False


GOOD_SQL = """-- 휴지통(두 번 돌려도 됨)
create table if not exists public.notes_trash (id uuid primary key, note_id uuid not null, deleted_at timestamptz default now());
create index if not exists notes_trash_note on public.notes_trash (note_id);
alter table public.notes add column if not exists trashed_at timestamptz;
alter table public.notes_trash drop constraint if exists notes_trash_note_fk;
alter table public.notes_trash add constraint notes_trash_note_fk foreign key (note_id) references public.notes (id);
create or replace function public.trash_note(n uuid) returns void language plpgsql as $$
begin
  insert into public.notes_trash (id, note_id) values (gen_random_uuid(), n);   -- 함수 본문 안은 보지 않음
end $$;
drop policy if exists "trash owner" on public.notes_trash;
create policy "trash owner" on public.notes_trash for select using (true);
drop trigger if exists notes_trash_touch on public.notes_trash;
create trigger notes_trash_touch before update on public.notes_trash for each row execute function public.touch();
do $$ begin
  create type public.trash_reason as enum ('user', 'expired');
exception when duplicate_object then null;
end $$;
insert into public.settings (key, value) values ('trash_days', '30') on conflict (key) do nothing;
comment on table public.notes_trash is 'drop table x 같은 글은 글자일 뿐';
grant select on public.notes_trash to authenticated;
"""
GOOD_VERIFY = """do $$ begin
  if not exists (select 1 from information_schema.tables where table_name = 'notes_trash') then
    raise exception 'notes_trash 없음';
  end if;
end $$;
"""
GOOD_DEPLOY = {"prod_sql": [{"file": "server/sql/078_trash.sql", "verify": "server/sql/verify/078_trash.sql"}],
               "homepage": [{"branch": "publish/trash"}], "k8s_prs": ["example-org/app-k8s#16"],
               "deploy_check": {"workflow": "notes-build-and-deploy", "url": "https://example.org/notes/", "bundle_text": "휴지통"}}


@unittest.skipUnless(_new_script() and H.BASH, "review-request.sh 새 판(deploy.json 미리 보기) 또는 bash 없음")
class DeployPrecheckTest(unittest.TestCase):

    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="cb-deploy-precheck-"))
        self.repo = os.path.join(self.root, "repo")
        H.write_change(self.repo, "trash", "휴지통")
        self.ch = os.path.join(self.repo, "openspec/changes/trash")
        H.write_verify(self.ch)          # 검수 요청 관문(verify.md 통과) — 여기서 보는 것은 그 뒤의 deploy.json 미리 보기
        self.rec = os.path.join(self.ch, "record.md")
        self.put("server/sql/078_trash.sql", GOOD_SQL)
        self.put("server/sql/verify/078_trash.sql", GOOD_VERIFY)
        self.deploy(GOOD_DEPLOY)
        self.git("init", "-q", "-b", "main")
        self.git("add", "-A")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "init")

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def git(self, *a):
        subprocess.run(["git", "-C", self.repo] + list(a), check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def put(self, rel, text):
        H.write(os.path.join(self.repo, rel), text)

    def deploy(self, obj):
        H.write(os.path.join(self.ch, "deploy.json"), obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False))

    def run_script(self, *args):
        e = dict(os.environ, CHANGEBOARD_OPENSPEC=os.path.join(self.root, "없는-openspec"),   # archive 미리 보기 건너뜀
                 CHANGEBOARD_ROOT=os.path.join(self.root, "없는-보드"))   # 영향 수준 관문 건너뜀(test_impactlevel 이 본다)
        return subprocess.run([H.BASH, REVIEW_SCRIPT, self.ch, "--at", "2026-12-07 10:00"] + list(args), stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True, timeout=120, env=e)

    def refused(self, *needles):
        p = self.run_script()
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertIn("검수 요청 거절 — deploy.json 미리 보기 실패", p.stderr)
        for n in needles:
            self.assertIn(n, p.stderr)
        self.assertFalse(os.path.exists(self.rec), "줄을 쓰지 않음")
        return p

    def test_marks_match_collector(self):
        with open(REVIEW_SCRIPT, encoding="utf-8") as f:
            m = re.search(r"^DEPLOY_SQL_MARKS='([^']*)'$", f.read(), re.M)
        self.assertEqual(tuple(m.group(1).split("|")), deploys.SQL_MARKS)

    def test_good_passes_and_lists_what_goes_out(self):
        p = self.run_script()
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("deploy.json 미리 보기 통과 — Accept 하면 운영에 나가는 것: 운영 SQL 078_trash.sql(병합 전) · "
                      "k8s PR example-org/app-k8s#16 · 홈페이지 publish/trash · 배포 확인 notes-build-and-deploy", p.stdout)
        self.assertNotIn("알림:", p.stderr)
        with open(self.rec, encoding="utf-8") as f:
            self.assertIn("- 검수 요청 · 2026-12-07 10:00", f.read())

    def test_shape_errors_match_collector(self):
        """꼴이 틀린 deploy.json 은 수집기 parse_deploy 와 같은 까닭으로 거절."""
        cases = [
            "{",
            "[]",
            {"prod_sql": [], "homepag": []},
            {"prod_sql": {"file": "a.sql"}},
            {"prod_sql": [{"file": "a.sql", "check": "b.sql"}]},
            {"prod_sql": [{"file": "../a.sql"}]},
            {"prod_sql": [{"file": "/abs/a.sql"}]},
            {"prod_sql": [{"file": "a b.sql"}]},
            {"prod_sql": [{"file": "a.txt"}]},
            {"prod_sql": [{"file": "a.sql", "verify": "a.sql"}]},
            {"prod_sql": [{"file": "a.sql"}, {"file": "a.sql"}]},
            {"homepage": [{"branch": "main"}]},
            {"homepage": [{"branch": "publish/x"}, {"branch": "publish/x"}]},
            {"homepage": ["publish/x"]},
            {"k8s_prs": ["example-org/app-k8s/16"]},
            {"deploy_check": {"workflow": ""}},
            {"deploy_check": {"workflow": "w", "url": "http://x"}},
            {"deploy_check": {"workflow": "w", "bundle_text": "글"}},
            {"deploy_check": {"workflow": "w", "branch": "main"}},
            {"k8s_prs": ["o/r#%d" % i for i in range(1, 22)]},
        ]
        for obj in cases:
            text = obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False)
            with self.subTest(text=text[:60]):
                spec, err = deployplan.parse_deploy(text)
                self.assertIsNotNone(err)
                self.deploy(text)
                self.refused("deploy.json 꼴 틀림 — " + err)

    def test_missing_files(self):
        self.deploy({"prod_sql": [{"file": "server/sql/079_none.sql", "verify": "server/sql/verify/079_none.sql"}]})
        self.refused("운영 SQL 파일 없음 — server/sql/079_none.sql", "운영 SQL 확인 질의 파일 없음 — server/sql/verify/079_none.sql")

    def test_not_twice_safe_forms(self):
        cases = [
            ("create table public.t (id int);", "create table — if not exists · or replace 가 없음"),
            ("create unique index t_x on public.t (x);", "create index — if not exists · or replace 가 없음"),
            ("create function public.f() returns int language sql as $$ select 1 $$;", "create function — if not exists · or replace"),
            ('create policy "p" on public.t for select using (true);', 'create policy — if not exists · or replace 가 없음(없으면 먼저 drop policy if exists "p"'),
            ("create type public.k as enum ('a');", "create type —"),
            ("drop table public.t;", "drop — if exists 가 없음"),
            ("alter table public.t add column x int;", "add column — if not exists 가 없음"),
            ("alter table public.t add x int;", "add column — if not exists 가 없음"),
            ("alter table public.t drop column x;", "drop column · constraint — if exists 가 없음"),
            ("alter table public.t add constraint t_x unique (x);", "add constraint t_x — 먼저 drop constraint if exists t_x"),
            ("alter table public.t add primary key (id);", "이름 없는 제약"),
            ("alter table public.t rename column x to y;", "rename — 두 번 돌리면 실패"),
            ("alter type public.k add value 'b';", "alter type … add value — if not exists 가 없음"),
            ("alter publication app_realtime add table public.t;", "alter publication … add table"),
            ("insert into public.settings (key, value) values ('a', '1');", "insert — on conflict · where not exists 가 없어"),
        ]
        for sql, why in cases:
            with self.subTest(sql=sql):
                self.put("server/sql/078_trash.sql", "-- create table if not exists 주석은 보지 않음\n" + sql + "\n")
                self.refused("server/sql/078_trash.sql — 1번째 문장 「", why)

    def test_do_blocks_comments_and_strings_are_not_read(self):
        self.put("server/sql/078_trash.sql", "/* drop table a; */\n-- insert into b values (1);\n"
                 "do $body$ begin if not exists (select 1 from pg_publication_tables where tablename = 't') then\n"
                 "  alter publication app_realtime add table public.t; end if; end $body$;\n"
                 "update public.t set x = 'create table y (z int); drop table q' where x is null;\n"
                 "insert into public.t (id) select 1 where not exists (select 1 from public.t where id = 1);\n")
        p = self.run_script()
        self.assertEqual(p.returncode, 0, p.stderr)

    def test_result_marker_words_refused(self):
        self.put("server/sql/078_trash.sql", GOOD_SQL + "-- Success 를 기대\n")
        self.refused("server/sql/078_trash.sql — 결과 표시 낱말(Success)이 있음")
        self.put("server/sql/078_trash.sql", GOOD_SQL)
        self.put("server/sql/verify/078_trash.sql", GOOD_VERIFY.replace("notes_trash 없음", "ERROR: notes_trash 없음"))
        self.refused("server/sql/verify/078_trash.sql — 결과 표시 낱말(ERROR)이 있음")

    def test_verify_must_raise_and_only_read(self):
        self.put("server/sql/verify/078_trash.sql", "select count(*) from public.notes_trash;\n")
        self.refused("server/sql/verify/078_trash.sql — raise exception 이 없음")
        self.put("server/sql/verify/078_trash.sql", GOOD_VERIFY + "update public.notes set trashed_at = null;\n")
        self.refused("server/sql/verify/078_trash.sql — 확인 질의가 바꾸는 문장을 가짐(update)")

    def test_notices_do_not_refuse(self):
        """git 에 아직 없는 파일 · verify 없는 SQL 은 알리기만 — 줄은 쓴다."""
        self.put("server/sql/079_more.sql", "create table if not exists public.more (id int);\n")
        self.deploy({"prod_sql": [{"file": "server/sql/079_more.sql"}]})
        self.git("rm", "-q", "--cached", "openspec/changes/trash/deploy.json")
        p = self.run_script()
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("알림: server/sql/079_more.sql 이 아직 git 에 없음", p.stderr)
        self.assertIn("알림: server/sql/079_more.sql 에 확인 질의(verify)가 없음", p.stderr)
        self.assertIn("알림: openspec/changes/trash/deploy.json 이 아직 git 에 없음", p.stderr)
        self.assertTrue(os.path.exists(self.rec))

    def test_clear_and_no_deploy_json_skip(self):
        self.deploy("{")
        p = self.run_script("--clear")
        self.assertEqual(p.returncode, 0, p.stderr)
        os.remove(os.path.join(self.ch, "deploy.json"))
        p = self.run_script()
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertNotIn("deploy.json", p.stdout + p.stderr)


if __name__ == "__main__":
    unittest.main()
