"""시험용 repos.json — 수집기 `config.load_repos` 는 경로를 지금 폴더 기준으로 펼치므로 합성 저장소(fixtures/repo/<약칭>)를 절대 경로로 적는다."""
import json
from pathlib import Path

REPO = Path(__file__).resolve().parent / "repo"


def write_repos(dst: Path) -> Path:
    repos = [{"short": s, "repo": None, "paths": [str(REPO / s)]} for s in ("board", "notes", "web", "erp")]
    repos.append({"short": "off", "repo": None, "paths": [str(REPO / "board")], "enabled": False})  # 꺼진 저장소는 거름
    repos.append({"short": "auto", "repo": None, "paths": []})  # 수집기의 「알아서」 자리 — 저장소가 아님
    dst.write_text(json.dumps({"repos": repos}, ensure_ascii=False, indent=1), encoding="utf-8")
    return dst
