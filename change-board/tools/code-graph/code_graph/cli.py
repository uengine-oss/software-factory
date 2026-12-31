"""code-graph — ask the code · spec graph.

  code-graph build  [--repo R ...] [--path DIR --name N] [--force] [--no-embed]
  code-graph update [--repo R ...] [--quiet]           # only repos whose default branch moved
  code-graph find   "<question or code fragment>" [--context <repo/change | change | repo>] [--judge none|stub|llm] [--diagram] [--md]
  code-graph query  <node> [--rel specs,code,deps,callers,tables,users,fk,cross,path] [--to NODE] [--md]
  code-graph gaps   [--repo R] [--cap C] [--limit N] [--all] [--md]
  code-graph spec-tests --trace trace.json [--file TEST ...] [--spec ID ...]    # which tests check which requirements (written facts)
  code-graph status | stop | schedule install|uninstall|status

JSON on stdout by default (--md for markdown). Exit codes: 0 ok · 1 error · 2 ambiguous node · 3 no graph yet.
"""
import argparse, json, os, sys

from . import client, pipeline, render, repos as repos_mod, schedule, store
from .paths import home

def _out(o, kind, md):
    o['_kind'] = kind
    if md:
        sys.stdout.write(render.to_md(o).rstrip() + '\n')
    else:
        o.pop('_kind', None)
        sys.stdout.write(json.dumps(o, ensure_ascii=False, indent=1) + '\n')
    if o.get('ok') is False:
        return 3 if o.get('error') == 'no-graph' else (2 if o.get('error') == 'ambiguous' else 1)
    return 0

def _no_graph(kind, md):
    return _out({'ok': False, 'error': 'no-graph', 'say': '아직 그래프가 없어요 — `code-graph build` 를 먼저 돌려 주세요(저장소 수에 따라 몇 분)'}, kind, md)

def _answer(args, payload, kind):
    """Daemon first (warm), in-process otherwise."""
    if not store.graph_file().is_file():
        return _no_graph(kind, args.md)
    if payload.get('op') == 'find' and payload.get('judge') == 'llm':
        payload['llm_env'] = {k: os.environ[k] for k in ('PRO_LLM_BASE_URL', 'PRO_LLM_API_KEY', 'PRO_LLM_MODEL', 'CG_JUDGE_TIMEOUT_S') if k in os.environ}
    r = client.call(payload, use_server=not args.no_server)
    if r is None:
        from .engine import Engine
        E = Engine.load(dense=not args.no_dense)
        op = payload['op']
        if op == 'find':
            r = E.find(payload['question'], payload.get('context'), judge=payload.get('judge', 'none'), k=payload.get('k', 12),
                       diagram=payload.get('diagram', False), llm_env=payload.get('llm_env'))
        elif op == 'query':
            r = E.query(payload['ref'], payload.get('rels'), payload.get('to'), payload.get('repo'), payload.get('limit', 12))
        elif op == 'gaps':
            r = E.gaps(payload.get('repo'), payload.get('cap'), payload.get('limit', 20), payload.get('all', False))
        else:
            r = E.status()
    return _out(r, kind, args.md)

def _repo_list(a):
    if a.path:
        return [repos_mod.adhoc(a.path, a.name, a.ref)], 'adhoc'
    rs, src = repos_mod.load_repos(a.repos_file, set(a.repo) if a.repo else None)
    return rs, src

def cmd_build(a, force_all):
    rs, src = _repo_list(a)
    if not rs:
        return _out({'ok': False, 'error': 'no-repos', 'message': f'만들 저장소가 없어요 ({src})'}, 'status', a.md)
    log = (lambda *x: None) if a.quiet else (lambda *x: print(*x, file=sys.stderr, flush=True))
    r = pipeline.run(rs, force=force_all, embed=not a.no_embed, log=log)
    if r.get('ok') is False and r.get('error') == 'busy':
        return _out(r, 'status', a.md) or 0
    r['repos_file'] = src
    if a.md:
        sys.stdout.write(f"그래프 {'새로 만듦' if r.get('changed') else '그대로'} · 노드 {r.get('nodes')} · 간선 {r.get('edges')}\n")
        return 0 if r.get('ok') else 1
    return _out(r, 'build', False)

def cmd_atlas(a):
    from . import atlas, repos
    r = repos.adhoc(a.path, a.name, a.ref)
    if a.commit:
        r['commit'] = a.commit
    meta = atlas.export(r, a.out, gh=a.gh, log=(lambda *x: None) if a.quiet else (lambda *x: print(*x, file=sys.stderr, flush=True)))
    print(json.dumps(meta, ensure_ascii=False))
    return 0 if all(p['ok'] for p in meta['parts'].values()) else 1

