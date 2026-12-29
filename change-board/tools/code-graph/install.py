#!/usr/bin/env python3
"""Install code-graph on this machine (macOS · Linux · Windows): a venv, Graphify, the first graph, an hourly update.

  python3 tools/code-graph/install.py                 # venv + Graphify + embedding model + first graph + hourly update
  python3 tools/code-graph/install.py --no-dense      # without the embedding model (name · code-line · BM25 channels only)
  python3 tools/code-graph/install.py --no-build      # install only (build later: code-graph build)
  python3 tools/code-graph/install.py --no-schedule   # no hourly update
  python3 tools/code-graph/install.py --repo notes --repo board   # first graph for some repos only

Everything goes under ~/.cache/change-board/code-graph (Windows: %LOCALAPPDATA%\\change-board\\code-graph) — the graph, the venv
and the model stay on this machine (private repositories are indexed here and never uploaded). Idempotent: run it again to upgrade.
Standard library only.
"""
import argparse, os, shutil, subprocess, sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):      # Windows 창의 글자 부호와 상관없이 한국어를 찍는다
    if os.name == "nt" and hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from code_graph.paths import home, venv_dir, find_repos_file   # noqa: E402

def run(cmd, **kw):
    print('  $', ' '.join(str(c) for c in cmd), flush=True)
    return subprocess.run([str(c) for c in cmd], **kw)

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--no-dense', action='store_true'); ap.add_argument('--no-model', action='store_true', help='do not download bge-m3 now (it downloads on first use)')
    ap.add_argument('--no-build', action='store_true'); ap.add_argument('--no-schedule', action='store_true')
    ap.add_argument('--repo', action='append'); ap.add_argument('--repos-file'); ap.add_argument('--every', type=int, default=60, help='update interval, minutes')
    a = ap.parse_args()
    if sys.version_info < (3, 10):
        sys.exit('Python 3.10 이상이 필요해요')
    if shutil.which('git') is None:
        sys.exit('git 이 필요해요')
    v = venv_dir()
    print(f'1/5 가상 환경 {v}')
    if not v.exists():
        v.parent.mkdir(parents=True, exist_ok=True)
        uv = shutil.which('uv')
        if (uv and run([uv, 'venv', '--python', sys.executable, v]).returncode == 0) or run([sys.executable, '-m', 'venv', v]).returncode == 0:
            pass
        else:
            sys.exit('가상 환경을 만들지 못했어요')
    py = v / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    print('2/5 Graphify · 의존 패키지(' + ('어휘 갈래만' if a.no_dense else '임베딩 포함') + ')')
    extra = '' if a.no_dense else '[dense]'
    uv = shutil.which('uv')
    spec = f'{HERE}{extra}'
    ok = run([uv, 'pip', 'install', '--python', py, '-e', spec]).returncode == 0 if uv else False
    if not ok:
        run([py, '-m', 'pip', 'install', '--upgrade', 'pip'], capture_output=True)
        if run([py, '-m', 'pip', 'install', '-e', spec]).returncode != 0:
            sys.exit('패키지를 설치하지 못했어요(위 오류 참고)')
    if not a.no_dense and not a.no_model:
        print('3/5 임베딩 모델(bge-m3, 약 2.2GB) 받기')
        code = "from sentence_transformers import SentenceTransformer as S; S('BAAI/bge-m3'); print('model ok')"
        if run([py, '-c', code]).returncode != 0:
            print('  (모델을 받지 못했어요 — 어휘 갈래만으로 동작하고, 받아지면 저절로 켜져요)')
    else:
        print('3/5 임베딩 모델 건너뜀')
    env = dict(os.environ, CODE_GRAPH_PYTHON=str(py), PYTHONPATH=str(HERE))
    launcher = [py, HERE / 'bin' / 'code-graph']
    if a.no_build:
        print('4/5 첫 그래프 건너뜀 — 나중에: code-graph build')
    else:
        rf = find_repos_file(a.repos_file)
        print(f'4/5 첫 그래프 만들기 (저장소 목록: {rf or "없음"}) — 저장소 수 · 크기에 따라 몇 분~수십 분')
        cmd = [*launcher, 'build', '--quiet'] + (['--no-embed'] if a.no_dense else []) + sum((['--repo', r] for r in a.repo or []), []) \
            + (['--repos-file', a.repos_file] if a.repos_file else [])
        popen_kw = {} if os.name == 'nt' else {'preexec_fn': lambda: os.nice(10)}
        r = run(cmd, env=env, **popen_kw)
        if r.returncode != 0:
            print('  첫 그래프를 만들지 못했어요 — 나중에 `code-graph build` 로 다시(저장소 목록은 CODE_GRAPH_REPOS 나 --repos-file)')
    if a.no_schedule:
        print('5/5 정기 갱신 건너뜀')
    else:
        print('5/5 정기 갱신(한 시간마다 `code-graph update`)')
        run([*launcher, 'schedule', 'install', '--every', a.every], env=env)
    print('\n끝났어요. 써 보기:')
    print(f'  {" ".join(str(x) for x in launcher)} status')
    print(f'  {" ".join(str(x) for x in launcher)} find "알림이 어디서 만들어져?" --md')
    return 0

if __name__ == '__main__':
    sys.exit(main())
