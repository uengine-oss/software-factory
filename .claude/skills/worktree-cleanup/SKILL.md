---
name: worktree-cleanup
description: 병합이 끝났거나 구현이 없는 git 워크트리를 찾아 지워도 아무것도 잃지 않는 것만 지운다(git worktree remove 를 --force 없이 사용하고, 로컬 가지는 git branch -d 로 지운다). 주 체크아웃 · 변경이 있는 트리 · 올리지 않은 커밋이 있는 트리 · 다른 트리가 node_modules 를 빌려 쓰는 트리 · 프로세스나 컨테이너가 쓰는 트리 · 이틀(기본) 안에 바뀐 트리 · keep 목록에 있는 트리는 건드리지 않는다. "워크트리 정리", "작업 트리 지워", "머지된 워크트리 정리", "병합 끝난 워크트리", "디스크 정리 워크트리", "오크트리 정리", "버림 정리", "버린 작업 트리 정리", "/worktree-cleanup" 같은 요청에 쓴다(소프트웨어 공장의 「버림」 · 「종료」 change 작업 트리는 아래 「소프트웨어 공장과 함께」 절을 먼저 본다). 지운 트리를 다시 쓰려는 "워크트리 되살려" 요청에는 restore 를 쓴다.
---

# 워크트리 정리(worktree-cleanup)

병합이 끝난 워크트리와 구현이 없는 워크트리가 디스크를 차지하면 지워도 되는 것만 골라 지운다. 커밋은 모두 원격에 있으므로 트리만 없앤다. 원격 가지는 건드리지 않는다.

```
W="$CLAUDE_PROJECT_DIR/.claude/skills/worktree-cleanup/scripts/wtclean.py"
```

## 처음 한 번 — 설정

`cp scripts/config.example.json scripts/config.json`(이 스킬 폴더 기준)을 실행한 뒤 `<…>` 자리표시를 채운다.
`repos`에는 워크트리를 만드는 주 저장소(`<YOUR_WORKSPACE>/<YOUR_PRODUCT_REPO>` 등)를, `keep`에는 오래 두고 쓰는 트리를 넣는다.
자리표시가 하나라도 남아 있으면 도구가 실행을 거부한다(종료 코드 2). `config.json`은 사람마다 다르므로 git에 넣지 않는다(스킬 폴더의 `.gitignore`).
`gh auth status`가 통과해야 스쿼시 병합 여부를 판정할 수 있다.
소프트웨어 공장을 쓰면 `repos`에 보드가 지켜보는 저장소(`change-board/collector/repos.json`의 `paths`)를 모두 넣는다 — `new-change.sh`가 만드는
`<저장소>-<이름>` 작업 트리가 그 저장소들에 생긴다.

## 사용자가 「워크트리 정리」라고 하면

1. `python3 $W scan` — 읽기만 한다(원격 `git fetch`와 `gh pr list` 조회는 한다). 저장소마다 워크트리 수, 지울 대상 수와 크기, 남기는 까닭을 확인한다. 설정에 없는 저장소까지 살피려면 `--discover`를 붙인다.
2. `python3 $W clean --dry-run` — 지울 목록만 보여 준다.
3. `python3 $W clean` — 대상마다 다시 확인한 뒤 지운다. 한두 개만 지우려면 `--only <워크트리 경로>`를 쓴다(여러 번 사용 가능). 저장소 하나만 지우려면 `--repo <경로>`를 쓴다.
4. 지운 워크트리 수와 크기 합, 디스크의 남은 공간이 전 → 후로 바뀐 값, 지운 가지와 남긴 가지(이유), 남긴 워크트리(대표 까닭별 수), 「사람이 판단」할 것(PR 닫힘 · 다른 가지에 병합 · 병합 뒤 새 커밋)을 보고한다. 로그 경로도 알려 준다.

종료 코드: 0 정상 · 2 잘못된 인자 · 3 다른 실행이 잠금 보유 중 · 4 일부 대상 건너뜀(다시 확인할 때 상태가 바뀌었거나 git 이 거절함 — 다시 실행하면 그때 상태를 기준으로 판정한다).

