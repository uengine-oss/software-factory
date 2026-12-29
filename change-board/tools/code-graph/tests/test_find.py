"""find: identity · verbatim · circumstance · context · judge (stub / fake model server) on the fixture graph."""
import json, threading, time
from http.server import BaseHTTPRequestHandler, HTTPServer

from conftest import needs_graphify

pytestmark = needs_graphify

def top(r, n=3):
    return [c['name'] for c in r['candidates'][:n]]

def test_identity_name(engine):
    r = engine.find('save_agenda_item 이거 어디서 써?')
    assert r['candidates'][0]['name'] == 'save_agenda_item'
    c = r['candidates'][0]
    assert c['where'] == 'server/agenda.py:%d' % c['line'] and c['repo'] == 'alpha'
    assert 'identity' in c['via']

def test_pasted_code_finds_the_enclosing_function(engine):
    q = "이 코드 뭐야?\n```py\n  who = ', '.join(item.get('people', []))\n  when = item.get('when') or ''\n```"
    r = engine.find(q)
    assert r['candidates'][0]['name'] == 'reminder_text'
    assert 'verbatim' in r['candidates'][0]['via']

def test_circumstance_finds_the_spec_and_links_code(engine):
    r = engine.find('약속 시각이 되면 사람에게 알리는 것')
    assert 'req:alpha:agenda-reminders#그때가 되면 그 약속의 사람에게 알린다' in [c['id'] for c in r['candidates'][:3]]
    req = next(c for c in r['candidates'] if c['kind'] == 'requirement' and c['name'].startswith('그때가'))
    kinds = {(l['kind'], l['name']) for l in req['links']}
    assert ('file', 'agenda.py') in kinds and ('table', 'pro_agenda_items') in kinds and ('test', 'test_agenda.py') in kinds
    assert all(l['confidence'] and l['evidence'] for l in req['links'] if l['rel'] != 'contains')

def test_candidate_cards_have_the_agreed_fields(engine):
    c = engine.find('startSweep')['candidates'][0]
    for k in ('rank', 'id', 'kind', 'repo', 'name', 'where', 'snippet', 'links', 'score', 'via'):
        assert k in c

def test_same_name_is_resolved_by_context(engine):
    r = engine.find('startSweep 이거 서버 켤 때 DB 없으면 어떻게 돼?', context='alpha/lease-fix')
    assert r['candidates'][0]['where'].startswith('server/lease.js')
    assert r['context'] == {'change': 'alpha/lease-fix'}

def test_same_name_without_context_keeps_both(engine):
    r = engine.find('startSweep')
    assert {c['where'].split(':')[0] for c in r['candidates'] if c['name'] == 'startSweep'} == {'server/lease.js', 'server/sweep.js'}

def test_unknown_context_is_a_warning_not_an_error(engine):
    r = engine.find('startSweep', context='nope/nothing')
    assert r['ok'] and r['warnings'] and r['context'] is None

def test_cards_mask_secrets_and_mail(engine):
    r = engine.find('agenda.py 맨 위 주석 contact')
    text = json.dumps(r, ensure_ascii=False)
    assert 'kim.owner@example.com' not in text and 'sk-live-AbCdEf0123456789ZzYyXx' not in text

def test_no_judge_returns_candidates_and_a_say_hint(engine):
    r = engine.find('reminder_text')
    assert r['verdict'] == 'candidates' and r.get('decision') is None and r['snapshot'].keys() == {'alpha', 'beta'}

def test_stub_judge_picks_the_top(engine):
    r = engine.find('reminder_text', judge='stub')
    assert r['verdict'] == 'found' and r['decision']['pick']['name'] == 'reminder_text'

class _Fake(BaseHTTPRequestHandler):
    bodies = []
    mode = 'pick'
    def log_message(self, *a): pass
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        _Fake.bodies.append(body)
        if _Fake.mode == 'slow':
            time.sleep(3)
        content = {'pick': '{"decision":"pick","pick":1,"confidence":0.9,"why":"x"}',
                   'ask': '{"decision":"ask","options":[1,2],"question":"어느 쪽이에요?","confidence":0.4}',
                   'none': '{"decision":"none","pick":null}',
                   'junk': 'not json at all', 'slow': '{"decision":"pick","pick":1}'}[_Fake.mode]
        out = json.dumps({'choices': [{'message': {'content': content}}], 'usage': {'prompt_tokens': 10, 'completion_tokens': 5}}).encode()
        self.send_response(200); self.send_header('Content-Length', str(len(out))); self.end_headers(); self.wfile.write(out)

def _fake_server():
    s = HTTPServer(('127.0.0.1', 0), _Fake)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s, {'PRO_LLM_BASE_URL': f'http://127.0.0.1:{s.server_address[1]}', 'PRO_LLM_API_KEY': 'k', 'PRO_LLM_MODEL': 'm'}

def test_llm_judge_pick_ask_none_and_failures(engine):
    s, env = _fake_server()
    try:
        _Fake.mode = 'pick'
        r = engine.find('reminder_text', judge='llm', llm_env=env)
        assert r['verdict'] == 'found' and r['decision']['pick']['name'] == r['candidates'][0]['name']
        _Fake.mode = 'ask'
        r = engine.find('startSweep', judge='llm', llm_env=env)
        assert r['verdict'] == 'ask' and len(r['decision']['options']) == 2 and r['decision']['question'] == '어느 쪽이에요?'
        _Fake.mode = 'none'
        assert engine.find('아무거나', judge='llm', llm_env=env)['verdict'] == 'none'
        _Fake.mode = 'junk'      # an answer that cannot be read → ask back with the top three (never a silent guess)
        r = engine.find('reminder_text', judge='llm', llm_env=env)
        assert r['verdict'] == 'ask' and len(r['decision']['options']) == 3
    finally:
        s.shutdown()

def test_llm_judge_timeout_asks_back_and_cards_sent_to_the_model_are_masked(engine):
    s, env = _fake_server()
    try:
        _Fake.bodies.clear(); _Fake.mode = 'slow'
        env = dict(env, CG_JUDGE_TIMEOUT_S='1')
        r = engine.find('agenda.py contact 주석 kim.owner@example.com', judge='llm', llm_env=env)
        assert r['verdict'] == 'ask' and r['decision']['error']
        sent = json.dumps(_Fake.bodies, ensure_ascii=False)
        assert 'kim.owner@example.com' not in sent and 'sk-live-AbCdEf0123456789ZzYyXx' not in sent
    finally:
        s.shutdown()

def test_missing_model_env_falls_back_to_candidates(engine, monkeypatch):
    for k in ('PRO_LLM_BASE_URL', 'PRO_LLM_API_KEY'):
        monkeypatch.delenv(k, raising=False)
    r = engine.find('reminder_text', judge='llm')
    assert r['verdict'] == 'candidates' and any('PRO_LLM' in w for w in r['warnings'])

def test_the_kind_is_not_decided_by_words(engine):
    """A question that says 「테이블」 can still be about a test file: the candidates are not filtered by kind."""
    r = engine.find('pro_agenda_items 만들거나 쓰는 거 시험하는 파일')
    assert any(c['kind'] == 'test' for c in engine.find('test_agenda.py 시험하는 파일 테이블')['candidates'])
    assert {c['kind'] for c in r['candidates']} >= {'table'}
