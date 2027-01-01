"""change 문서 읽기 — proposal · design · specs · tasks · record · verify · research 를 원천(로컬 git 작업 트리 · 저장소 main)에서 읽는다.

수집기 것을 그대로 쓴다(두 번째 구현을 만들지 않음 — 12-19 spec-check B1):
- 등록 저장소: `changeboard.config.load_repos`(repos.json — 꺼진 저장소 · 「auto」 자리 거름, 경로 펼침 규칙도 수집기와 같음).
- change 폴더 읽기: `changeboard.gitlocal.read_change_dir`(proposal · design · tasks · record · specs/<cap>/spec.md · research/…).
  시트 「문서」 탭도 수집기가 이 함수로 읽은 것을 옮긴 것(`core.doc_rows`)이라 시트를 부르지 않는다.
voice 에만 있는 것: 어느 폴더를 볼지(아래 차례), verify.md(수집기 문서 목록에 없음), 끝난 change 가 클론 작업 트리에 아직 없을 때
`git show origin/main:<경로>`(읽기만 · fetch 하지 않음), 절 찾기.

- 열린 change: 스냅숏의 작업 트리(where.worktree)의 openspec/changes/<이름>/, 없으면 등록 저장소 로컬 클론의 같은 자리.
- 끝난 change: 등록 저장소 로컬 클론의 archivePath(openspec/changes/archive/<날짜>-<이름>/).
- 절 찾기는 마크다운 머리글(#)을 나눠 머리글 글에 찾는 말이 들어 있는 절을 고른다(글자 대조 — 뜻 판단이 아니다). 없으면 절 목록을 준다.
"""
from __future__ import annotations

import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from . import collector_path  # noqa: F401  — collector/ 를 sys.path 에
from changeboard import config as cb_config  # noqa: E402
from changeboard import core, gitlocal, textutil  # noqa: E402

# 문서 이름 → 수집기 read_change_dir 결과의 열쇠(specs · research 는 묶음)
DOC_KEYS = {
    "proposal": "proposal.md",
    "design": "design.md",
    "tasks": "tasks.md",
    "record": "record.md",
}
VERIFY_FILE = "verify.md"  # 수집기 문서 목록에는 없다 — 검증 결과(spec-check)
DOC_NAMES = tuple(DOC_KEYS) + ("verify", "specs", "research")
CACHE_SECS = 10.0  # 한 질문(찾기 — change 마다 문서 셋)에서 같은 폴더를 여러 번 읽지 않게


@dataclass
class Section:
    level: int
    title: str
    start: int
    end: int


def load_repos(repos_file: Path | None) -> dict[str, list[Path]]:
    """수집기 repos.json → {약칭: [로컬 클론 경로…]}(수집기 `config.load_repos` 그대로)."""
    if not repos_file:
        return {}
    try:
        repos = cb_config.load_repos(str(repos_file))
    except (OSError, ValueError, KeyError, TypeError):
        return {}
    return {r["short"]: [Path(p) for p in r["paths"]] for r in repos}


def sections(md: str) -> list[Section]:
    """머리글(# ~ ######)로 나눈 절. 코드 블록 안의 # 은 머리글이 아니다."""
    lines = md.splitlines(keepends=True)
    heads: list[tuple[int, str, int]] = []
    pos, fence = 0, False
    for line in lines:
        stripped = line.lstrip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            fence = not fence
        elif not fence and line.startswith("#"):
            level = len(line) - len(line.lstrip("#"))
            if 1 <= level <= 6 and line[level:level + 1] in (" ", "\t"):
                heads.append((level, line[level:].strip(), pos))
        pos += len(line)
    out = []
    for i, (level, title, start) in enumerate(heads):
        end = len(md)
        for level2, _t, start2 in heads[i + 1:]:
            if level2 <= level:
                end = start2
                break
        out.append(Section(level, title, start, end))
    return out


def _norm(s: str) -> str:
    return "".join(ch for ch in s.lower() if ch.isalnum())


def find_sections(md: str, query: str) -> list[Section]:
    """머리글 글에 찾는 말이 들어 있는 절(띄어쓰기 · 기호 무시). 겹치면 바깥 절만."""
    q = _norm(query)
    if not q:
        return []
    hits = [s for s in sections(md) if q in _norm(s.title)]
    out: list[Section] = []
    for s in hits:
        if not any(o.start <= s.start and s.end <= o.end for o in out):
            out.append(s)
    return out


