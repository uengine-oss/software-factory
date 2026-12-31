"""collector/ 를 sys.path 에 — 수집기 모듈(changeboard.textutil · config · gitlocal)을 그대로 가져다 쓰려고(두 번째 구현 없음)."""
import sys
from pathlib import Path

COLLECTOR = Path(__file__).resolve().parents[2] / "collector"
if COLLECTOR.is_dir() and str(COLLECTOR) not in sys.path:
    sys.path.append(str(COLLECTOR))