## 소프트웨어 공장과 함께 — 「종료」 · 「버림」 change 의 작업 트리

보드 스냅숏(`<상태 폴더>/snapshot.json` — 상태 폴더는 `.env` 의 `CHANGEBOARD_STATE_DIR`, 기본 `<작업 공간>/.change-board/state`)에서
change 마다 `stage` 와 `where.worktree` · `where.branch` 를 읽는다.

```bash
python3 - "$CLAUDE_PROJECT_DIR" <<'EOF'
import json, os, sys
sys.path.insert(0, os.path.join(sys.argv[1], "change-board", "collector"))
from changeboard import config
snap = json.load(open(os.path.join(config.STATE_DIR, "snapshot.json")))
for c in snap.get("changes", []):
    w = c.get("where") or {}
    if c.get("stage") in ("종료", "버림") and w.get("worktree"):
        print(c["stage"], c["key"], w["worktree"], w.get("branch"), "미커밋", w.get("dirtyAll"))
EOF
```

- **종료**(병합 · archive 끝): 원격이 있는 저장소는 위 「사용자가 「워크트리 정리」라고 하면」 흐름이 「병합 끝」으로 지운다.
  **원격이 없는 저장소**는 이 도구가 기본 가지를 `origin/<기본 가지>`로만 판정하므로 「`origin/<기본 가지>` 가 없음」으로 남긴다 —
  `git -C <주 저장소> merge-base --is-ancestor <가지> main` 이 참이고 미커밋이 0 이면 `git -C <주 저장소> worktree remove <경로>`(`--force` 없이) 뒤 `git branch -d <가지>`.
- **버림**(PR 을 병합 없이 닫음 · proposal 거절): 수집기는 PR 만 닫고 작업 트리 · 가지는 남긴다. 이 도구에서는 「PR 닫힘(병합 없이) — 사람이 판단」으로
  남는데, 버림이 바로 그 사람의 판단이다. `python3 $W scan` 에서 남는 까닭이 「PR 닫힘」(원격 없는 저장소는 「기본 가지 없음」 · 「올리지 않은 커밋」) 뿐이고
  미커밋이 0 이면 `git -C <주 저장소> worktree remove <경로>`(`--force` 없이 — 깨끗하지 않으면 git 이 거절한다). **가지는 남긴다**(되살리기는 `restore`,
  가지를 지우는 것은 사람이 말할 때만). 변경 있음 · 쓰는 중 · 빌려 주는 곳 · 최근 바뀜처럼 다른 까닭이 함께 있으면 지우지 말고 사람에게 알린다
  (버림은 그 change 를 버린 것이지 작업 트리의 새 변경까지 버린 것이 아니다).
- 보드는 다음 회차(1분)에 작업 트리가 없어진 것을 스스로 반영한다. 따로 「정리됨」을 적지 않는다.

## 무엇을 지우나(사용자가 말한 둘)

- **병합 끝**
  - 워크트리 HEAD 가 `origin/<기본 가지>`의 조상이다(`git merge-base --is-ancestor`, fetch 먼저). detached HEAD 도 같은 기준으로 판정한다(사이트 · 녹화용 트리).
  - 스쿼시 · 리베이스 병합: `gh pr list --head <가지> --state all` 에 기본 가지로 MERGED 된 PR 이 있다. HEAD 에는 그 PR 끝 커밋(headRefOid)과 기본 가지 어디에도 없는 커밋이 하나도 없다. 병합 뒤에 새 커밋이 있으면 대상이 아니다. 같은 PR 끝 커밋이 원격 `refs/pull/<N>/head` 에 실제로 있는지도 `git ls-remote` 로 확인한다.
