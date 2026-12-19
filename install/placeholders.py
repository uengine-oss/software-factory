"""점검과 치환이 함께 쓰는 파일 범위. 자격 증명·상태 폴더는 읽지 않는다."""
import os
import re

PH = re.compile(r"<(?:YOUR|CHROME|DECISION|HUMAN)_[A-Z0-9_]+>")
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".change-board", ".venv", "venv", "tests"}
SKIP_PATHS = {"docs/tutorial", "docs/maintainers", "install/checklist.md",
              "install/values.txt", "install/values.example.txt", "install/env.example"}
TEXT_EXT = {".md", ".json", ".sh", ".py", ".mjs", ".js", ".gs", ".html", ".txt", ".yaml", ".yml", ".example", ".conf", ".css", ""}


def texts(root):
    for directory, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not os.path.islink(os.path.join(directory, d)))
        for name in sorted(files):
            path = os.path.join(directory, name)
            rel = os.path.relpath(path, root).replace(os.sep, "/")     # Windows 도 / — SKIP_PATHS 와 견주게
            if (name == ".env" or name.startswith(".env.") or os.path.islink(path)
                    or rel in SKIP_PATHS or any(rel.startswith(p + "/") for p in SKIP_PATHS)
                    or rel.startswith("install/") and name.endswith(".py")
                    or os.path.splitext(name)[1] not in TEXT_EXT):
                continue
            try:
                with open(path, encoding="utf-8") as stream:
                    yield path, rel, stream.read()
            except (UnicodeDecodeError, OSError):
                continue


def counts(root):
    return {rel: len(PH.findall(text)) for _, rel, text in texts(root) if PH.search(text)}
