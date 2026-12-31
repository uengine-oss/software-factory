"""말로 답할 보드 사실(boardfacts.py) — 가치의 셈이 대시보드 values.js 와 같은지 · 물음 · 기다림 · 진행 상황. 예시 자료만."""
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pytest

from fixtures.dash_fixture import write_dash_state
from voicefront import boardfacts as bf
from voicefront.board import Board
from voicefront.boardview import BoardViews
from voicefront.inbox import VoiceInbox
from voicefront.tools import FactoryTools, Session

NOW_MS = 1796472000000  # 2026-12-05T12:00:00Z
NOW = datetime.fromtimestamp(NOW_MS / 1000, timezone.utc)
DASH = Path(__file__).resolve().parents[2] / "dashboard"
# values.js 를 화면 없이 부른다 — 셈(sums) · 읽기(norm)는 도우미 몇 개만 쓴다. 그 도우미도 app.js 의 것을 그대로 떼어 쓴다.
NODE = """
const fs = require('fs'), app = fs.readFileSync(process.argv[1] + '/app.js', 'utf8')
global.window = {}
eval(fs.readFileSync(process.argv[1] + '/values.js', 'utf8'))
const pick = (re) => { const m = re.exec(app); if (!m) throw new Error('app.js 에서 찾지 못함 ' + re); return m[0] }
const src = [/^  const str = .*$/m, /^  function parseTime\\([\\s\\S]*?^  }$/m, /^  const KST = .*$/m, /^  (?:const kst = .*|function kst\\(.*)$/m, /^  (?:const weekStart = .*|function weekStart\\([\\s\\S]*?^  }|function weekStart\\(.*)$/m]
const h = new Function(HELPERS)()
const V = window.CB_VALUES({ S: {}, ...h })
const [rows, times] = JSON.parse(fs.readFileSync(0, 'utf8'))
const list = rows.map(V.norm).filter(Boolean)
process.stdout.write(JSON.stringify(times.map((t) => { const o = V.sums(list, t)
  return { total: o.total, planned: o.planned, week: o.week.bv, week_n: o.week.n, last_week: o.lastWeek, last_same: o.lastSame, undated: o.undated,
    people: Object.fromEntries(Object.values(o.people).map((x) => [x.name, Math.round(x.bv * 1e6) / 1e6])), repos: Object.fromEntries(Object.values(o.repos).map((x) => [x.name, x.bv])) } })))
"""


@pytest.fixture(scope="module")
def ledger(tmp_path_factory):
    root = tmp_path_factory.mktemp("dash")
    repos, snap = write_dash_state(root / "state", root / "repo", NOW_MS)
    return root / "state", repos, snap


@pytest.fixture
def board(ledger):
    return Board(ledger[0], now=lambda: NOW, repos_file=ledger[1])


def test_value_sums_match_dashboard(ledger):
    """같은 자료 · 여러 시각(주가 바뀌는 앞뒤 포함)에서 values.js 와 같은 숫자."""
    rows = ledger[2]["values"]
    odd = [{"key": "x/no-score", "단계": "종료"}, {"key": "x/bad", "단계": "종료", "사용자 · 비즈니스 가치": 4, "시간 중요도": 1, "리스크 감소 · 기회 창출": 1},
           {"key": "x/undated", "단계": "종료", "사용자 · 비즈니스 가치": 8, "시간 중요도": 3, "리스크 감소 · 기회 창출": 1, "참여자": "도현 · 2\n하윤 · 1"}]
    rows = rows + odd
    times = [NOW_MS + d * 86400000 + m for d in (0, 1, 2, 3, 9) for m in (0, 3 * 3600000 - 1, 3 * 3600000)]
    r = subprocess.run(["node", "-e", _node(), str(DASH)], input=json.dumps([rows, times]), capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-1500:]
    norm = bf.value_rows({"values": rows})
    for t, js in zip(times, json.loads(r.stdout)):
        py = bf.value_sums(norm, t / 1000)
        assert {k: py[k] for k in js if k != "people"} == {k: v for k, v in js.items() if k != "people"}, t
        assert {k: round(v, 6) for k, v in py["people"].items()} == js["people"], t
    assert json.loads(r.stdout)[0]["week"] > 0


