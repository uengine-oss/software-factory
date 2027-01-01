"""그림 미리보기 — changeboard/previews.py. 모든 자료는 지어낸 것이고 시트 · 드라이브는 가짜다.

보는 것: 담을 그림 고르기(비공개 저장소 · 끝난 change · 비공개 물음은 빠짐) · 한 칸 한도와 크기 · 로컬 파일과 드라이브 가운데 어디서 읽나 ·
탭 만들기와 보호 · 바뀐 줄만 쓰기 · 끝나면 비우기 · 못 만든 그림 · 바뀐 것이 없으면 일을 맡기지 않음 · 수집기 한 바퀴.
"""
import base64
import io
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import helpers as H  # noqa: E402
from changeboard import config, previews, progress  # noqa: E402
from changeboard.sheet import save_json  # noqa: E402

try:
    from PIL import Image, ImageDraw
except ImportError:
    Image = None

NOW = H.NOW
REPOS = [{"short": "notes", "atlas": True}, {"short": "vault", "atlas": True, "customer_private": True}, {"short": "lab", "atlas": False}]
LINK = "https://drive.google.com/file/d/%s/view"


def ch(key, stage="구현 중", wt=None, **kw):
    return dict({"key": key, "name": key.split("/")[1], "stage": stage, "where": {"worktree": wt}}, **kw)


def picture(path, w=1280, h=800, noise=False):
    im = Image.effect_noise((w, h), 90).convert("RGB") if noise else Image.new("RGB", (w, h), "#f4f5f7")
    d = ImageDraw.Draw(im)
    for i in range(12):
        d.text((40, 40 + i * 50), "Row %d - offline sync settings" % i, fill="#111")
    im.save(path)
    return path


def ups(key, fid, rel="shot.png", sig=None):
    return {key: {"thumb": rel, "files": {rel: {"id": fid, "sig": sig, "ts": 1}}}}


