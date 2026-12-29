"""The last stage: a model reads the question and a short list of candidate cards and picks one, or asks back.

Model settings come only from the environment: PRO_LLM_BASE_URL (OpenAI-compatible, e.g. a LiteLLM gateway),
PRO_LLM_API_KEY, PRO_LLM_MODEL. Nothing here reads a .env file. Without them, StubJudge stands in (recall only).
"""
import json, os, time, urllib.request

from .mask import mask

SYSTEM = """너는 코드 · 스펙 지식 그래프의 「엔터티 인식」 판정자다.
사람(제품 책임자)이 질문에 코드 조각이나 정황을 던졌다. 아래 후보 노드 가운데 사람이 가리키는 노드를 고른다.
- 후보는 함수 · 메서드 · 클래스 · 파일 · 시험 파일 · DB 테이블 · 스펙(capability) · 요구(requirement) · 시나리오 · change(지난 요청/작업) 이다.
- 질문이 지난 문제 · 요청 · 고친 일을 말하면 change 가, 기능의 약속을 말하면 requirement 가, 코드가 있는 곳을 물으면 함수 · 파일이, 저장하는 곳을 물으면 테이블이 답일 때가 많다. 이것은 참고일 뿐이고 질문 전체의 뜻으로 판단한다.
- 코드 조각이 있으면 그 조각을 품은 함수(또는 메서드 · 클래스)를 고른다.
- 맥락(context)에 사람이 지금 보고 있는 change · 저장소가 있으면 같은 이름이 여럿일 때 그 맥락에 맞는 것을 고른다.
- 둘 이상이 똑같이 그럴듯하고 질문 · 맥락으로 가를 수 없으면 고르지 말고 되묻는다(decision=ask). 되물을 때는 후보 2~4개를 options 에 넣고, 사람이 고르기 쉬운 짧은 한국어 질문을 question 에 쓴다.
- 맞는 후보가 없으면 decision=none.
JSON 한 개만 답한다: {"decision":"pick|ask|none","pick":<후보 번호 또는 null>,"options":[<후보 번호>...],"confidence":0.0~1.0,"question":"되묻는 말 또는 빈 문자열","why":"한 줄"}"""

def card(I, nid, idx):
    G = I.G
    n = G.nodes[nid]
    k = n['kind']
    head = f"[{idx}] {k} · {n['repo']} · "
    if k in ('function', 'method', 'class'):
        body = [l.strip() for l in n['doc'].split('\n')[1:] if l.strip()][:5]
        links = _links(I, nid)
        return head + f"{n['name']} · {n['path']}:{n.get('line')}\n    " + '\n    '.join(x[:110] for x in body) + (f'\n    이어진 것: {links}' if links else '')
    if k in ('file', 'test'):
        links = _links(I, nid)
        syms = n['doc'].split('symbols:')[-1].split()[:10]
        return head + f"{n['path']} · 기호: {' '.join(syms)}" + (f'\n    이어진 것: {links}' if links else '')
    if k == 'table':
        users = sum(1 for d, rel, _ in I.adj.get(nid, ()) if rel == 'uses_table')
        return head + f"테이블 {n['name']} · 정의 {n['path']}:{n.get('line')} · 쓰는 곳 {users}"
    if k == 'change':
        req = n['doc'].split('\n', 2)[-1].replace('\n', ' ')[:220]
        return head + f"change {n['name']} ({n.get('status')} {n.get('date') or ''}) 「{n.get('title')}」\n    {req}"
    if k == 'requirement':
        return head + f"스펙 {n.get('cap')} · 요구 「{n['name']}」\n    {n['doc'].split(chr(10), 1)[-1][:200].replace(chr(10), ' ')}"
    if k == 'scenario':
        return head + f"스펙 {n.get('cap')} · 시나리오 「{n['name']}」"
    if k == 'capability':
        return head + f"스펙 {n['name']} 「{n.get('title')}」"
    return head + n['name']

