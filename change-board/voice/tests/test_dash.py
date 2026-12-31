"""대시보드 화면 그대로(dash.py) — 내주는 파일 · 페이지 정책 · 접속마다 다른 자료 · 바뀐 칸만 · 물음 답 보내기의 권한과 확인. 예시 자료 · 임시 장부만."""
import json

import pytest
from fastapi.testclient import TestClient

from fixtures.dash_fixture import collect, write_dash_state
from test_board_actions import remote_app_of
from voicefront.dash import cb_config
from voicefront.app import Front, create_app
from voicefront.config import Config
from voicefront.tunnel import PERSON_GRADES, REMOTE_WHO

H = {"X-Voice-Key": "k-test"}
SITE = f"{REMOTE_WHO}:{PERSON_GRADES[0]}:현장"


@pytest.fixture
def env(tmp_path, monkeypatch):
    repos, snap = write_dash_state(tmp_path / "state", tmp_path / "repo")
    monkeypatch.setenv("CHANGEBOARD_ATLAS_HOME", str(tmp_path / "atlas"))
    p = tmp_path / "atlas" / "out" / "notes"
    p.mkdir(parents=True)
    (p / "map.json").write_text('{"nodes":[]}')
    (tmp_path / "atlas" / "secret.json").write_text('{"x":1}')
    cfg = Config(state_dir=tmp_path / "state", voice_dir=tmp_path / "voice", engine="fake", access_key="k-test", repos_file=repos)
    return cfg, snap


def local(cfg):
    return TestClient(create_app(Front(cfg)), client=("127.0.0.1", 50000))


def remote(cfg, who="remote-user"):
    front = Front(cfg)
    front.tunnel.identify = lambda request: who
    return TestClient(remote_app_of(create_app(front)))


def sent(cfg):
    p = cfg.state_dir / "local-events.jsonl"
    return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []


def answer(c, num, text, **kw):
    return c.post("/api/board/action", json={"key": num, "kind": "answer", "text": text, **kw}, headers=H)


def test_page_is_the_dashboard_with_local_source_only(env):
    c = local(env[0])
    r = c.get("/dash/")
    assert r.status_code == 200 and '<script src="local.js"></script>' in r.text and 'src="sheets.js"' not in r.text and "accounts.google.com" not in r.text
    csp = r.headers["content-security-policy"]
    assert "script-src 'self';" in csp and "connect-src 'self';" in csp and "frame-ancestors 'self'" in csp
    assert "frame-src https://www.youtube-nocookie.com;" in csp  # 저널 TV 모드가 소리 없이 트는 영상만
    assert "k-test" not in r.text
    for name in ("app.js", "values.js", "atlas.js", "local.js", "values.css", "atlas.css", "constitution.js", "constitution.css", "impact.js", "impact.css", "prompts.js", "prompts.css", "specs.js", "specs.css", "effort.js", "effort.css", "pics.js", "pics.css", "journal.js", "journal.css", "talk.js", "talk.css", "tv.js", "tv.css", "specgraph.js", "specgraph.css"):
        assert c.get("/dash/" + name).status_code == 200
    for name in ("sheets.js", "sw.js", "preview.js", "index.html", "..%2fvoice%2fpyproject.toml", "tools%2fexample.mjs", ".env"):
        assert c.get("/dash/" + name).status_code == 404, name


def test_script_tags_of_the_page_are_all_served(env):
    """대시보드가 파일을 더 쓰게 되면 여기서 걸린다 — FILES 에 더할 것."""
    import re
    c = local(env[0])
    for ref in re.findall(r'<(?:script src|link rel="stylesheet" href)="([^"]+)"', c.get("/dash/").text):
        assert c.get("/dash/" + ref).status_code == 200, ref


