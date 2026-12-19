#!/usr/bin/env python3
"""Claude Code 자동 메모리 폴더를 Claude Code 와 같은 규칙으로 찾고, .claude/memory 씨앗을 그리로 복사한다(macOS · Linux · WSL · Windows).

    python3 install/claude_paths.py memory-dir          폴더 경로(아직 없어도 계산한 곳)와, 확실하지 않으면 그 까닭
    python3 install/claude_paths.py seed [--force]      씨앗 복사(이미 있는 파일은 그대로 · --force 면 덮어씀)

규칙(Claude Code 문서 memory 「auto memory」 · sessions 「Where transcripts are stored」 · 「Name the project directory yourself」):
  - 폴더는 <설정 폴더>/projects/<project>/memory. 설정 폴더는 CLAUDE_CONFIG_DIR, 없으면 ~/.claude(Windows 는 %USERPROFILE%\\.claude)
  - <project> 는 git 저장소에서 정한다 — 작업 트리 · 하위 폴더가 한 폴더를 함께 쓰므로 저장소의 주 체크아웃 경로. git 이 아니면 이 폴더
  - 경로에서 글자 · 숫자가 아닌 것을 모두 - 로 바꾼다:  /home/me/sf → -home-me-sf · C:\\Users\\me\\sf → C--Users-me-sf
    (Git Bash 의 /c/Users/… 꼴이 아니라 Windows 꼴로 계산해야 한다 — 그래서 셸이 아니라 이 파이썬이 계산한다)
  - 바꾼 이름이 200자를 넘으면 200자에서 자르고 전체 경로의 해시를 붙인다. 해시 계산법은 문서에 없어서, 이미 있는 폴더를 앞 200자로 찾는다
  - settings 의 autoMemoryDirectory(로컬 > 프로젝트 > 사용자)가 있으면 그 폴더
  - CLAUDE_CONFIG_DIR 와 CLAUDE_CODE_PROJECT_DIR_NAME 이 함께 있으면 projects/<그 이름>
값(파일 내용)은 출력하지 않는다 — 경로와 개수만.
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
if sys.platform == "win32":  # Windows: 파이프 출력이 cp1252 · cp949 여도 한국어가 죽지 않게(changeboard/textio.py 와 같은 뜻)
    for _s in (sys.stdout, sys.stderr):
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAX_NAME = 200
_NAME_OK = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def config_dir():
    d = os.environ.get("CLAUDE_CONFIG_DIR")
    return os.path.abspath(os.path.expanduser(d)) if d else os.path.join(os.path.expanduser("~"), ".claude")


def project_root(root=ROOT):
    """git 저장소의 주 체크아웃(작업 트리에서 돌려도 같은 곳) — git 이 아니면 root 그대로(실제 경로)."""
    try:
        p = subprocess.run(["git", "-C", root, "rev-parse", "--git-common-dir"], stdout=subprocess.PIPE,
                           stderr=subprocess.DEVNULL, encoding="utf-8", errors="replace", timeout=20)
        if p.returncode == 0 and p.stdout.strip():
            common = p.stdout.strip()
            if not os.path.isabs(common):
                common = os.path.join(root, common)
            common = os.path.normpath(common)
            if os.path.basename(common) == ".git":
                return os.path.realpath(os.path.dirname(common))
    except (OSError, subprocess.TimeoutExpired):
        pass
    return os.path.realpath(root)


def encode(path):
    return re.sub(r"[^A-Za-z0-9]", "-", path)


def _settings_value(root, key):
    """로컬 > 프로젝트 > 사용자 settings 에서 key 하나만 읽는다(다른 값은 보지 않음)."""
    for p in (os.path.join(root, ".claude", "settings.local.json"), os.path.join(root, ".claude", "settings.json"),
              os.path.join(config_dir(), "settings.json")):
        try:
            with open(p, encoding="utf-8") as f:
                v = (json.load(f) or {}).get(key)
        except (OSError, ValueError, AttributeError):
            continue
        if isinstance(v, str) and v.strip():
            return v.strip()
    return None


def memory_dir(root=ROOT):
    """→ (폴더, 알림). 알림이 비어 있지 않으면 확실하지 않은 까닭(그래도 폴더는 돌려준다 — 200자 넘는 이름에서 못 찾으면 None)."""
    auto = _settings_value(root, "autoMemoryDirectory")
    if auto:
        p = os.path.expanduser(auto)
        return (p if os.path.isabs(p) else os.path.join(root, p)), "settings 의 autoMemoryDirectory"
    projects = os.path.join(config_dir(), "projects")
    name = os.environ.get("CLAUDE_CODE_PROJECT_DIR_NAME")
    if name and os.environ.get("CLAUDE_CONFIG_DIR") and _NAME_OK.match(name):
        return os.path.join(projects, name, "memory"), "CLAUDE_CODE_PROJECT_DIR_NAME"
    enc = encode(project_root(root))
    try:
        have = os.listdir(projects)
    except OSError:
        have = []
    if len(enc) > MAX_NAME:
        head = enc[:MAX_NAME] + "-"
        hits = [d for d in have if d.startswith(head)]
        if len(hits) == 1:
            return os.path.join(projects, hits[0], "memory"), ""
        return None, ("경로가 길어(바꾼 이름 %d자 > 200) Claude Code 가 이름 끝에 해시를 붙인다 — 이 폴더에서 claude 를 한 번 연 뒤 "
                      "다시 설치하거나, .claude/settings.local.json 의 autoMemoryDirectory 로 자리를 정한다" % len(enc))
    if enc not in have and os.name == "nt":
        # Windows 는 경로의 대소문자를 가리지 않는다 — Claude Code 가 이미 만든 폴더가 있으면 그 이름을 따른다
        same = [d for d in have if d.lower() == enc.lower()]
        if len(same) == 1:
            enc = same[0]
    return os.path.join(projects, enc, "memory"), ""


def seed(force=False, root=ROOT, out=print):
    """씨앗(.claude/memory/*.md)을 메모리 폴더로. → 종료 코드(0 됨 · 1 폴더를 정하지 못함)."""
    mem, note = memory_dir(root)
    if mem is None:
        out("  ! 메모리 폴더를 정하지 못함 — " + note)
        return 1
    os.makedirs(mem, exist_ok=True)
    n = kept = 0
    for f in sorted(glob.glob(os.path.join(root, ".claude", "memory", "*.md"))):
        dst = os.path.join(mem, os.path.basename(f))
        if os.path.exists(dst) and not force:
            kept += 1
            continue
        shutil.copyfile(f, dst)
        n += 1
    out("  %s 에 %d 개 복사, 이미 있던 %d 개는 그대로(--force 로 덮어쓰기)%s" % (mem, n, kept, (" · " + note) if note else ""))
    return 0


def main(argv):
    cmd = argv[1] if len(argv) > 1 else "memory-dir"
    if cmd == "memory-dir":
        mem, note = memory_dir()
        print(mem or "")
        if note:
            print("  (%s)" % note, file=sys.stderr)
        return 0 if mem else 1
    if cmd == "seed":
        return seed(force="--force" in argv[2:])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
