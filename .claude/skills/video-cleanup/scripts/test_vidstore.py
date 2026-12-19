#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""vidstore 시험 — 임시 폴더의 가짜 단위들 + rclone 로컬 원격(임시 폴더)만 쓴다.

진짜 드라이브(config.json 의 remote) 와 진짜 파일은 건드리지 않는다:
  - RCLONE_CONFIG 를 빈 임시 파일로 바꿔 진짜 원격 설정이 보이지 않게 하고,
  - 원격은 환경 변수로 만든 local 형식 원격 vidtest: 뿐이다.
실행: python3 -m unittest -v test_vidstore   (scripts/ 에서)
"""
import fcntl
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "vidstore.py")
sys.path.insert(0, HERE)
import vidstore  # noqa: E402

REAL_RCLONE = shutil.which("rclone")
DAY = 86400.0
REAL_NOW = time.time()
FAKE_NOW = REAL_NOW + 30 * DAY          # 시험 시계: 만든 파일은 모두 30일 묵은 셈
NFD = lambda s: unicodedata.normalize("NFD", s)  # noqa: E731

GIT_ENV = dict(os.environ, GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")
GIT = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
       "-c", "core.hooksPath=/dev/null"]

WRAPPER = r'''#!%(py)s
# 시험용 rclone 감싸개: 호출을 적고, 모드에 따라 원격 파일을 망가뜨리거나 check 결과를 속인다.
import os, subprocess, sys
args = sys.argv[1:]
calls = os.environ.get("VIDSTORE_TEST_CALLS")
if calls:
    with open(calls, "a", encoding="utf-8") as f:
        f.write(" ".join(args[:1]) + "\n")
mode = os.environ.get("VIDSTORE_TEST_RCLONE_MODE", "")
target = os.environ.get("VIDSTORE_TEST_TARGET", "")
def opt(name):
    return args[args.index(name) + 1]
if args and args[0] == "check" and mode in ("check-lies", "check-fails"):
    with open(opt("--files-from-raw"), encoding="utf-8") as f:
        rels = [l.rstrip("\n") for l in f if l.strip()]
    with open(opt("--combined"), "w", encoding="utf-8") as f:
        for r in rels:
            f.write(("* " if (mode == "check-fails" and r == target) else "= ") + r + "\n")
    sys.exit(1 if mode == "check-fails" else 0)
if args[:2] == ["lsjson", "--dirs-only"] and mode == "touch-local":
    with open(os.environ["VIDSTORE_TEST_LOCAL"], "ab") as f:   # 확인이 끝난 뒤 · 지우기 전에 로컬이 바뀜
        f.write(b"more")
rc = subprocess.call([os.environ["VIDSTORE_REAL_RCLONE"]] + args)
if args and args[0] == "copy" and "영상 원본" in args[2] and mode in ("corrupt", "check-lies") and target:
    p = os.path.join(args[2].split(":", 1)[1], target)
    if os.path.exists(p):
        st = os.stat(p)
        with open(p, "r+b") as f:
            b = f.read(1)
            f.seek(0)
            f.write(bytes([b[0] ^ 0xFF]))
        os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))
sys.exit(rc)
'''


def write(path, data=b"", mtime=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if isinstance(data, str):
        data = data.encode("utf-8")
    with open(path, "wb") as f:
        f.write(data)
    if mtime is not None:
        os.utime(path, (mtime, mtime))
    return path


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def read_bytes(path):
    with open(path, "rb") as f:
        return f.read()


def md5(path):
    with open(path, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def blob(tag, size=2048):
    """파일마다 다른 내용."""
    seed = hashlib.sha256(tag.encode("utf-8")).digest()
    return (seed * (size // len(seed) + 1))[:size]


class Fixture(object):
    """임시 폴더에 찾는 곳 두 개(ws: 접두 없음, proj: git 저장소, 접두 proj)와 가짜 단위들을 만든다."""

    def __init__(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="vidstore-test-"))
        self.ws = os.path.join(self.tmp, "ws")
        self.proj = os.path.join(self.tmp, "proj")
        self.never_in_root = os.path.join(self.ws, "private")
        self.downloads = os.path.join(self.tmp, "Downloads")
        self.remote_root = os.path.join(self.tmp, "remote")
        self.state = os.path.join(self.tmp, "state")
        self.conf = os.path.join(self.tmp, "config.json")
        self.rclone_conf = os.path.join(self.tmp, "rclone.conf")
        self.calls = os.path.join(self.tmp, "rclone-calls.txt")
        self.wrapper = os.path.join(self.tmp, "rclone-wrapper.py")
        write(self.rclone_conf, b"")
        write(self.wrapper, WRAPPER % {"py": sys.executable})
        os.chmod(self.wrapper, 0o755)
        self.orig = {}          # 상대 경로 → md5 (처음 내용)
        self.mode = ""
        self.target = ""

    def cleanup(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    # ------------------------------------------------------------ 설정 · 실행
    def config(self, **over):
        cfg = load(os.path.join(HERE, "config.example.json"))
        cfg.update({
            "remote": "vidtest:" + self.remote_root + "/",
            "roots": [{"path": self.ws, "prefix": ""}, {"path": self.proj, "prefix": "proj"}],
            "never": [self.never_in_root, self.downloads, "~/Downloads", "~/Movies", "~/Desktop",
                      "~/Documents", "~/Library", "~/.claude", "/private/tmp"],
            "state_dir": self.state,
            "disk_path": self.tmp,
            "rclone": self.wrapper,
            "test_mode": True,
        })
        cfg.update(over)
        real = os.path.join(HERE, "config.json")   # 사람이 만든 진짜 설정(있으면)의 원격은 쓰지 않는다
        if os.path.exists(real):
            assert cfg["remote"] != load(real).get("remote"), "시험이 진짜 원격을 가리키면 안 됨"
        with open(self.conf, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False)
        return cfg

    def env(self, now=FAKE_NOW):
        e = dict(os.environ)
        e.pop("VIDSTORE_CONFIG", None)
        e.update({
            "RCLONE_CONFIG": self.rclone_conf,
            "RCLONE_CONFIG_VIDTEST_TYPE": "local",
            "VIDSTORE_REAL_RCLONE": REAL_RCLONE,
            "VIDSTORE_TEST_CALLS": self.calls,
            "VIDSTORE_TEST_RCLONE_MODE": self.mode,
            "VIDSTORE_TEST_TARGET": self.target,
            "VIDSTORE_TEST_LOCAL": self.p("ws/demo/vidA/" + self.target) if self.target else "",
        })
        if now is not None:
            e["VIDSTORE_TEST_NOW"] = repr(now)
        return e

    def run(self, *args, now=FAKE_NOW):
        return subprocess.run([sys.executable, SCRIPT, "--config", self.conf] + list(args),
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=self.env(now),
                              universal_newlines=True, timeout=300)

    def scan_json(self, *extra):
        p = self.run("scan", "--json", *extra)
        assert p.returncode == 0, p.stderr
        return json.loads(p.stdout)

    def p(self, rel):
        return os.path.join(self.tmp, rel)

    def remote(self, unit, rel):
        return os.path.join(self.remote_root, "영상 원본", unit, rel)

    def add(self, rel, data=None, mtime=None):
        data = blob(rel) if data is None else data
        write(self.p(rel), data, mtime)
        self.orig[rel] = md5(self.p(rel))
        return self.p(rel)

    def git(self, *args):
        subprocess.check_call(GIT + ["-C", self.proj] + list(args), env=GIT_ENV,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # ------------------------------------------------------------ 표준 나무
    def build(self):
        A = "ws/demo/vidA/"
        self.add(A + "sections.json", "{}")
        self.add(A + "notes.md", "# 메모")
        self.add(A + "record.mjs", "// rec")
        self.add(A + "rec/clip.webm")
        self.add(A + "rec/shot.png")
        self.add(A + "out/final.mp4", blob("final", 64 * 1024))
        self.add(A + "out/final.srt", "1\n00:00 --> 00:01\n자막\n")
        self.add(A + "out/thumb.jpg")
        self.add(A + "frames/f001.png")
        self.add(A + "narration/narration.json", "[]")        # 도구 폴더 안 표지 → vidA 로 올라감
        self.add(A + "narration/scene-01.wav")
        self.add(A + "assets/bg.jpg")                           # 도구 폴더 밖 그림 → 남음
        self.add(A + "assets/bgm.mp3")                          # 소리는 어디든 → 옮김
        self.add(A + "logo.png")                                # 맨 위 그림 → 남음
        self.add(A + NFD("화면 기록 2026-11-01 오전 10.00.00.mov"))  # 화면 기록(NFD) → 남음
        self.add(A + "rec/Screen Recording 2026-11-01 at 10.00.00.mov")
        self.add(A + "out/" + NFD("한글 영상.mp4"))             # 한글(NFD) → 옮김, 이름 그대로
        self.add(A + "node_modules/pkg/x.mp4")                  # 건너뛰는 폴더 → 남음
        self.add(A + ".cache/y.mp4")                            # 숨은 폴더 → 남음
        os.symlink("../rec/clip.webm", self.p(A + "out/link.mp4"))      # 링크 → 남음, 안 따라감
        self.add("Downloads/stuff.mp4")
        os.symlink(self.downloads, self.p(A + "rec/linkdir"))           # never 로 가는 링크 폴더

        S = "ws/demo/series/"                                   # 중첩 단위
        self.add(S + "youtube.json", "{}")
        self.add(S + "out/s.mp4")
        self.add(S + "ep1/sections.json", "{}")
        self.add(S + "ep1/out/e.mp4")

        self.add("ws/demo/vidC/cut.json", "{}")                 # 최근 단위
        self.add("ws/demo/vidC/out/c.mp4", mtime=FAKE_NOW - 1 * DAY)

        self.add("ws/demo/fam/build.py", "print(1)")            # 장 빌드 폴더가 최근 → 자식도 보호
        self.add("ws/demo/fam/scripts/01.json", "{}", mtime=FAKE_NOW - 2 * DAY)
        self.add("ws/demo/fam/sub/sections.json", "{}")
        self.add("ws/demo/fam/sub/out/x.mp4")

        self.add("ws/demo/shelf/youtube.json", "{}", mtime=FAKE_NOW - 2 * DAY)  # 그냥 묶음 폴더가 최근
        self.add("ws/demo/shelf/out/own.mp4")                   # → 자기 것만 보호
        self.add("ws/demo/shelf/v1/sections.json", "{}")        # → 자식은 대상
        self.add("ws/demo/shelf/v1/out/v.mp4")

        self.add("ws/demo/pack/youtube.json", "{}")             # 안쪽 단위가 최근 → 부모도 보호
        self.add("ws/demo/pack/out/p.mp4")
        self.add("ws/demo/pack/new/sections.json", "{}")
        self.add("ws/demo/pack/new/out/n2.mp4", mtime=FAKE_NOW - 1 * DAY)

        self.add("ws/demo/empty/narration.json", "[]")          # 미디어 없음

        self.add("ws/private/vidN/sections.json", "{}")         # never 안 → 찾지도 않음
        self.add("ws/private/vidN/out/n.mp4")

        self.add("ws/tools/build.py", "print(1)")               # scripts/ 없는 build.py → 단위 아님
        self.add("ws/tools/out/t.mp4")

        self.add("ws/demo/broken/sections.json", "{}")          # 깨진 git(.git 파일이 없는 곳을 가리킴)
        self.add("ws/demo/broken/out/b.mp4")
        write(self.p("ws/demo/broken/.git"), "gitdir: /nonexistent/vidstore-test\n")

        P = "proj/demo/chapters/"                               # git 저장소 안 장 빌드 폴더
        os.makedirs(self.proj)
        self.git("init", "-q")
        self.add("proj/.gitignore", "out/\nnarration/\ncapture/\n")
        self.add(P + "build.py", "print('build')")
        self.add(P + "scripts/01.json", "{}")
        self.add(P + "out/tracked.mp4")                         # 커밋됨 → 남음
        self.add(P + "out/staged.mp4")                          # 스테이징만 → 남음
        self.add(P + "out/new.mp4")                             # 추적 안 함 → 옮김
        self.add(P + "narration/ch01/narration.json", "[]")     # narration/ 안 표지 → 흡수
        self.add(P + "narration/ch01/scene.wav")
        self.add(P + "capture/site/img/a.png")                  # capture* 안 그림 → 옮김
        self.git("add", ".gitignore", "demo/chapters/build.py", "demo/chapters/scripts/01.json")
        self.git("add", "-f", "demo/chapters/out/tracked.mp4")
        self.git("commit", "-q", "-m", "init")
        self.git("add", "-f", "demo/chapters/out/staged.mp4")
        return self

    MOVED = {
        "demo__vidA": ["rec/clip.webm", "rec/shot.png", "out/final.mp4", "out/thumb.jpg", "frames/f001.png",
                       "narration/scene-01.wav", "assets/bgm.mp3", "out/" + NFD("한글 영상.mp4")],
        "demo__series": ["out/s.mp4"],
        "demo__series__ep1": ["out/e.mp4"],
        "proj__demo__chapters": ["out/new.mp4", "narration/ch01/scene.wav", "capture/site/img/a.png"],
        "demo__shelf__v1": ["out/v.mp4"],
    }
    UNIT_DIR = {"demo__vidA": "ws/demo/vidA/", "demo__series": "ws/demo/series/",
                "demo__series__ep1": "ws/demo/series/ep1/", "proj__demo__chapters": "proj/demo/chapters/",
                "demo__shelf__v1": "ws/demo/shelf/v1/"}
    KEPT = ["ws/demo/vidA/sections.json", "ws/demo/vidA/notes.md", "ws/demo/vidA/record.mjs",
            "ws/demo/vidA/out/final.srt", "ws/demo/vidA/narration/narration.json", "ws/demo/vidA/assets/bg.jpg",
            "ws/demo/vidA/logo.png", "ws/demo/vidA/" + NFD("화면 기록 2026-11-01 오전 10.00.00.mov"),
            "ws/demo/vidA/rec/Screen Recording 2026-11-01 at 10.00.00.mov",
            "ws/demo/vidA/node_modules/pkg/x.mp4", "ws/demo/vidA/.cache/y.mp4", "Downloads/stuff.mp4",
            "ws/demo/vidC/out/c.mp4", "ws/demo/fam/sub/out/x.mp4", "ws/private/vidN/out/n.mp4",
            "ws/tools/out/t.mp4", "ws/demo/broken/out/b.mp4", "ws/demo/shelf/out/own.mp4",
            "ws/demo/pack/out/p.mp4", "ws/demo/pack/new/out/n2.mp4",
            "proj/demo/chapters/out/tracked.mp4", "proj/demo/chapters/out/staged.mp4",
            "proj/demo/chapters/build.py", "proj/demo/chapters/narration/ch01/narration.json"]

    def moved_paths(self):
        for unit, rels in self.MOVED.items():
            for rel in rels:
                yield unit, rel, self.UNIT_DIR[unit] + rel

    def snapshot(self):
        snap = {}
        for base in ("ws", "proj", "Downloads"):
            for dp, dns, fns in os.walk(self.p(base)):
                for n in dns + fns:
                    full = os.path.join(dp, n)
                    st = os.lstat(full)
                    snap[os.path.relpath(full, self.tmp)] = (st.st_size, st.st_mtime_ns, st.st_mode)
        return snap


@unittest.skipUnless(REAL_RCLONE and shutil.which("git"), "rclone 과 git 이 있어야 함")
class VidstoreTest(unittest.TestCase):
    def setUp(self):
        self.fx = Fixture().build()
        self.fx.config()

    def tearDown(self):
        self.fx.cleanup()

    def unit_map(self, rep):
        return dict((u["name"], u) for u in rep["units"])

    # ------------------------------------------------------------ 이름 규칙
    def test_naming_rule(self):
        R = vidstore.Root
        self.assertEqual(vidstore.unit_name(R("/x/workspace", ""), ["my-app", "demo", "product", "intro-ko"]),
                         "my-app__demo__product__intro-ko")
        self.assertEqual(vidstore.unit_name(R("/x/docs-site", "docs-site"), ["demo", "chapters"]),
                         "docs-site__demo__chapters")
        self.assertEqual(vidstore.unit_name(R("/x/lab", "lab"), []), "lab")
        n = vidstore.unit_name(R("/x/a", ""), [NFD("과제"), "MES"])
        self.assertEqual(n, "과제__MES")
        self.assertEqual(n, unicodedata.normalize("NFC", n))
        cfg = vidstore.Config(self.fx.conf)
        self.assertEqual(cfg.remote_dir("demo__vidA"), "vidtest:" + self.fx.remote_root + "/영상 원본/demo__vidA")

    # ------------------------------------------------------------ scan (읽기만)
    def test_scan_units_reasons_and_read_only(self):
        before = self.fx.snapshot()
        rep = self.fx.scan_json("--files")
        self.assertEqual(before, self.fx.snapshot(), "scan 이 파일을 바꿈")
        self.assertFalse(os.path.exists(self.fx.state), "scan 이 상태 폴더를 만듦")
        self.assertFalse(os.path.exists(self.fx.calls), "scan 이 rclone 을 부름")
        units = self.unit_map(rep)
        self.assertEqual(set(units), {"demo__vidA", "demo__series", "demo__series__ep1", "demo__vidC", "demo__fam",
                                      "demo__fam__sub", "demo__empty", "demo__broken", "proj__demo__chapters",
                                      "demo__shelf", "demo__shelf__v1", "demo__pack", "demo__pack__new"})
        self.assertEqual(units["demo__vidC"]["reason"], "recent")
        self.assertEqual(units["demo__fam__sub"]["reason"], "recent")      # 장 빌드 부모가 최근
        self.assertEqual(units["demo__shelf"]["reason"], "recent")         # 자기 파일이 최근
        self.assertEqual(units["demo__shelf__v1"]["status"], "eligible")   # 묶음 부모는 자식을 막지 않음
        self.assertEqual(units["demo__pack"]["reason"], "recent")          # 안쪽 단위가 최근
        self.assertEqual(units["demo__pack__new"]["reason"], "recent")
        self.assertEqual(units["demo__fam"]["reason"], "none")
        self.assertEqual(units["demo__empty"]["reason"], "none")
        self.assertEqual(units["demo__broken"]["reason"], "git")           # git 상태 모름 → 안 건드림
        for name, rels in Fixture.MOVED.items():
            self.assertEqual(units[name]["status"], "eligible", name)
            got = set(unicodedata.normalize("NFC", f["path"]) for f in units[name]["files"])
            self.assertEqual(got, set(unicodedata.normalize("NFC", r) for r in rels), name)
        excl = dict((unicodedata.normalize("NFC", e["path"]), e["reason"]) for e in units["demo__vidA"]["excluded_files"])
        self.assertEqual(excl["화면 기록 2026-11-01 오전 10.00.00.mov"], "screen-recording")
        self.assertEqual(excl["rec/Screen Recording 2026-11-01 at 10.00.00.mov"], "screen-recording")
        self.assertEqual(excl["out/link.mp4"], "symlink")
        pexcl = dict((e["path"], e["reason"]) for e in units["proj__demo__chapters"]["excluded_files"])
        self.assertEqual(pexcl, {"out/tracked.mp4": "git", "out/staged.mp4": "git"})
        s = rep["summary"]
        self.assertEqual(s["eligible_units"], 5)
        self.assertEqual(s["skipped_by_reason"], {"recent": 5, "none": 2, "git": 1})
        self.assertEqual(len(s["top10_by_media_bytes"]), min(10, len(units)))

    # ------------------------------------------------------------ clean 끝까지
    def test_clean_uploads_verifies_deletes_and_keeps_the_rest(self):
        p = self.fx.run("clean")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("디스크 남은 공간", p.stdout)
        self.assertIn("지운 크기 합", p.stdout)
        for unit, rel, local in self.fx.moved_paths():
            self.assertFalse(os.path.lexists(self.fx.p(local)), "안 지워짐: " + local)
            r = self.fx.remote(unit, rel)
            self.assertTrue(os.path.exists(r), "원격에 없음: " + r)
            self.assertEqual(md5(r), self.fx.orig[local], local)
        for rel in Fixture.KEPT:
            self.assertTrue(os.path.lexists(self.fx.p(rel)), "남아야 함: " + rel)
            if rel in self.fx.orig:
                self.assertEqual(md5(self.fx.p(rel)), self.fx.orig[rel], rel)
        self.assertTrue(os.path.islink(self.fx.p("ws/demo/vidA/out/link.mp4")))
        # 중첩 단위: ep1 의 것은 ep1 폴더로, 부모 폴더 밑으로 가지 않음
        self.assertFalse(os.path.exists(self.fx.remote("demo__series", "ep1/out/e.mp4")))
        # 추적 · 최근 · never 는 원격에도 없음
        for unit, rel in [("proj__demo__chapters", "out/tracked.mp4"), ("proj__demo__chapters", "out/staged.mp4"),
                          ("demo__vidC", "out/c.mp4"), ("demo__fam__sub", "out/x.mp4")]:
            self.assertFalse(os.path.exists(self.fx.remote(unit, rel)), unit + "/" + rel)
        self.assertEqual(sorted(os.listdir(os.path.join(self.fx.remote_root, "영상 원본"))), sorted(Fixture.MOVED))
        # drive.json
        dj = load(self.fx.p("ws/demo/vidA/drive.json"))
        self.assertEqual(dj["tool"], "video-cleanup")
        self.assertEqual(dj["unit"], "demo__vidA")
        self.assertEqual(dj["remote"], "vidtest:" + self.fx.remote_root + "/영상 원본/demo__vidA")
        self.assertIn("folder_url", dj)
        files = dict((unicodedata.normalize("NFC", e["path"]), e) for e in dj["files"])
        for rel in Fixture.MOVED["demo__vidA"]:
            e = files[unicodedata.normalize("NFC", rel)]
            self.assertEqual(e["md5"], self.fx.orig["ws/demo/vidA/" + rel])
            self.assertEqual(e["size"], len(blob("ws/demo/vidA/" + rel, 64 * 1024 if rel == "out/final.mp4" else 2048)))
            self.assertTrue(e["deleted_at"])
        self.assertEqual(len(dj["runs"]), 1)
        # 로그
        logs = os.listdir(os.path.join(self.fx.state, "log"))
        self.assertEqual(len(logs), 1)
        with open(os.path.join(self.fx.state, "log", logs[0]), encoding="utf-8") as f:
            text = f.read()
        self.assertIn("지움", text)
        self.assertIn("out/final.mp4", text)
        # 다시 돌리면 지울 것이 없다
        p2 = self.fx.run("clean")
        self.assertEqual(p2.returncode, 0, p2.stdout + p2.stderr)
        self.assertIn("지운 크기 합: 0 B", p2.stdout)

    def test_dry_run_changes_nothing(self):
        before = self.fx.snapshot()
        p = self.fx.run("clean", "--dry-run")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("미리 보기", p.stdout)
        self.assertEqual(before, self.fx.snapshot())
        self.assertFalse(os.path.exists(self.fx.remote_root))

    def test_limit_units_and_unit_filter(self):
        p = self.fx.run("clean", "--limit-units", "1")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(os.listdir(os.path.join(self.fx.remote_root, "영상 원본")), ["demo__vidA"])  # 가장 큰 단위
        self.assertTrue(os.path.exists(self.fx.p("ws/demo/series/out/s.mp4")))
        p = self.fx.run("clean", "--unit", "demo__series__ep1")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertFalse(os.path.exists(self.fx.p("ws/demo/series/ep1/out/e.mp4")))
        self.assertTrue(os.path.exists(self.fx.p("ws/demo/series/out/s.mp4")))

    # ------------------------------------------------------------ 확인 실패
    def test_remote_corrupted_after_upload_is_not_deleted(self):
        self.fx.mode, self.fx.target = "corrupt", "out/final.mp4"
        p = self.fx.run("clean", "--unit", "demo__vidA")
        self.assertEqual(p.returncode, 4, p.stdout + p.stderr)
        self.assertIn("out/final.mp4", p.stdout)
        self.assertEqual(md5(self.fx.p("ws/demo/vidA/out/final.mp4")), self.fx.orig["ws/demo/vidA/out/final.mp4"])
        self.assertFalse(os.path.exists(self.fx.p("ws/demo/vidA/out/thumb.jpg")))   # 나머지는 확인돼 지움
        dj = load(self.fx.p("ws/demo/vidA/drive.json"))
        self.assertNotIn("out/final.mp4", [e["path"] for e in dj["files"]])

    def test_check_lies_but_md5_compare_still_blocks(self):
        self.fx.mode, self.fx.target = "check-lies", "out/final.mp4"
        p = self.fx.run("clean", "--unit", "demo__vidA")
        self.assertEqual(p.returncode, 4, p.stdout + p.stderr)
        self.assertIn("MD5", p.stdout)
        self.assertTrue(os.path.exists(self.fx.p("ws/demo/vidA/out/final.mp4")))

    def test_check_mismatch_blocks_even_if_listing_matches(self):
        self.fx.mode, self.fx.target = "check-fails", "out/final.mp4"
        p = self.fx.run("clean", "--unit", "demo__vidA")
        self.assertEqual(p.returncode, 4, p.stdout + p.stderr)
        self.assertIn("rclone check", p.stdout)
        self.assertTrue(os.path.exists(self.fx.p("ws/demo/vidA/out/final.mp4")))
        self.assertFalse(os.path.exists(self.fx.p("ws/demo/vidA/out/thumb.jpg")))

    def test_unreachable_remote_deletes_nothing(self):
        self.fx.config(remote="nosuchremote:")
        before = self.fx.snapshot()
        p = self.fx.run("clean")
        self.assertEqual(p.returncode, 4, p.stdout + p.stderr)
        after = self.fx.snapshot()
        self.assertEqual(set(before), set(after))
        for _, _, local in self.fx.moved_paths():
            self.assertEqual(md5(self.fx.p(local)), self.fx.orig[local])

    def test_local_change_after_verify_is_not_deleted(self):
        self.fx.mode, self.fx.target = "touch-local", "out/thumb.jpg"
        p = self.fx.run("clean", "--unit", "demo__vidA")
        self.assertEqual(p.returncode, 4, p.stdout + p.stderr)
        self.assertIn("changed", p.stdout)
        self.assertTrue(read_bytes(self.fx.p("ws/demo/vidA/out/thumb.jpg")).endswith(b"more"))
        self.assertFalse(os.path.exists(self.fx.p("ws/demo/vidA/out/final.mp4")))

    def test_ctime_counts_as_recent_change(self):
        # 진짜 시계. mtime 을 30일 전으로 돌려도(예: 드라이브에서 되받은 파일) ctime 은 지금 → 최근
        self.fx.config(test_mode=False)
        old = REAL_NOW - 30 * DAY
        for rel in self.fx.orig:
            os.utime(self.fx.p(rel), (old, old))
        rep = self.fx.scan_json()
        self.assertEqual(rep["summary"]["eligible_units"], 0)
        self.assertEqual(self.unit_map(rep)["demo__vidA"]["reason"], "recent")

    # ------------------------------------------------------------ pull · where
    def test_pull_only_then_all_and_where(self):
        self.assertEqual(self.fx.run("clean").returncode, 0)
        p = self.fx.run("pull", "demo__vidA", "--only", "narration")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        A = "ws/demo/vidA/"
        self.assertEqual(md5(self.fx.p(A + "narration/scene-01.wav")), self.fx.orig[A + "narration/scene-01.wav"])
        self.assertFalse(os.path.exists(self.fx.p(A + "out/final.mp4")))
        p = self.fx.run("pull", self.fx.p(A + "out"))           # 경로로 지정(단위 안 하위 폴더)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        for rel in Fixture.MOVED["demo__vidA"]:
            self.assertEqual(md5(self.fx.p(A + rel)), self.fx.orig[A + rel], rel)
        dj = load(self.fx.p(A + "drive.json"))
        self.assertTrue(dj.get("last_pull"))
        # 되받은 단위는 다시 편집 중으로 보고 clean 에서 빠진다
        units = self.unit_map(self.fx.scan_json())
        self.assertEqual(units["demo__vidA"]["reason"], "recent")
        # where: 이름 · 경로 모두
        w = self.fx.run("where", "demo__vidA", "--json")
        self.assertEqual(w.returncode, 0, w.stderr)
        info = json.loads(w.stdout)
        self.assertEqual(info["remote"], "vidtest:" + self.fx.remote_root + "/영상 원본/demo__vidA")
        w2 = self.fx.run("where", self.fx.p("proj/demo/chapters/narration/ch01"), "--json")
        self.assertEqual(json.loads(w2.stdout)["unit"], "proj__demo__chapters")
        # pull 은 이미 있는 파일을 덮지 않는다
        write(self.fx.p(A + "out/final.mp4"), b"local edit")
        os.remove(self.fx.p(A + "out/thumb.jpg"))
        self.fx.run("pull", "demo__vidA")
        self.assertEqual(read_bytes(self.fx.p(A + "out/final.mp4")), b"local edit")
        self.assertTrue(os.path.exists(self.fx.p(A + "out/thumb.jpg")))

    def test_media_av_only_leaves_images(self):
        p = self.fx.run("clean", "--unit", "demo__vidA", "--media", "av")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        A = "ws/demo/vidA/"
        for rel in Fixture.MOVED["demo__vidA"]:
            is_img = rel.endswith((".png", ".jpg"))
            self.assertEqual(os.path.exists(self.fx.p(A + rel)), is_img, rel)
        p = self.fx.run("clean", "--unit", "demo__vidA", "--media", "image")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        for rel in Fixture.MOVED["demo__vidA"]:
            self.assertFalse(os.path.exists(self.fx.p(A + rel)), rel)
        self.assertEqual(len(load(self.fx.p(A + "drive.json"))["files"]), len(Fixture.MOVED["demo__vidA"]))

    def test_folder_id_comes_from_parent_listing(self):
        # 드라이브처럼 ID 를 주는 원격을 흉내 낼 수 없어 함수만 본다: 부모 목록에서 이름으로 찾는다
        cfg = vidstore.Config(self.fx.conf)
        calls = []

        def fake(c, args, timeout=None):
            calls.append(args)
            return 0, json.dumps([{"Name": "다른", "ID": "x"}, {"Name": NFD("demo__한글"), "ID": "ABC"}]), ""
        orig = vidstore.rclone
        vidstore.rclone = fake
        try:
            self.assertEqual(vidstore.folder_id(cfg, "myvideo:영상 원본/demo__한글"), "ABC")
            self.assertEqual(calls[-1], ["lsjson", "--dirs-only", "myvideo:영상 원본"])
            self.assertIsNone(vidstore.folder_id(cfg, "myvideo:영상 원본/없음"))
        finally:
            vidstore.rclone = orig

    def test_rerun_merges_drive_json(self):
        self.assertEqual(self.fx.run("clean", "--unit", "demo__vidA").returncode, 0)
        self.fx.add("ws/demo/vidA/out/extra.mp4")
        p = self.fx.run("clean", "--unit", "demo__vidA")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        dj = load(self.fx.p("ws/demo/vidA/drive.json"))
        paths = set(unicodedata.normalize("NFC", e["path"]) for e in dj["files"])
        self.assertIn("out/extra.mp4", paths)
        self.assertIn("out/final.mp4", paths)
        self.assertEqual(len(dj["runs"]), 2)
        self.assertFalse(os.path.exists(self.fx.p("ws/demo/vidA/out/extra.mp4")))

    # ------------------------------------------------------------ 안전장치
    def test_lock_blocks_second_run(self):
        os.makedirs(self.fx.state)
        fd = os.open(os.path.join(self.fx.state, "lock"), os.O_RDWR | os.O_CREAT)
        fcntl.flock(fd, fcntl.LOCK_EX)
        try:
            p = self.fx.run("clean")
            self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)
        for _, _, local in self.fx.moved_paths():
            self.assertTrue(os.path.exists(self.fx.p(local)))

    def test_older_below_minimum_is_refused(self):
        p = self.fx.run("clean", "--older", "0")
        self.assertEqual(p.returncode, 2)
        self.assertFalse(os.path.exists(self.fx.remote_root))

    def test_name_collision_skips_both(self):
        self.fx.add("ws/proj/demo/chapters/build.py", "print(2)")
        self.fx.add("ws/proj/demo/chapters/scripts/a.json", "{}")
        self.fx.add("ws/proj/demo/chapters/out/z.mp4")
        units = [u for u in self.fx.scan_json()["units"] if u["name"] == "proj__demo__chapters"]
        self.assertEqual(len(units), 2)
        self.assertTrue(all(u["reason"] == "collision" for u in units))
        self.assertEqual(self.fx.run("clean").returncode, 0)
        self.assertTrue(os.path.exists(self.fx.p("ws/proj/demo/chapters/out/z.mp4")))
        self.assertTrue(os.path.exists(self.fx.p("proj/demo/chapters/out/new.mp4")))

    def test_foreign_or_moved_drive_json_is_skipped(self):
        write(self.fx.p("ws/demo/series/drive.json"), '{"something": "else"}')
        self.assertEqual(self.fx.run("clean", "--unit", "demo__vidA").returncode, 0)
        dj_path = self.fx.p("ws/demo/vidA/drive.json")
        dj = load(dj_path)
        dj["remote"] = "vidtest:/elsewhere/영상 원본/old-name"
        with open(dj_path, "w", encoding="utf-8") as f:
            json.dump(dj, f, ensure_ascii=False)
        self.fx.add("ws/demo/vidA/out/extra.mp4")
        units = self.unit_map(self.fx.scan_json())
        self.assertEqual(units["demo__series"]["reason"], "drive-json")
        self.assertEqual(units["demo__vidA"]["reason"], "moved")
        self.fx.run("clean")
        self.assertTrue(os.path.exists(self.fx.p("ws/demo/series/out/s.mp4")))
        self.assertTrue(os.path.exists(self.fx.p("ws/demo/vidA/out/extra.mp4")))

    def test_root_inside_never_finds_nothing(self):
        self.fx.config(never=[self.fx.ws, self.fx.proj])
        rep = self.fx.scan_json()
        self.assertEqual(rep["summary"]["units"], 0)

    def test_test_clock_ignored_without_test_mode(self):
        self.fx.config(test_mode=False)
        rep = self.fx.scan_json()           # VIDSTORE_TEST_NOW 가 있어도 진짜 시계 → 모두 최근
        self.assertEqual(rep["summary"]["eligible_units"], 0)
        p = self.fx.run("clean")
        self.assertEqual(p.returncode, 0)
        for _, _, local in self.fx.moved_paths():
            self.assertTrue(os.path.exists(self.fx.p(local)))

    def test_example_config_is_safe_shape(self):
        cfg = load(os.path.join(HERE, "config.example.json"))
        self.assertNotIn("test_mode", cfg)
        self.assertEqual(cfg["remote"], "<YOUR_DRIVE_REMOTE>:")
        self.assertEqual(cfg["top_folder"], "영상 원본")
        self.assertGreaterEqual(cfg["older_days"], 7)
        for n in ["~/Downloads", "~/Movies", "~/Desktop", "~/Documents", "~/Library", "~/.claude", "/private/tmp"]:
            self.assertIn(n, cfg["never"])
        self.assertIn("화면 기록", cfg["never_name_prefixes"])

    def test_placeholder_config_refused(self):
        # 자리표시를 채우지 않은 설정(복사만 한 config.example.json)으로는 아무것도 하지 않는다
        p = subprocess.run([sys.executable, SCRIPT, "--config", os.path.join(HERE, "config.example.json"), "scan"],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=60)
        self.assertEqual(p.returncode, 2)
        self.assertIn("자리표시", p.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