- **구현 없음**: 기본 가지에서 갈라진 뒤 커밋이 하나도 없다(위의 조상 판정에 해당한다). 가지 reflog 에 커밋 흔적이 없으면 「구현 없음」, 있으면 「병합 끝」으로 표시한다.
- 그 밖에는 남기고 보고한다: 병합 안 된 커밋 · PR 열림 · PR 닫힘(병합 없이, 사람이 판단) · 기본 가지가 아닌 곳에 병합(사람이 판단) · 병합 뒤 새 커밋 · detached 인데 기본 가지에 없는 커밋 · gh 조회 실패.

## 절대 지우지 않는 것(하나라도 걸리면 건너뛰고 까닭을 적는다)

- **주 체크아웃 · 저장소 경로**: `git worktree list` 의 첫 줄, config `repos` 의 경로, 서브모듈의 `core.worktree`(예: 프런트엔드를 서브모듈로 둔 저장소의 `services/frontend`), `.git` 이 폴더인 곳. 지우기 직전에도 `.git` 이 파일이고 해당 저장소의 `worktrees/` 를 가리키는지 다시 확인한다. 홈 폴더를 포함한 경로 · 너무 얕은 경로도 지우지 않는다.
- **config `keep`**: 오래 두고 쓰는 트리를 넣는다 — 예) 튜토리얼 VM 이 서빙하는 트리, 다른 트리에 node_modules 를 빌려 주는 원본 트리, 영상 녹화 전용 트리.
- **잠긴 워크트리**(`git worktree lock`), **폴더가 없는 항목**(prune 대상 — 공간을 차지하지 않는다).
- **변경 있음**: `git status --porcelain` 에 수정한 파일 · 스테이지에 올린 파일 · 추적 안 된 파일이 있다. 무시되는 파일(node_modules · `.env` 사본)은 있어도 된다. 추적 안 된 파일이 `node_modules` 링크뿐이면 변경으로 치지 않는다(아래 「함정」).
- **올리지 않은 커밋**: HEAD 의 커밋 가운데 어떤 원격 가지에도 없는 것(`git rev-list HEAD --not --remotes`). PR 병합으로 판정한 트리는 그 PR 끝 커밋까지 원격에 있는 것으로 본다.
- **빌려 주는 곳**: 다른 워크트리나 config `link_roots`(기본 홈 아래 깊이 3)의 심볼릭 링크가 이 트리 안을 가리킨다. 링크 사슬(A → B → C)은 끝까지 따라가며 거치는 트리를 모두 보호한다. 워크트리마다 깊이 3까지 확인한다. `node_modules` 는 바로 아래와 `@scope` 아래만 확인한다.
- **쓰는 중**: `lsof` 로 확인한 cwd · 열린 파일, `ps` 명령줄에 해당 경로가 있는 프로세스(LISTEN 포트도 함께 적는다). 프로세스를 확인하지 못하면 아무것도 지우지 않는다.
- **컨테이너가 씀**: `docker` 컨테이너(실행 중 · 멈춤 모두)의 bind mount 가 이 트리 안에 있다.
- **최근 바뀜**: 추적 파일 · 추적 안 된 파일의 mtime · ctime, HEAD 파일, worktree · 가지 reflog 의 마지막 시각 가운데 가장 늦은 시각이 `--idle`(기본 2일) 안에 해당한다. 다른 세션이 작업 중일 수 있다. `--idle` 은 1일보다 짧게 설정할 수 없다.
- **안에 다른 워크트리 · 저장소**가 있거나, **다른 저장소의 워크트리 안**에 있다(서브모듈 자리 — 지우면 바깥 트리가 깨진다).
- **서브모듈이 채워짐**: git 이 `--force` 없이 지우지 않으므로 미리 남길 대상으로 보고한다.
- **무시된 영상 · 소리**(`.mp4 .mov .webm .wav` …), **무시된 폴더 안의 git 저장소**: 지우면 되돌릴 수 없다. 영상은 `video-cleanup` 으로 먼저 드라이브에 올린다.

## 지우는 순서(확인된 것만)