def _links(I, nid, k=3):
    out = []
    for d, rel, conf in sorted(I.adj.get(nid, ()), key=lambda x: -x[2]):
        dn = I.G.nodes[d]
        if dn['kind'] in ('change', 'requirement', 'capability', 'table') and rel != 'contains':
            out.append(f"{dn['kind']} {dn['name'][:40]}")
        if len(out) >= k:
            break
    return ' · '.join(dict.fromkeys(out))

class StubJudge:
    """Recall-only stand-in: take the top candidate; ask back when the top two are too close (a structural margin, no meaning)."""
    name = 'stub'
    def __init__(self, margin=0.0):
        self.margin = margin
    def decide(self, I, question, context, cands):
        if not cands:
            return {'decision': 'none', 'pick': None, 'options': [], 'ms': 0}
        if len(cands) > 1 and self.margin > 0 and cands[1][1] >= cands[0][1] * (1 - self.margin):
            return {'decision': 'ask', 'pick': None, 'options': [c[0] for c in cands[:3]], 'ms': 0}
        return {'decision': 'pick', 'pick': cands[0][0], 'options': [], 'ms': 0}

class LLMJudge:
    name = 'llm'
    def __init__(self, k=12, timeout=None, env=None):
        env = env if env is not None else os.environ
        timeout = timeout or int(env.get('CG_JUDGE_TIMEOUT_S') or os.environ.get('CG_JUDGE_TIMEOUT_S') or '30')
        self.base = env['PRO_LLM_BASE_URL'].rstrip('/')
        self.key = env['PRO_LLM_API_KEY']
        self.model = env['PRO_LLM_MODEL']
        self.k, self.timeout = k, timeout
        self.usage = {'prompt': 0, 'completion': 0, 'calls': 0}

    def decide(self, I, question, context, cands):
        cands = cands[:self.k]
        cards = mask('\n'.join(card(I, nid, i + 1) for i, (nid, _) in enumerate(cands)))   # keys · mail · phones never leave the machine
        ctx = json.dumps(context or {}, ensure_ascii=False)
        user = f"질문:\n{mask(question)}\n\n맥락: {ctx}\n\n후보:\n{cards}"
        body = {'model': self.model, 'temperature': 0, 'max_tokens': 1200,
                'messages': [{'role': 'system', 'content': SYSTEM}, {'role': 'user', 'content': user}]}
        t = time.time()
        req = urllib.request.Request(self.base + '/chat/completions', data=json.dumps(body).encode(),
                                     headers={'Content-Type': 'application/json', 'Authorization': f'Bearer {self.key}'})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                resp = json.loads(r.read())
        except Exception as e:     # no answer: fall back to asking with the top three (never a silent guess)
            return {'decision': 'ask', 'pick': None, 'options': [c[0] for c in cands[:3]], 'ms': int((time.time() - t) * 1000),
                    'error': str(e)[:200]}
        ms = int((time.time() - t) * 1000)
        u = resp.get('usage') or {}
        self.usage['prompt'] += u.get('prompt_tokens', 0); self.usage['completion'] += u.get('completion_tokens', 0); self.usage['calls'] += 1
        text = (resp.get('choices') or [{}])[0].get('message', {}).get('content') or ''
        try:
            a = json.loads(text[text.index('{'): text.rindex('}') + 1])
        except Exception:
            return {'decision': 'ask', 'pick': None, 'options': [c[0] for c in cands[:3]], 'ms': ms, 'error': 'unparsable', 'raw': text[:300]}
        def at(i):
            try:
                return cands[int(i) - 1][0]
            except Exception:
                return None
        out = {'decision': a.get('decision'), 'pick': at(a.get('pick')) if a.get('pick') is not None else None,
               'options': [x for x in (at(i) for i in a.get('options') or []) if x], 'confidence': a.get('confidence'),
               'question': a.get('question'), 'why': a.get('why'), 'ms': ms}
        if out['decision'] == 'pick' and not out['pick']:
            out['decision'] = 'none'
        return out