def _pick(docs: dict, doc: str) -> str | None:
    """수집기 read_change_dir 결과에서 문서 하나(specs · research 는 파일마다 머리 주석을 달아 잇는다)."""
    if doc in DOC_KEYS:
        return docs.get(DOC_KEYS[doc]) or None
    if doc == "specs":
        parts = [f"<!-- specs/{cap}/spec.md -->\n{t}" for cap, t in sorted((docs.get("specs") or {}).items()) if t]
    elif doc == "research":
        research = docs.get("research") or {}
        # 수집기 「문서」 탭과 같은 차례 — 보고서(폴더 바로 아래) 먼저, 근거(한 단계 아래) 뒤
        parts = [f"<!-- research/{rel} -->\n{research[rel]}" for rel in sorted(research, key=lambda r: ("/" in r, r))
                 if research[rel]]
    else:
        return None
    return "\n\n".join(parts) or None


class ChangeDocs:
    def __init__(self, repos_file: Path | None):
        self.repos = load_repos(repos_file)
        self._cache: dict[str, tuple[float, dict]] = {}

    def _folders(self, change: dict) -> list[tuple[Path, str | None]]:
        """(폴더, git 저장소 경로 — git show 로 읽을 때) 후보를 우선순위대로."""
        name = change.get("name") or str(change.get("key") or "").split("/")[-1]
        out: list[tuple[Path, str | None]] = []
        where = change.get("where") or {}
        wt = where.get("worktree") if isinstance(where, dict) else None
        if wt:
            out.append((Path(wt) / "openspec" / "changes" / name, None))
        for repo in self.repos.get(change.get("repoShort") or "", []):
            if change.get("archivePath"):
                out.append((repo / change["archivePath"], str(repo)))
            out.append((repo / "openspec" / "changes" / name, None))
        return out

    def _dir(self, folder: Path) -> dict:
        key = str(folder)
        hit = self._cache.get(key)
        if hit and time.monotonic() - hit[0] < CACHE_SECS:
            return hit[1]
        docs = gitlocal.read_change_dir(key)
        self._cache[key] = (time.monotonic(), docs)
        return docs

    def read(self, change: dict, doc: str) -> tuple[str | None, str]:
        """(글, 어디서 읽었는지). doc = proposal · design · tasks · record · verify · specs · research."""
        if doc not in DOC_NAMES:
            return None, ""
        for folder, repo in self._folders(change):
            if folder.is_dir():
                if doc == "verify":
                    text = gitlocal.read_text(str(folder / VERIFY_FILE)) if (folder / VERIFY_FILE).is_file() else None
                else:
                    text = _pick(self._dir(folder), doc)
                if text:
                    where = folder / (DOC_KEYS.get(doc) or (VERIFY_FILE if doc == "verify" else doc))
                    return text, str(where)
            elif repo and change.get("archivePath") and (doc in DOC_KEYS or doc == "verify"):
                # 끝난 change 가 로컬 클론 작업 트리에 아직 없음(클론이 main 보다 뒤) — 받아 둔 origin/main 에서 읽기만
                rel = f"{change['archivePath']}/{DOC_KEYS.get(doc) or VERIFY_FILE}"
                try:
                    r = subprocess.run(["git", "-C", repo, "show", f"origin/main:{rel}"], capture_output=True,
                                       text=True, timeout=5)
                    if r.returncode == 0 and r.stdout:
                        return r.stdout, f"git origin/main:{rel}"
                except (OSError, subprocess.SubprocessError):
                    pass
        return None, ""

    def rows(self, change: dict) -> list[dict]:
        """대시보드 「문서」 칸이 읽는 꼴 [{doc, body}] — 시트 「문서」 탭과 같은 함수(core.doc_rows: 가림 · 길이 한도 · 차례)로 만든다."""
        for folder, _repo in self._folders(change):
            docs = self._dir(folder) if folder.is_dir() else None
            got = core.doc_rows(change.get("key"), docs)
            if got:
                return [{"doc": d, "body": body} for _k, d, body in got]
        rows = [[None, d, self.read(change, d)[0]] for d in ("proposal", "design", "tasks", "record")]  # 끝난 change 가 클론에 아직 없을 때(origin/main)
        return [{"doc": d, "body": textutil.truncate_cell(textutil.mask(t), cb_config.DOC_CELL_MAX)} for _k, d, t in rows if t]

    def available(self, change: dict) -> list[str]:
        return [d for d in DOC_NAMES if self.read(change, d)[0]]