잠금(`~/.claude/worktree-cleanup/lock`, 한 번에 하나) → `git fetch` → 전체 판정 → 대상마다 워크트리 목록 · 프로세스 · 링크 · 컨테이너를 새로 읽고 처음부터 다시 판정(HEAD · 가지가 그대로인지도 확인) → 구조 확인 → 추적 안 된 `node_modules` 링크만 떼어 냄(가리키는 곳은 그대로 둠) → `git worktree remove <경로>`(--force 없이 — 깨끗하지 않으면 git 이 거절함. 떼어 낸 링크를 되돌려 놓고 건너뛴 것으로 보고) → 로컬 가지 `git branch -d` → 워크트리를 지운 저장소마다 `git worktree prune`.

- **가지**: `git branch -d`(안전 삭제)만 쓴다. 스쿼시 병합이라 -d 가 거절하면, 그 PR 이 MERGED 이고 가지 끝이 그 PR headRefOid 와 같을 때만 `git branch -D`를 쓴다. 그 밖에 -d 가 거절하면 가지를 남기고 이유를 적는다. `main · master · develop · dev` 와 기본 가지는 지우지 않는다. 원격 가지는 건드리지 않는다.
- **크기**: 지우기 전 `du`로 확인한 크기, 지운 크기의 합, 디스크의 남은 공간 전 → 후.
- **로그**: `~/.claude/worktree-cleanup/log/<시각>.log` — 지운 워크트리마다 `@removed {저장소, 경로, 가지, HEAD 커밋, 판정, PR, 떼어 낸 링크}`, 지운 가지마다 `@branch {가지, 커밋, -d/-D}`를 기록한다. 비밀값은 쓰지 않는다.

## 되살리기 — restore

```
python3 $W restore <워크트리 경로>                 # 로그의 HEAD 커밋으로 git worktree add
python3 $W restore <워크트리 경로> --commit <SHA>   # 다른 커밋으로
```

- 가지가 남아 있고 같은 커밋을 가리키면 그 가지로 되살린다. 가지가 지워졌으면 그 커밋으로 detached 로 되살린다(가지를 다시 만들려면 `git -C <경로> switch -c <가지>`). 커밋이 로컬에 없으면 원격에서 받는다(GitHub 은 PR 커밋을 남겨 둔다).
- 떼어 냈던 `node_modules` 링크는 다시 만든다. 무시되던 파일(실제 node_modules 폴더 · `.env` 사본)은 되살아나지 않는다.
- 손으로 되살릴 때는 `git -C <저장소> worktree add <경로> <커밋>`을 쓴다.

## 설정(`scripts/config.json`)

- `repos`: 주 저장소(또는 서브모듈의 git 폴더) 목록이다. `git worktree list --porcelain` 으로 해당 저장소의 워크트리를 모두 읽는다. 예) `<YOUR_WORKSPACE>/<YOUR_PRODUCT_REPO>`(`<YOUR_GITHUB_ORG>/<YOUR_PRODUCT_REPO>`), 서브모듈이면 `<저장소>/.git/modules/<서브모듈 경로>`. `github` 를 비우면 `origin` 주소에서 읽는다. `default` 를 비우면 `origin/HEAD` 를 따른다.
- `scan --discover`: 홈 아래 깊이 3(node_modules · Library 등 제외)에서 `.git` 파일이 `gitdir: …/worktrees/…` 인 곳을 찾는다. 설정에 없는 저장소는 보고만 한다(다른 저장소의 서브모듈 등). config 에 넣을지는 사람이 정한다.
- `keep`, `idle_days`, `link_roots`, `disposable_links`(변경으로 치지 않는 추적 안 된 링크 이름, 기본 `node_modules` · `*/node_modules`), `media_ext`, `check_docker`.

## 함정