def cmd_spec_tests(a):
    from .relate import spec_tests
    with open(a.trace, encoding='utf-8') as f:
        tr = json.load(f)
    print(json.dumps({'ok': True, 'commit': tr.get('commit'), 'links': spec_tests(tr, a.file, a.spec)}, ensure_ascii=False))
    return 0

def main(argv=None):
    p = argparse.ArgumentParser(prog='code-graph', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='cmd', required=True)
    def common(sp):
        sp.add_argument('--md', action='store_true', help='markdown')
        sp.add_argument('--no-server', action='store_true', help='answer in-process (no warm daemon)')
        sp.add_argument('--no-dense', action='store_true', help='skip the embedding channel')
    def bld(sp):
        sp.add_argument('--repo', action='append', help='repo short name (repeatable; default: all enabled repos in repos.json)')
        sp.add_argument('--path', help='one ad-hoc repo instead of repos.json'); sp.add_argument('--name'); sp.add_argument('--ref', help='with --path: git ref (default: default branch)')
        sp.add_argument('--repos-file')
        sp.add_argument('--no-embed', action='store_true'); sp.add_argument('--quiet', action='store_true'); sp.add_argument('--md', action='store_true')
    b = sub.add_parser('build'); bld(b); b.add_argument('--force', action='store_true')
    u = sub.add_parser('update'); bld(u)
    at = sub.add_parser('atlas', help='one repository -> the documents of the dashboard 「아키텍처」 screen'); at.add_argument('--path', required=True); at.add_argument('--name', required=True)
    at.add_argument('--ref'); at.add_argument('--commit'); at.add_argument('--gh', help='owner/name on GitHub'); at.add_argument('--out', required=True); at.add_argument('--quiet', action='store_true')
    f = sub.add_parser('find'); f.add_argument('question'); common(f)
    f.add_argument('--context'); f.add_argument('--judge', default='none', choices=['none', 'stub', 'llm']); f.add_argument('-k', type=int, default=12)
    f.add_argument('--diagram', action='store_true')
    q = sub.add_parser('query'); q.add_argument('node'); common(q)
    q.add_argument('--rel', help='comma list'); q.add_argument('--to'); q.add_argument('--repo'); q.add_argument('--limit', type=int, default=12)
    g = sub.add_parser('gaps'); common(g)
    g.add_argument('--repo'); g.add_argument('--cap'); g.add_argument('--limit', type=int, default=20); g.add_argument('--all', action='store_true')
    st = sub.add_parser('spec-tests', help='test <-> requirement, from a trace.json made by `atlas`'); st.add_argument('--trace', required=True)
    st.add_argument('--file', action='append', help='only this test file (repeatable)'); st.add_argument('--spec', action='append', help='only this spec id (repeatable)')
    s = sub.add_parser('status'); common(s)
    sub.add_parser('stop')
    sc = sub.add_parser('schedule'); sc.add_argument('action', choices=['install', 'uninstall', 'status']); sc.add_argument('--every', type=int, default=60)
    sc.add_argument('--print', dest='dry', action='store_true')
    a = p.parse_args(argv)
    if a.cmd == 'build':
        return cmd_build(a, a.force)
    if a.cmd == 'update':
        return cmd_build(a, False)
    if a.cmd == 'atlas':
        return cmd_atlas(a)
    if a.cmd == 'spec-tests':
        return cmd_spec_tests(a)
    if a.cmd == 'find':
        ctx = None
        if a.context:
            ctx = a.context      # parsed against the graph by the engine
        return _answer(a, {'op': 'find', 'question': a.question, 'context': ctx, 'judge': a.judge, 'k': a.k, 'diagram': a.diagram}, 'find')
    if a.cmd == 'query':
        return _answer(a, {'op': 'query', 'ref': a.node, 'rels': a.rel.split(',') if a.rel else None, 'to': a.to, 'repo': a.repo, 'limit': a.limit}, 'query')
    if a.cmd == 'gaps':
        return _answer(a, {'op': 'gaps', 'repo': a.repo, 'cap': a.cap, 'limit': a.limit, 'all': a.all}, 'gaps')
    if a.cmd == 'status':
        if not store.graph_file().is_file():
            return _no_graph('status', a.md)
        return _answer(a, {'op': 'status'}, 'status')
    if a.cmd == 'stop':
        print('멈췄어요' if client.stop() else '돌고 있는 것이 없어요')
        return 0
    if a.cmd == 'schedule':
        if a.action == 'install':
            print(schedule.install(a.every, a.dry))
        elif a.action == 'uninstall':
            print(schedule.uninstall())
        else:
            print(json.dumps(schedule.status()))
        return 0

if __name__ == '__main__':
    sys.exit(main())