def test_read_needs_the_key_and_sends_only_changes(env):
    cfg, snap = env
    c = local(cfg)
    assert c.get("/api/dash/read").status_code == 401
    a = c.get("/api/dash/read", headers=H).json()
    assert [x["key"] for x in a["parts"]["changes"]] == [x["key"] for x in snap["changes"]] and "answer" in a["kinds"]
    have = ",".join(f"{k}:{h}" for k, h in a["hashes"].items())
    assert c.get("/api/dash/read", params={"have": have}, headers=H).json()["parts"] == {}
    snap["requests"] = snap["requests"][1:]
    (cfg.state_dir / "snapshot.json").write_text(json.dumps(snap, ensure_ascii=False))
    b = c.get("/api/dash/read", params={"have": have}, headers=H).json()
    assert list(b["parts"]) == ["requests"] and b["hashes"]["changes"] == a["hashes"]["changes"]


def test_masks_hidden_activity_stays_hidden(env):
    """비공개 저장소의 활동은 수집기가 이미 가린다 — 가려진 줄에 이름을 되살리지 않고, 비밀값 꼴은 한 번 더 가린다."""
    cfg, snap = env
    snap["changes"][0]["request"] = "키는 sk-abcdefghijklmnopqrstuv1234 이고 메일은 someone@example.com"
    (cfg.state_dir / "snapshot.json").write_text(json.dumps(snap, ensure_ascii=False))
    raw = local(cfg).get("/api/dash/read", headers=H).text
    assert "sk-abcdefghijklmnopqrstuv1234" not in raw and "someone@example.com" not in raw


def test_remote_and_site_key_see_less(env):
    cfg, snap = env
    snap["changes"][0]["where"]["worktree"] = "/Users/x/secret-tree"
    snap["changes"][1]["cleanup"] = {"state": "removed", "text": "지움", "backup": cb_config.HOME + "/backup/x"}
    (cfg.state_dir / "snapshot.json").write_text(json.dumps(snap, ensure_ascii=False))
    assert "secret-tree" in local(cfg).get("/api/dash/read", headers=H).text
    r = remote(cfg).get("/api/dash/read", headers=H)
    assert cb_config.HOME not in r.text and "~/backup/x" in r.text
    assert "secret-tree" not in r.text and "host" not in r.json()["parts"] and r.json()["parts"]["values"]
    assert not {"accept", "drop", "answer"} & set(r.json()["kinds"]) and "외부 접속" in r.json()["why"]["answer"]
    p = remote(cfg, SITE).get("/api/dash/read", headers=H).json()
    assert set(p["why"]) >= {"*", "feedback", "accept"} and "보기만" in p["why"]["*"] and "보기만" in p["why"]["feedback"]
    assert p["kinds"] == [] and p["events"] == [] and all(p["parts"][k] == [] for k in ("stats", "reviewers", "values", "scout"))
    # 다른 읽기 길로도 가치 점수는 나가지 않는다
    v = remote(cfg, SITE).get("/api/board?view=values", headers=H)
    assert v.json()["ok"] is False and "점" not in v.json()["title"] and "이번 주" not in v.text
    assert "점수는" in v.json()["summary"] and remote(cfg).get("/api/board?view=values", headers=H).json()["ok"]


def test_atlas_only_here_and_only_real_names(env):
    c = local(env[0])
    get = lambda c, repo, name: c.get("/api/dash/atlas", params={"repo": repo, "name": name}, headers=H)  # noqa: E731
    assert get(c, "notes", "map").json() == {"ok": True, "data": {"nodes": []}}
    for repo, name in (("..", "secret"), ("notes", "../../secret"), ("notes/..", "map"), ("nope", "map"), (".", "map")):
        assert get(c, repo, name).status_code == 404, (repo, name)
    assert get(remote(env[0]), "notes", "map").status_code == 403
    # (v1.45) 없을 수 있는 자료는 null, 아직 없는 자료와 깨진 자료는 다르게 답한다
    assert get(c, "notes", "rel").json()["data"] is None and get(c, "notes", "rel").json()["ok"] is True
    assert get(c, "notes", "groups").json()["absent"] is True
    from voicefront.dash import atlas_out
    (atlas_out() / "notes" / "rel.json").write_text("{", encoding="utf-8")
    r = get(c, "notes", "rel")
    assert r.status_code == 404 and r.json()["ok"] is False and r.json()["absent"] is False


