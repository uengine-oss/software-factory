"""(2026-12-30 review-results-visible) 검수 결과물 — 실제 기록에서 뽑은 꼴(fixtures/results/*.md · 주소와 글은 지어낸 것)의 읽기 · 시트 칸 · 검수 요청 관문."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import helpers  # noqa: F401 — 경로를 잡는다
from changeboard import journal, links, people, results, sheet, textutil

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(HERE, "fixtures", "results")
TOOL = os.path.join(os.path.dirname(os.path.dirname(HERE)), "tools", "results.py")


def fx(name):
    with open(os.path.join(FIX, name + ".md"), encoding="utf-8") as f:
        return f.read()


def brief(r, old=False):
    return [(i["kind"], i["src"], i["name"]) for i in r["items"] if bool(i.get("old")) == old]


class ReadTest(unittest.TestCase):
    def test_rework_splits_new_from_old_and_tells_what_changed(self):
        r = results.find(fx("rework"))
        self.assertEqual(brief(r), [("image", "drive", "윤곽 비교"), ("image", "drive", "색 비교"), ("video", "drive", "데모"), ("video", "drive", "구현 설명")])
        self.assertEqual(brief(r, True), [("video", "drive", "데모"), ("video", "drive", "구현 설명"), ("image", "drive", "경계 전후"), ("image", "drive", "모양")])
        self.assertEqual(r["fixed"], ["테두리 — 사진에서 딴 선까지 온전히 그린다. 돌릴 때 보이던 틈은 가장자리를 넓혀 줄였다", "깜빡임"])
        self.assertNotIn("notAResultLink0000000000000001", json.dumps(r), "다른 절의 링크는 결과물이 아니다")

    def test_shapes_people_write(self):
        self.assertEqual(brief(results.find(fx("drive-videos"))), [("video", "drive", "데모"), ("video", "drive", "구현 설명")])
        yt = results.find(fx("youtube"))
        self.assertEqual((brief(yt), brief(yt, True)), ([("video", "yt", "데모"), ("video", "yt", "구현 설명")], [("video", "yt", "데모")]))
        self.assertEqual(brief(results.find(fx("document"))), [
            ("video", "drive", "데모"), ("doc", "drive", "튜토리얼 · PDF 11쪽"), ("doc", "report", "연구 보고서"), ("doc", "spreadsheets", "비교표"), ("folder", "folder", "원본 폴더")])
        self.assertEqual(brief(results.find(fx("report"), {"20261229-voice.md"})), [("doc", "report", "조사 보고서")], "폴더에 없는 보고서는 세지 않는다")
        self.assertEqual((brief(results.find(fx("old-only"))), len(brief(results.find(fx("old-only")), True))), ([], 1))
        self.assertEqual(results.find(fx("nothing")), {"items": [], "fixed": [], "none": ""}, "울타리 안 · 다른 절 · 자리 글은 읽지 않는다")
        self.assertEqual(results.find(None), {"items": [], "fixed": [], "none": ""})

    def test_file_ending_and_nearest_word_decide_the_kind(self):
        d = "https://drive.google.com/file/d/%s/view"
        text = "## 결과물\n- 데모 사진: %s · 결과.pdf %s · 자료: %s\n| 이름 | 링크 |\n| 구현 설명 | %s |\n" % tuple(d % (c * 30) for c in "abcd")
        self.assertEqual([(i["kind"], i["name"]) for i in results.find(text)["items"]], [("image", "데모 사진"), ("doc", "결과.pdf"), ("image", "자료"), ("video", "구현 설명")])

    def test_names_from_sentences(self):
        u = "https://youtu.be/nameVideo%02d"
        for i, (line, want) in enumerate([("- 두 편: 데모 " + u, "데모"), ("- 데모: <" + u + ">", "데모"), ("- 데모: 메일함이 바뀐다 " + u, "데모: 메일함이 바뀐다"),
                                          ("- 3 문서: 늘 지킬 것 " + u, "3 문서: 늘 지킬 것"), ("- 앞 화면을 다시 찍었다. 데모 " + u, "데모")]):
            self.assertEqual(results.find("## 영상\n" + line % i)["items"][0]["name"], want, line)

    def test_only_a_label_marks_an_old_version(self):
        a, b = ("https://drive.google.com/file/d/%s/view" % (c * 30) for c in "ab")
        for line, want in (("- 사진 · 지난 회차와 견준 윤곽: %s · 예전 화면과 나란히: %s", [0, 0]), ("- 데모: %s · 이전 버전: %s", [0, 1]), ("- 데모: %s . 다시 찍었다. 이전 버전: %s", [0, 1]),
                           ("- 이전 버전: 데모 %s · 구현 설명 %s", [1, 1]), ("- 옛판 · 데모 3판: %s · 설명: %s", [1, 1]), ("- 예전 두 편: 데모 %s · 설명 %s", [1, 1]), ("- 이전 버전 구현 설명: %s · %s", [1, 1]),
                           ("- 지난 회차 비교 사진: %s · 사진: %s", [0, 0])):
            r = {i["id"]: int(bool(i.get("old"))) for i in results.find("## 영상\n" + line % (a, b))["items"]}
            self.assertEqual([r["a" * 30], r["b" * 30]], want, line)
        self.assertNotIn("old", results.find("## 영상\n### 경계 — 첫 회차에서 고친 것\n- 사진: %s\n" % a)["items"][0])
        self.assertTrue(results.find("## 영상\n### 이전 버전 — 걷어 낸 화면을 보여 줌\n- 데모: %s\n" % a)["items"][0]["old"])

    def test_agreed_line_head_beats_nearby_words(self):
        d = "https://drive.google.com/file/d/%s/view"
        r = results.find("## 결과물\n- 사진 · 데모 화면: %s · 설명 그림: %s · 데모: %s\n- 문서 · 영상 대본: %s\n" % tuple(d % (c * 30) for c in "abcd"))
        self.assertEqual([i["kind"] for i in r["items"]], ["image", "image", "video", "doc"])

    def test_newest_rework_heading_comes_first_and_current_wins_over_old(self):
        a, b = "https://youtu.be/firstVideo1", "https://youtu.be/againVideo2"
        r = results.find("## 영상\n- 데모: %s\n## 영상(피드백)\n### 재작업 — 단추\n- 데모: %s\n- 이전 버전: %s\n" % (a, b, a))
        self.assertEqual([i["id"] for i in results.current(r)], ["againVideo2", "firstVideo1"], "새로 만든 것이 대표가 되게 앞에 온다")
        self.assertEqual(r["fixed"], ["단추"])

    def test_reasons(self):
        with open(os.path.join(HERE, "fixtures", "results-reasons.json"), encoding="utf-8") as f:
            for line, want in json.load(f).items():
                self.assertEqual(results.find("## 영상\n\n%s\n" % line)["none"], want, line)

    def test_headings_in_any_order(self):
        self.assertEqual(results.find("### 결과\n### 재작업\n- 고친 것 · 가\n# 기록\n## 영상\n- 데모: https://youtu.be/firstVideo1\n")["items"][0]["name"], "데모")

    def test_secrets_are_masked(self):
        self.assertNotIn("1234", results.find("## 결과물\n- 사진 · 담당자에게서 받은 화면 고치기 010-1234-5678: https://drive.google.com/file/d/%s/view" % ("a" * 30))["items"][0]["name"])
        r = results.find("## 결과물\n- 고친 것 · me@example.com 에게 보내던 것을 막음\n- 결과물 없음 · 010-1234-5678 로 확인\n### 재작업 — 010-9999-5678 님 요청\n")
        self.assertNotRegex(json.dumps(r, ensure_ascii=False), r"@example|5678")


class CardTest(unittest.TestCase):
    def card(self, text, prop=None, **kw):
        docs = {"record.md": text, "proposal.md": prop or ""}
        vids = textutil.find_videos(text, prop)
        return dict({"key": "r/x", "videos": vids, "results": results.card(docs, vids)}, **kw)

    def test_youtube_outside_the_sections_is_still_shown(self):
        c = self.card("## 한 일\n- 시연 https://youtu.be/elsewhere01\n## 결과물\n- 사진 · 앞뒤: https://drive.google.com/file/d/picNow000000000000000001/view\n- 이전 버전: https://drive.google.com/file/d/picOld000000000000000001/view\n")
        self.assertEqual([(i["id"], bool(i.get("old"))) for i in c["results"]["items"]], [("picNow000000000000000001", False), ("elsewhere01", False), ("picOld000000000000000001", True)])

    def test_one_broken_record_does_not_stop_the_round(self):
        said = []
        with mock.patch.object(results, "find", side_effect=RuntimeError("깨짐")):
            self.assertIsNone(results.card({"record.md": "x"}, [], said.append))
            self.assertEqual(people.facts_from_docs({"record.md": "https://youtu.be/stillHere01"})["videosNow"], 1)
        self.assertIn("결과물 읽기 실패", said[0])
        c = {"key": "r/x", "videos": [{"id": "a"}], "results": None}
        self.assertEqual((results.cell(c), len(results.videos(c))), ("", 1))

    def test_cell_reads_back_and_columns_only_grow_at_the_end(self):
        c = self.card(fx("rework"))
        first, body = results.cell(c).split("\n")
        self.assertEqual(first, "영상 2 · 사진 2 · 이전 버전 4")
        self.assertEqual(json.loads(body), dict(c["results"], key="r/x"))
        self.assertEqual(results.cell({"key": "r/x"}), "", "읽지 않은 카드는 「없음」이라 하지 않는다")
        self.assertEqual(results.cell(self.card("## 결과물\n")).split("\n")[0], "결과물 없음")
        self.assertEqual(sheet.HEADERS[sheet.TAB_CHANGES][-2:], [results.COL, journal.COL])

    def test_dashboard_reads_the_same_columns(self):
        """화면은 자기 목록(COLS)에 이름이 있는 열만 읽는다 — 수집기가 열을 더하고 화면이 빠뜨리면 아무것도 안 보인다."""
        with open(os.path.join(HERE, "..", "..", "dashboard", "app.js"), encoding="utf-8") as f:
            body = re.search(r"const COLS = \[(.*?)\n  const ", f.read(), re.S).group(1)
        self.assertEqual(re.findall(r"'([^']*)'", re.sub(r"//.*", "", body)), sheet.HEADERS[sheet.TAB_CHANGES])

    def test_drive_videos_count_as_videos(self):
        c = self.card(fx("drive-videos"))
        self.assertEqual((c["videos"], len(results.videos(c))), ([], 2))
        self.assertEqual(textutil.video_state_text(results.videos(c), {"state": "요청됨", "at": "x"}), "있음 · 2편")
        self.assertEqual(len(results.videos({"key": "r/x", "videos": [{"id": "a"}]})), 1, "옛 스냅숏")
        f = people.facts_from_docs({"record.md": fx("rework")})
        self.assertEqual((f["videosNow"], f["videosOld"]), (2, 2))

    def test_drive_links_stay_out_of_the_sales_tab(self):
        c = self.card(fx("drive-videos"), link={"issue": "IS-1", "customer": "CU-1", "opportunity": ""}, stage="종료")
        self.assertNotIn("vidGuardDemo", json.dumps(links.entries([c])))


class GateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="cb-results-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.cdir = os.path.join(self.tmp, "openspec", "changes", "x")
        os.makedirs(self.cdir)

    def write(self, text, name="record.md"):
        p = os.path.join(self.cdir, name)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)

    def gate(self):
        p = subprocess.run([sys.executable, TOOL, "check", self.cdir], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8")
        return p.returncode, p.stdout

    def git(self, *a):
        subprocess.run(["git", "-C", self.tmp, "-c", "user.name=t", "-c", "user.email=t@example.com", *a], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def test_passes_what_people_write_and_reasons(self):
        for name in ("rework", "drive-videos", "youtube", "document"):
            self.write(fx(name))
            self.assertEqual(self.gate()[0], 0, name)
        self.write("## 영상\n\n영상 없음 — 화면이 바뀌지 않는다.\n")
        rc, out = self.gate()
        self.assertEqual(rc, 0)
        self.assertIn("화면이 바뀌지 않는다", out)

    def test_refuses_and_shows_lines_to_paste(self):
        rc, out = self.gate()
        self.assertEqual(rc, 4, "record.md 가 없어도 까닭을 말한다")
        self.write(fx("old-only"))
        rc, out = self.gate()
        self.assertEqual(rc, 4)
        self.assertIn("모두 「이전 버전」", out)
        self.write(fx("nothing"))
        self.write("보고서", "research/20261229-voice.md")
        rc, out = self.gate()
        self.assertEqual(rc, 4)
        for s in ("## 결과물", "- 결과물 없음 · <까닭>", "「화면 견본」 절에 링크가 있습니다"):
            self.assertIn(s, out)
        line = re.search(r"- 문서 · 연구 보고서: `research/[^`]+`", out).group(0)
        self.write("## 결과물\n\n%s\n" % line)
        self.assertEqual(self.gate()[0], 0, "보인 줄을 그대로 적으면 지나간다")
        self.write("## 결과물\n\n%s\n" % re.search(r"(?m)^- 결과물 없음 .*$", out).group(0))
        self.assertEqual(self.gate()[0], 4, "자리 글을 그대로 두면 까닭이 아니다")

    def test_rework_without_anything_new_is_told_not_refused(self):
        first = "## 영상\n\n- 데모: https://youtu.be/firstVideo1\n\n## 검수 요청\n\n- 검수 요청 · 2026-12-30 08:15\n"
        self.git("init", "-q")
        self.write(first)
        self.git("add", ".")
        self.git("commit", "-qm", "검수 요청")
        self.assertNotIn("알림", self.gate()[1], "피드백이 없으면 알리지 않는다")
        self.write(first + "\n## 피드백\n\n- 2026-12-30T08:38:01+09:00 — 다시\n")
        rc, out = self.gate()
        self.assertEqual(rc, 0)
        self.assertIn("새로 만든 결과물이 없습니다", out)
        self.assertIn("무엇을 고쳤는지", out)
        self.write(first.replace("- 데모: https://youtu.be/firstVideo1", "- 고친 것 · 단추\n- 데모: https://youtu.be/againVideo2 · 이전 버전: https://youtu.be/firstVideo1") + "\n## 피드백\n\n- 2026-12-30T08:38:01+09:00 — 다시\n")
        self.assertNotIn("알림", self.gate()[1])

    def test_wrong_arguments(self):
        self.assertEqual(subprocess.run([sys.executable, TOOL, "check", self.cdir + "/none"], stderr=subprocess.DEVNULL).returncode, 2)


if __name__ == "__main__":
    unittest.main()
