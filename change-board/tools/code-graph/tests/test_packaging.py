"""깨끗한 환경에서 설치되는지 — pip 이 이 폴더를 묶을 수 있어야 한다(2026-12-26 설치가 「Multiple top-level packages」로 멈췄다)."""
import os
import shutil
import subprocess
import sys
import zipfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_wheel_has_code_graph_only(tmp_path):
    uv = shutil.which("uv")
    if not uv:
        pytest.skip("uv 가 없음")
    src = tmp_path / "src"
    shutil.copytree(ROOT, src, ignore=shutil.ignore_patterns("build", "*.egg-info", "__pycache__", ".venv", "venv"))
    r = subprocess.run([uv, "build", "--wheel", "--out-dir", str(tmp_path / "out"), str(src)], capture_output=True, encoding='utf-8', errors='replace', timeout=120)
    assert r.returncode == 0, r.stderr[-800:]
    wheel = next((tmp_path / "out").glob("*.whl"))
    tops = {n.split("/")[0] for n in zipfile.ZipFile(wheel).namelist() if ".dist-info" not in n}
    assert tops == {"code_graph"}
    assert "code_graph/schema.py" in zipfile.ZipFile(wheel).namelist()