class Want(unittest.TestCase):
    def test_picks_open_changes_card_pictures_first(self):
        cs = [ch("notes/a", request="보기: [화면.png](%s) · [회의록.pdf](%s)\n%s" % (LINK % "REQPICTURE01", LINK % "REQDOCUMENT1", LINK % "REQUNKNOWN01")),
              ch("notes/b", stage="검수 대기", results={"items": [{"kind": "image", "src": "drive", "id": "RESPICTURE01"}, {"kind": "image", "src": "drive", "id": "RESOLDPIC001", "old": True},
                                                              {"kind": "video", "src": "yt", "id": "RESVIDEO0001"}]})]
        got = previews.want(cs, REPOS, ups("notes/a", "THUMBPIC0001"), {"notes/a": {"mock": {"ask": "A-1", "pics": [{"id": "MOCKPIC00001"}]}}})
        self.assertEqual([x["id"] for x in got], ["THUMBPIC0001", "RESPICTURE01", "MOCKPIC00001", "REQPICTURE01"])

    def test_private_and_ended_changes_are_never_kept(self):
        for c in (ch("vault/a"), ch("lab/a"), ch("notes/a", stage="종료"), ch("notes/a", stage="버림")):
            c["request"] = "그림.png " + LINK % "REQPICTURE01"
            self.assertEqual(previews.want([c], REPOS, ups(c["key"], "THUMBPIC0001"), {c["key"]: {"mock": {"pics": [{"id": "MOCKPIC00001"}]}}}), [], c["key"] + c["stage"])

    def test_private_question_mock_is_left_out(self):
        m = {"notes/a": {"mock": {"ask": "A-1205-01", "pics": [{"id": "MOCKPIC00001"}]}}}
        self.assertEqual(previews.want([ch("notes/a")], REPOS, {}, m, hidden={"A-1205-01"}), [])
        self.assertEqual(len(previews.want([ch("notes/a")], REPOS, {}, m)), 1)

    def test_journal_pictures_come_last_and_newest_first(self):
        shot = lambda n, at: {"at": "2026-12-05T%02d:00:00+09:00" % at, "kind": "사진", "ref": "JOURNALPIC%02d" % n, "name": "a.png"}
        cs = [ch("notes/a", news={"items": [shot(n, 20 - n) for n in range(6)] + [{"at": "2026-12-05T09:00:00+09:00", "kind": "단계", "stage": "검수 대기"}]}),
              ch("notes/b", news={"items": [shot(9, 19)]}), ch("notes/c", stage="종료", news={"items": [shot(8, 19)]}), ch("notes/d", news=None)]
        got = previews.want(cs, REPOS, ups("notes/a", "THUMBPIC0001"))
        self.assertEqual([x["id"][-2:] for x in got], ["01", "00", "01", "09", "02", "03"])
        self.assertNotIn("_at", got[1])

    def test_limit_and_dedupe(self):
        cs = [ch("notes/c%d" % i, request="a.png " + LINK % ("PICTURE%05d" % (i // 2))) for i in range(400)]
        got = previews.want(cs, REPOS, {})
        self.assertEqual(len(got), previews.MAX)
        self.assertEqual(len({x["id"] for x in got}), previews.MAX)


@unittest.skipIf(Image is None, "Pillow 없음")
class Shrink(unittest.TestCase):
    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.addCleanup(self.env.__exit__, None, None, None)

    def size(self, t):
        self.assertLessEqual(len(t), previews.CELL)
        return Image.open(io.BytesIO(base64.b64decode(t)))

    def test_fits_one_cell(self):
        root = self.env.root
        wide = self.size(previews.shrink(picture(os.path.join(root, "w.png"))))
        self.assertEqual((wide.format, wide.size), ("JPEG", (876, 547)))
        phone = self.size(previews.shrink(picture(os.path.join(root, "p.png"), 780, 1688)))
        self.assertGreater(phone.size[0], 460)                  # 휴대폰 화면도 폭이 남는다
        self.size(previews.shrink(picture(os.path.join(root, "n.png"), 1600, 1000, noise=True)))   # 잘 줄지 않는 그림도 한도 안
        small = self.size(previews.shrink(picture(os.path.join(root, "s.png"), 120, 90)))
        self.assertEqual(small.size, (120, 90))                 # 키우지 않는다

    def test_transparent_becomes_white(self):
        p = os.path.join(self.env.root, "t.png")
        Image.new("RGBA", (50, 50), (0, 0, 0, 0)).save(p)
        self.assertGreater(min(self.size(previews.shrink(p)).getpixel((25, 25))), 250)

    @unittest.skipUnless(os.path.exists("/usr/bin/sips"), "macOS 만")
    def test_sips_without_pillow(self):
        p = picture(os.path.join(self.env.root, "w.png"))
        with mock.patch.dict(sys.modules, {"PIL": None}):
            t = previews.shrink(p)
        self.assertEqual(self.size(t).size, (876, 547))

    def test_reads_local_file_only_when_unchanged(self):
        p = picture(os.path.join(self.env.root, "w.png"))
        got = []
        fetch = lambda fid, dest: (got.append(fid), picture(dest + ".png"), os.replace(dest + ".png", dest))
        previews.make({"id": "THUMBPIC0001", "path": p, "sig": progress._sig(p)}, fetch)
        self.assertEqual(got, [])
        previews.make({"id": "THUMBPIC0001", "path": p, "sig": [1, 2]}, fetch)
        previews.make({"id": "MOCKPIC00001"}, fetch)
        self.assertEqual(got, ["THUMBPIC0001", "MOCKPIC00001"])


class Sheet(unittest.TestCase):
    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.addCleanup(self.env.__exit__, None, None, None)
        os.makedirs(config.progress_dir(), exist_ok=True)
        self.fake, self.logs, self.made = H.FakeSheets(), [], []
        p = mock.patch.object(previews, "make", self.make)
        p.start()
        self.addCleanup(p.stop)

    def make(self, x, fetch):
        self.made.append(x["id"])
        if x["id"].startswith("BAD"):
            raise RuntimeError("받지 못함")
        return "jpeg-" + x["id"]

    def run_(self, *ids, now=NOW, key="notes/a", **kw):
        c = ch(key, request="\n".join("a.png " + LINK % i for i in ids), **kw)
        return previews.cycle([c], REPOS, now, self.logs.append, "sid-1", client=self.fake, fetch=None)

    def rows(self):
        cells = self.fake.sheets.get(previews.TAB, {}).get("cells", {})
        return {v: cells.get((r, 3)) for (r, c), v in cells.items() if c == 1 and r > 1}

    def test_creates_hidden_protected_tab_and_writes(self):
        self.assertTrue(self.run_("PICTURE00001", "PICTURE00002"))
        self.assertEqual(self.rows(), {"PICTURE00001": "jpeg-PICTURE00001", "PICTURE00002": "jpeg-PICTURE00002"})
        s = self.fake.sheets[previews.TAB]
        self.assertTrue(s["protected"])
        self.assertEqual(s["editors"], [self.fake.owner])

    def test_nothing_to_do_makes_no_calls(self):
        self.assertFalse(previews.cycle([ch("notes/a")], REPOS, NOW, self.logs.append, "sid-1", client=self.fake))
        self.assertEqual((self.fake.calls, self.fake.reads), ([], []))
        self.run_("PICTURE00001")
        n = len(self.fake.calls) + len(self.fake.reads)
        self.assertFalse(self.run_("PICTURE00001", now=NOW + 60))
        self.assertEqual(len(self.fake.calls) + len(self.fake.reads), n)

    def test_only_new_picture_is_made_and_dropped_row_is_cleared(self):
        self.run_("PICTURE00001", "PICTURE00002")
        self.made.clear()
        self.run_("PICTURE00002", "PICTURE00003", now=NOW + 60)
        self.assertEqual(self.made, ["PICTURE00003"])
        self.assertEqual(sorted(self.rows()), ["PICTURE00002", "PICTURE00003"])

    def test_ended_or_private_change_empties_the_tab(self):
        self.run_("PICTURE00001")
        self.assertTrue(self.run_("PICTURE00001", now=NOW + 60, stage="종료"))
        self.assertEqual(self.rows(), {})
        self.assertFalse(self.run_("PICTURE00001", now=NOW + 120, stage="종료"))

    def test_bad_picture_does_not_stop_others_and_is_not_retried_each_minute(self):
        self.run_("BADPICTURE01", "PICTURE00002")
        self.assertEqual(list(self.rows()), ["PICTURE00002"])
        self.assertTrue(any("만들지 못함" in m for m in self.logs))
        self.made.clear()
        self.run_("BADPICTURE01", "PICTURE00002", "PICTURE00003", now=NOW + 60)
        self.assertEqual(self.made, ["PICTURE00003"])
        self.run_("BADPICTURE01", "PICTURE00002", "PICTURE00003", now=NOW + previews.FULL_SEC + 120)
        self.assertEqual(self.made, ["PICTURE00003", "BADPICTURE01"])

    def test_many_pictures_are_spread_over_rounds(self):
        ids = ["PICTURE%05d" % i for i in range(previews.PER_RUN + 3)]
        self.run_(*ids)
        self.assertEqual(len(self.rows()), previews.PER_RUN)
        self.assertTrue(self.run_(*ids, now=NOW + 60))
        self.assertEqual(sorted(self.rows()), ids)
        self.assertFalse(self.run_(*ids, now=NOW + 120))

    def test_failed_write_waits_before_retry(self):
        with mock.patch.object(self.fake, "values_batch_update", side_effect=RuntimeError("시트 오류")):
            self.assertRaises(RuntimeError, self.run_, "PICTURE00001")
        self.assertFalse(self.run_("PICTURE00001", now=NOW + 60))
        self.assertTrue(self.run_("PICTURE00001", now=NOW + previews.RETRY_SEC + 60))
        self.assertEqual(list(self.rows()), ["PICTURE00001"])

    def test_real_round_spawns_worker_and_does_not_touch_the_sheet(self):
        with mock.patch.object(progress, "_spawn_worker") as spawn:
            previews.cycle([ch("notes/a", request="a.png " + LINK % "PICTURE00001")], REPOS, NOW, self.logs.append, "sid-1")
        self.assertEqual(spawn.call_args[0][1:], ("preview_upload.py", previews.LOG))
        self.assertEqual(self.made, [])
        self.assertTrue(os.path.isfile(os.path.join(config.COLLECTOR_DIR, "preview_upload.py")))

    def test_list_changed_while_working_is_picked_up_by_the_same_worker(self):
        def slow(x, fetch):
            if x["id"] == "PICTURE00001":        # 만드는 사이 다음 회차가 돌아 change 가 끝남
                with mock.patch.object(progress, "_spawn_worker"):
                    previews.cycle([ch("notes/a", stage="종료")], REPOS, NOW + 60, self.logs.append, "sid-1")
            return "jpeg"
        with mock.patch.object(previews, "make", slow):
            self.run_("PICTURE00001")
        self.assertEqual(self.rows(), {})

    def test_second_worker_does_nothing(self):
        from changeboard import filelock
        with filelock.held(os.path.join(config.progress_dir(), previews.LOCK)):
            self.run_("PICTURE00001")
        self.assertEqual(self.made, [])

    def test_unreadable_upload_ledger_does_not_empty_the_tab(self):
        self.run_("PICTURE00001")
        H.write(os.path.join(config.progress_dir(), progress.UPLOADS), "{")
        self.assertFalse(previews.cycle([ch("notes/a")], REPOS, NOW + 60, self.logs.append, "sid-1", client=self.fake, fetch=None))
        self.assertEqual(len(self.rows()), 1)

    def test_dashboard_reads_the_same_tab_and_columns(self):
        dash = os.path.join(os.path.dirname(os.path.dirname(HERE)), "dashboard")
        with open(os.path.join(dash, "sheets.js"), encoding="utf-8") as f:
            src = f.read()
        self.assertIn("var PREVIEWS = '%s'" % previews.TAB, src)
        with open(os.path.join(dash, "tools", "previews.test.mjs"), encoding="utf-8") as f:   # 화면 시험의 표도 같은 머리로
            self.assertIn("book['%s'] = [[%s]" % (previews.TAB, ", ".join("'%s'" % h for h in previews.HEADER)), f.read())

    def test_off_switch(self):
        with mock.patch.dict(os.environ, {"CHANGEBOARD_PREVIEWS": "off"}):
            self.assertFalse(self.run_("PICTURE00001"))


class Round(unittest.TestCase):
    def test_run_once_puts_progress_photo_into_the_tab(self):
        fake, logs = self.round(mock.patch.object(previews, "make", lambda x, fetch: "jpeg-" + x["id"]))
        cells = fake.sheets.get(previews.TAB, {}).get("cells", {})
        self.assertEqual([cells.get((2, i)) for i in (1, 2, 3)], ["THUMBPIC0001", "notes/offline-sync", "jpeg-THUMBPIC0001"], logs)

    def test_failure_leaves_the_snapshot_and_other_tabs(self):
        good, _ = self.round(mock.patch.object(previews, "make", lambda x, fetch: "jpeg"))
        fake, logs = self.round(mock.patch.object(previews, "publish", side_effect=RuntimeError("시트가 거절함")))
        self.assertTrue([x for x in logs if x.startswith("미리보기 실패")], logs)
        self.assertEqual(set(good.sheets) - set(fake.sheets), {previews.TAB})
        self.assertIn("notes/offline-sync", [str(v) for v in fake.sheets["변경"]["cells"].values()])

    def round(self, patch):
        from changeboard.runner import run_once
        with H.TempEnv() as env:
            root = os.path.join(env.root, "notes")
            H.sh(["git", "init", "-q", "-b", "main", root], env.root)
            H.write(os.path.join(root, "README.md"), "x")
            H.git(root, "add", "-A")
            H.git(root, "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", "a")
            H.write_change(root, "offline-sync", "오프라인 동기화")
            repos = [{"short": "notes", "repo": None, "paths": [root], "atlas": True, "customer_private": False, "direct_archive": False, "tests": [], "prompts": [], "dashboard": None}]
            os.makedirs(config.progress_dir(), exist_ok=True)
            save_json(os.path.join(config.progress_dir(), progress.UPLOADS), dict(ups("notes/offline-sync", "THUMBPIC0001")))
            fake, logs = H.FakeSheets(), []
            with patch, mock.patch.object(progress, "_spawn_worker") as spawn:
                run_once(repos, sheet_client=fake, log=logs.append, now=NOW)
            self.assertFalse(spawn.called)
            return fake, logs


if __name__ == "__main__":
    unittest.main()