def _node() -> str:
    return NODE.replace("HELPERS", "src.map(pick).join('\\n') + '\\nreturn { str, parseTime, kst, weekStart }'")


def test_values_answer(board):
    r = board.values()
    assert r["ok"] and f"이번 주에 만든 가치는 {r['this_week']}점" in r["summary"] and r["this_week_top"][0]["bv"] >= r["this_week_top"][-1]["bv"]
    assert "돈이 아니라" in r["note"]


def test_values_missing_in_old_snapshot(state, now):
    assert Board(state, now=now).values()["ok"] is False


def test_asks_answer(board):
    r = board.asks()
    by = {a["id"]: a for a in r["asks"]}
    assert "답을 기다리는 것 5건" in r["summary"] and "PO 가 답할 것은 4건" in r["summary"] and "추천안으로 진행하는 것이 1건" in r["summary"]
    q = by["A-1205-11"]
    assert q["auto_at"] and not q["hard_to_undo"] and q["choices"][0]["recommended"] == "둘 다 남기고 표시만" and len(q["choices"]) == 3
    hard = by["A-1205-12"]
    assert hard["hard_to_undo"] and "auto_at" not in hard and "공유 링크 저장이 멈춰요" in hard["effect"]


def test_waits_answer(board):
    r = board.waits()
    got = {(i["change"], i["on"], i["until"], i["stops"]) for i in r["items"]}
    assert got == {("notes/share-link-expiry", "notes/offline-sync", "설계 승인", True), ("notes/note-tables", "notes/offline-sync", "병합", True),
                   ("notes/keyboard-shortcuts", "notes/offline-sync", "병합", False)}
    assert "멈춘 일은 2건" in r["summary"] and "소식만 받기로 한 일은 1건" in r["summary"]


def test_change_detail_tells_what_is_going_on(board):
    r = board.change_detail("notes/offline-sync")
    assert r["progress"]["plan_now"]["text"][:40] in r["summary"]
    assert r["progress"]["tasks"]["total"] == 8 and r["progress"]["looks_stopped"] is False
    assert r["progress"]["last_report"]["kind"] == "물을 것" and "마지막 보고(물을 것)" in r["screen"]["md"]  # 물은 것을 「한 일」로 말하지 않는다
    w = board.change_detail("notes/share-link-expiry")
    assert w["waits"][0]["on"] == "notes/offline-sync" and any("설계 승인을 기다림" in b for b in w["blocked"])


@pytest.mark.parametrize("view,ids", [("values", "value:week"), ("asks", "ask:A-1205-11"), ("atlas", None)])
def test_new_views(board, view, ids):
    r = BoardViews(board).build(view, {})
    assert r["ok"] and r["src"].startswith("board:") and r["summary"]
    assert ids is None or ids in r["ids"]


def test_detail_view_has_new_fields(board):
    r = BoardViews(board).build("detail", {"key": "notes/offline-sync"})
    assert {"field:진행 계획", "field:승인 요청"} <= set(r["ids"])


async def test_tools_and_site_key(board, tmp_path):
    mk = lambda **k: FactoryTools(board, VoiceInbox(tmp_path / "in.jsonl"), Session("t"), **k)  # noqa: E731
    assert (await mk().call("values"))["ok"] and (await mk().call("waits"))["ok"]
    assert (await mk().call("change_detail", {"key": "notes/offline-sync"}))["value"]["bv"]
    site = mk(cs_name="현장", cs_grade="read")  # 이름 붙은 현장 키는 가치 점수를 어느 길로도 듣지 못한다(가치 묻기 · 자세히 · 보드 보기)
    r = await site.call("values")
    assert r["ok"] is False and "this_week" not in r
    d = await site.call("change_detail", {"key": "notes/offline-sync"})
    assert d["ok"] and d["value"] is None and "비즈니스 가치" not in json.dumps(d, ensure_ascii=False)
    assert BoardViews(board).build("values", {}).get("ok") is False
    assert "field:가치" not in BoardViews(board).build("detail", {"key": "notes/offline-sync"})["ids"]
