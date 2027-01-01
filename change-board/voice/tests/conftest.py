import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from fixtures.fixture_repos import write_repos

FIXTURE = Path(__file__).parent / "fixtures" / "state"
KST = timezone(timedelta(hours=9))


@pytest.fixture
def state(tmp_path) -> Path:
    """보드 장부 사본(합성 자료). 진짜 <상태 폴더> 는 건드리지 않는다."""
    dst = tmp_path / "state"
    shutil.copytree(FIXTURE, dst)
    return dst


@pytest.fixture
def now():
    return lambda: datetime(2026, 12, 17, 19, 40, 0, tzinfo=KST)


@pytest.fixture
def repos_file(tmp_path) -> Path:
    """합성 저장소(fixtures/repo/…)를 가리키는 repos.json(수집기 꼴)."""
    return write_repos(tmp_path / "repos.json")


@pytest.fixture
def cfg(state, tmp_path, repos_file):
    from voicefront.config import Config

    return Config(state_dir=state, voice_dir=tmp_path / "voice", engine="fake", access_key="k-test",
                  repos_file=repos_file)