- **node_modules 링크가 「추적 안 됨」으로 보인다**: 옛 가지의 `.gitignore` 에는 `node_modules/`(끝에 /)만 있다. 이 설정은 폴더만 무시하고 링크는 무시하지 않는다. 그래서 `git worktree remove` 가 「추적 안 된 파일」이라며 거절한다. 이 도구는 해당 링크만 떼어 내고 워크트리를 지운다(로그에 대상을 적고, 거절되면 되돌린다).
- **빌려 주는 곳은 다음 실행에서 대상이 된다**: 빌려 쓰던 트리가 이번에 지워지면 다음 `clean` 에서 빌려 주던 트리도 대상이 된다(안쪽 워크트리가 지워진 바깥 트리도 마찬가지다). 한 번 더 실행한다.
- **「최근」은 파일 시각과 reflog 기록으로 본다**: `git gc` 가 reflog 파일을 다시 쓰면 `logs/HEAD` 의 mtime 이 바뀐다. 따라서 파일 mtime 대신 reflog 마지막 줄의 시각을 쓴다. index 파일 시각은 다른 도구의 `git status` 가 바꾸므로 보지 않는다.
- **쓰는 중인 트리가 많다**: 개발 서버(node · vite)가 cwd 로 쓰거나 다른 트리의 node_modules 를 거쳐 파일을 열고 있다. 서버를 끈 뒤 다시 실행한다.
- **서브모듈을 쓰는 저장소의 워크트리는 서브모듈이 채워진 경우가 많다**: git 이 `--force` 없이 지우지 않으므로 남길 대상으로 표시한다. 필요하면 사람이 `git submodule deinit` 뒤 지운다.
- **추적 안 된 파일이 하나라도 있으면 남긴다**: 여러 트리에 복사해 둔 발표 자료(`docs/*.pptx`) 사본이 그 예다. 필요한 것을 옮기거나 지운 뒤 다시 실행한다.
- 한 실측 예: 워크트리 118개(27.7 GB) 가운데 바로 지울 대상은 10개 526 MB였다. 병합은 끝났지만 「최근 바뀜」이라 남은 트리가 25개(3.8 GB)로, 이틀이 지나면 대상이 된다. 병합이 끝난 프런트 트리 10개(4.0 GB)는 모두 같은 발표 자료 사본(추적 안 됨, MD5 같음)이 있어 남았다.
- 지운 뒤에도 남은 공간이 바로 늘지 않을 수 있다(APFS 로컬 스냅숏 · Time Machine). `tmutil listlocalsnapshots /` 로 확인한다.
- `clean` 은 대상마다 프로세스 · 링크 · 컨테이너를 새로 읽고 다시 판정하므로 대상 하나에 몇 초씩 걸린다(실측 약 4초).
- `scan` 도 `git fetch` 는 한다(원격 추적 가지만 바뀐다). 빠르게 보려면 `--no-fetch --no-size`를 쓴다.
- 시계를 바꾸는 `WTCLEAN_TEST_NOW` 는 `test_mode` 가 있는 시험 설정에서만 적용된다. 실제 `config.json` 에는 `test_mode` 를 넣지 않는다.

## 시험

```
cd "$CLAUDE_PROJECT_DIR/.claude/skills/worktree-cleanup/scripts" && python3 -m unittest -v test_wtclean
```

임시 폴더에 bare 원격 + 주 저장소 + 워크트리 25개를 만든다. gh 는 가짜 함수로 바꿔 끼운다. 실제 워크트리 · 가지 · GitHub 은 건드리지 않는다. 병합 끝(병합 커밋 · 스쿼시 — -D 경로) · 구현 없음 · 병합 뒤 새 커밋 · 병합 안 된 커밋 · PR 열림 · 닫힘 · 변경 있음 · 추적 안 된 파일 · 무시된 파일만 · 빌려 주는 곳(상대 링크 · 절대 링크 · 바깥 폴더의 링크 사슬) · 최근 · keep · detached 둘 · 잠김 · 무시된 영상 · 무시된 저장소 · 쓰는 중(cwd + LISTEN · 열린 파일) · 안에 워크트리 · 서브모듈 · 주 체크아웃 · gh 실패 · 원격에 없는 PR 끝 · 잠금 · 다시 확인할 때 걸러짐 · git 거절(링크 되돌림) · `--only` · `--dry-run` · `--discover` · restore(가지 · detached · 링크)를 확인한다.
