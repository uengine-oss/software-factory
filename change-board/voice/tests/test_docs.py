"""change 문서 원천 읽기 — 절 찾기 · 열린/끝난 change · 찾기 · 끝난 것 · 조사."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from voicefront.board import Board
from voicefront.docs import ChangeDocs, find_sections, sections

VOICE = Path(__file__).resolve().parents[1]

MD = """# 설계

## 1. 구조

```mermaid
flowchart LR
# 이건 머리글이 아니다
  A --> B
```

### 1.1 부품 구조

| a | b |
|---|---|

## 2. 결정

- 하나
"""


def test_sections_skip_code_fences_and_nest():
    titles = [(s.level, s.title) for s in sections(MD)]
    assert titles == [(1, "설계"), (2, "1. 구조"), (3, "1.1 부품 구조"), (2, "2. 결정")]
    gu = next(s for s in sections(MD) if s.title == "1. 구조")
    body = MD[gu.start:gu.end]
    assert "flowchart LR" in body and "| a | b |" in body and "2. 결정" not in body


def test_find_sections_outer_only_and_ignores_spacing():
    hits = find_sections(MD, "구 조")  # 띄어쓰기 무시 · 「1.1 부품 구조」 는 「1. 구조」 안이라 바깥만
    assert [h.title for h in hits] == ["1. 구조"]
    assert [h.title for h in find_sections(MD, "결정")] == ["2. 결정"]
    assert find_sections(MD, "영상") == [] and find_sections(MD, "  ") == []


@pytest.fixture
def board(state, now, repos_file):
    return lambda *_: Board(state, now=now, repos_file=repos_file)


def test_repos_come_from_collector_loader(repos_file):
    """등록 저장소는 수집기 load_repos 그대로 — 꺼진 저장소 · 「auto」 자리는 거른다."""
    from voicefront.docs import load_repos

    assert sorted(load_repos(repos_file)) == ["board", "erp", "notes", "web"]


def test_change_doc_design_section_has_mermaid_and_table(state, now, board):
    r = board(state, now).change_doc("voice-front", "design", "구조")
    assert r["ok"] and r["key"] == "board/voice-front-phase1" and r["doc"] == "design"
    md = r["screen"]["md"]
    assert md.startswith("## 1. 구조") and "```mermaid" in md and "| 부품 | 하는 일 |" in md
    assert "## 2. 결정" not in md  # 그 절만
    assert "화면에 띄웠어요" in r["summary"] and "그림 코드는 읽지 않는다" in r["note"]
    assert "## 2. 결정" in r["toc"] and r["source"].endswith("voice-front-phase1/design.md")


def test_change_doc_unknown_section_gives_toc(state, now, board):
    r = board(state, now).change_doc("voice-front-phase1", "design", "보안")
    assert r["ok"] is False and "절이 없어요" in r["summary"]
    assert "## 3. 영상" in r["toc"] and "- ## 1. 구조" in r["screen"]["md"]


def test_change_doc_missing_doc_lists_available(state, now, board):
    r = board(state, now).change_doc("voice-front-phase1", "tasks")
    assert r["ok"] is False and r["available"] == ["proposal", "design", "record", "verify", "specs"]
    r = board(state, now).change_doc("voice-front-phase1", "readme")
    assert r["ok"] is False and "가운데 하나" in r["summary"]


def test_change_doc_reads_specs_folder(state, now, board):
    r = board(state, now).change_doc("voice-front-phase1", "specs", "맡겼어요")
    assert r["ok"] and r["screen"]["md"].startswith("### Requirement: 「맡겼어요」는 접수 번호가 있을 때만")
    assert "specs/voice-front/spec.md" in board(state, now).change_doc("voice-front-phase1", "specs")["screen"]["md"]


def test_change_doc_reads_archived_change_from_repo_main(state, now, board):
    r = board(state, now).change_doc("old-thing", "design", "결정")
    assert r["ok"] and "한 시간에 한 번 묶어서" in r["screen"]["md"]
    assert "archive/2026-12-01-old-thing" in r["source"]


def test_change_doc_without_repos_file_says_no_doc(state, now):
    r = Board(state, now=now).change_doc("voice-front-phase1", "design")
    assert r["ok"] is False and r["available"] == []


def test_archived_doc_falls_back_to_git_show(tmp_path):
    """끝난 change 폴더가 로컬 클론 작업 트리에 아직 없으면 origin/main 에서 읽는다(fetch 하지 않음)."""
    repo = tmp_path / "r"
    run = lambda *a: subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True)  # noqa: E731
    repo.mkdir()
    run("init", "-q", "-b", "main")
    d = repo / "openspec/changes/archive/2026-12-02-x"
    d.mkdir(parents=True)
    (d / "design.md").write_text("## 결정\n- 원격 main 에만 있는 글\n", encoding="utf-8")
    run("add", ".")
    run("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "x")
    run("update-ref", "refs/remotes/origin/main", "HEAD")
    run("rm", "-rq", "openspec")
    rf = tmp_path / "repos.json"
    rf.write_text(json.dumps({"repos": [{"short": "x", "paths": [str(repo)]}]}), encoding="utf-8")
    text, src = ChangeDocs(rf).read({"key": "x/x", "name": "x", "repoShort": "x",
                                     "archivePath": "openspec/changes/archive/2026-12-02-x"}, "design")
    assert "원격 main 에만 있는 글" in text and src.startswith("git origin/main:")


def test_change_detail_reads_record_and_verify(state, now, board):
    r = board(state, now).change_detail("voice-front-phase1")
    assert r["verify"] == "판정: 통과" and "검증 통과" in r["summary"]
    assert "단위 시험 통과" in r["record_recent"]
    assert r["docs"] == ["proposal", "design", "record", "verify", "specs"]
    assert "#### 기록(최근)" in r["screen"]["md"]
    r = board(state, now).change_detail("mobile-tabs")
    assert r["pr"] == 261 and r["pr_state"] == "MERGED" and r["archived_at"] == "2026-12-15" and r["videos"] == 1


def test_search_finds_archived_body_and_title(state, now, board):
    r = board(state, now).search_changes("알림")
    keys = [i["key"] for i in r["items"]]
    assert set(keys[:2]) == {"notes/old-thing", "notes/milestone-trip-reminders"}  # 끝난 change 도 제목으로 찾음
    assert keys[0] == "notes/milestone-trip-reminders"  # 같은 점수면 최근에 바뀐 것 먼저
    r = board(state, now).search_changes("묶어서")  # 제목에는 없고 끝난 change 의 design 본문에만
    assert [i["key"] for i in r["items"]] == ["notes/old-thing"] and "design" in r["items"][0]["matched"]
    assert "묶어서" in r["items"][0]["snippet"]
    r = board(state, now).search_changes("알림", include_closed=False)
    assert "notes/old-thing" not in [i["key"] for i in r["items"]]
    r = board(state, now).search_changes("없는낱말")
    assert r["ok"] is False and r["screen"] is None and "찾지 못했어요" in r["summary"]


def test_recent_done_lists_ended_and_dropped(state, now, board):
    r = board(state, now).recent_done(days=7)
    assert [i["key"] for i in r["items"]] == ["notes/old-thing", "web/mobile-tabs"]  # 끝난 때(archivedAt) 최근 순
    assert r["items"][1]["pr"] == 261 and r["items"][1]["videos"] == 1
    assert "종료 2" in r["summary"] and "| 2026-12-16 |" in r["screen"]["md"]
    r = board(state, now).recent_done(days=30)
    assert "notes/dropped-thing" in [i["key"] for i in r["items"]] and "버림 1" in r["summary"]


def test_research_items_from_scout(state, now, board):
    r = board(state, now).research_items()
    assert [i["id"] for i in r["items"]] == ["R-1217-01", "R-1216-01"]
    assert r["items"][0]["change"] == "board/voice-front-phase1" and "조사 2건" in r["summary"]


def test_change_doc_cli_reads_section(tmp_path, repos_file):
    """오케스트레이터용 CLI — bin/change-doc <change> [절] (읽기만)."""
    state = Path(__file__).parent / "fixtures" / "state"
    r = subprocess.run([sys.executable, str(VOICE / "bin" / "change-doc"), "voice-front", "결정",
                        "--state", str(state), "--repos", str(repos_file)], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    assert r.stdout.startswith("## 2. 결정") and "OpenAI Realtime" in r.stdout
    r = subprocess.run([sys.executable, str(VOICE / "bin" / "change-doc"), "voice-front", "--doc", "record",
                        "--state", str(state), "--repos", str(repos_file)], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0 and "단위 시험 통과" in r.stdout
    r = subprocess.run([sys.executable, str(VOICE / "bin" / "change-doc"), "voice-front", "보안",
                        "--state", str(state), "--repos", str(repos_file)], capture_output=True, text=True, timeout=30)
    assert r.returncode == 1 and "절이 없어요" in r.stderr and "## 1. 구조" in r.stderr