def test_docs(env):
    c = local(env[0])
    r = c.get("/api/dash/docs", params={"key": "notes/add-trash-bin"}, headers=H).json()
    assert {"proposal", "design", "tasks"} <= {d["doc"] for d in r["docs"]}
    assert c.get("/api/dash/docs", params={"key": "trash"}, headers=H).status_code == 404


def test_prompt_text_only_on_this_mac(env):
    cfg, _ = env
    (cfg.state_dir / "prompts.json").write_text(json.dumps({"notes/add-trash-bin": [["prompts", "{}"], ["prompt:p1", "전문"]]}))
    names = lambda c: {d["doc"] for d in c.get("/api/dash/docs", params={"key": "notes/add-trash-bin"}, headers=H).json()["docs"]}  # noqa: E731
    assert {"prompts", "prompt:p1", "design"} <= names(local(cfg))
    far = names(remote(cfg))
    assert "design" in far and not {x for x in far if x.startswith("prompt")}


def test_answer_goes_through_the_local_event_road(env):
    cfg, _ = env
    c = local(cfg)
    r = answer(c, "A-1205-11", "decision=choose\npicks=1,2,1\n짧게")
    assert r.status_code == 200 and r.json()["row"][2:4] == ["A-1205-11", "answer"]
    assert [(x["key"], x["kind"], x["who"]) for x in sent(cfg)] == [("A-1205-11", "answer", "owner@this-computer.local")]
    assert answer(c, "A-1205-11", "decision=choose\npicks=1,1,1").json()["code"] == "pending"
    assert not collect(cfg.state_dir)[0].startswith("거절")
    a = json.loads((cfg.state_dir / "asks.json").read_text())["items"]["A-1205-11"]
    assert (a["answer"], a["picks"], a["answeredBy"]) == ("고름", [1, 2, 1], "PO · 이 컴퓨터")
    assert answer(c, "A-1205-11", "decision=choose\npicks=1,1,1").json()["code"] == "answered"
    assert answer(c, "A-1205-10", "decision=change\npicks=2").status_code == 200  # 저절로 정한 것은 바꿀 수 있다


def test_hard_question_needs_confirmation(env):
    c = local(env[0])
    for num, text in (("A-1205-12", "decision=choose\npicks=1"), ("A-1205-03", "decision=approve")):
        for kw in ({}, {"confirmed": "true"}, {"confirmed": 1}):
            r = answer(c, num, text, **kw)
            assert r.status_code == 409 and r.json()["code"] == "confirm", (num, kw)
            assert num != "A-1205-12" or "공유 링크 저장이 멈춰요" in r.json()["summary"]  # 누르면 일어나는 일
        assert answer(c, num, text, confirmed=True).status_code == 200


def test_answer_refusals(env):
    c = local(env[0])
    for num, text, code in (("A-1205-02", "decision=approve", 403), ("A-9999-01", "decision=approve", 404), ("../x", "decision=approve", 404), ("A-1205-11", "approve", 400),
                            ("A-1205-11", "decision=choose\npicks=9,1,1", 400), ("A-1205-11", "decision=choose\npicks=1,0,1", 400), ("A-1205-13", "decision=comment", 400)):
        assert answer(c, num, text, confirmed=True).status_code == code, (num, text)
    assert sent(env[0]) == []


def test_remote_answer_is_refused_and_hard_stays_refused_even_when_opened(env):
    cfg, _ = env
    assert answer(remote(cfg), "A-1205-11", "decision=approve").status_code == 403
    cfg.remote_actions = ["answer"]
    c = remote(cfg)
    assert answer(c, "A-1205-12", "decision=choose\npicks=1", confirmed=True).status_code == 403
    assert answer(c, "A-1205-13", "decision=comment\n도움말 맨 위에").status_code == 200
    assert answer(remote(cfg, SITE), "A-1205-11", "decision=choose\npicks=1,1,1").status_code == 403
    assert [x["key"] for x in sent(cfg)] == ["A-1205-13"]
