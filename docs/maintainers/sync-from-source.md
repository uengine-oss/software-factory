# 원본에서 다시 맞추기(관리자용)

이 템플릿은 원본 회사가 실제로 쓰는 작업 공간에서 떼어 와 일반화한 것이다. 원본이 자라면 아래 표의 짝끼리 다시 맞춘다.
원본은 읽기만 하고, 템플릿 쪽에서 「일반화한 곳」을 다시 적용한다. 고친 뒤에는 맨 아래 「맞춘 뒤 확인」을 모두 돌린다.

## 짝 — 원본 → 템플릿

| 원본(원본 작업 공간 기준) | 템플릿 | 가져오는 법 |
|---|---|---|
| change 보드 저장소 main(`collector/` · `dashboard/` · `docs/CONTRACT.md` · `tools/*.py`) | `change-board/` (`tools/` 포함, `dashboard/shots/` 는 빼고) | 지난 기준 커밋과의 3-way 병합(아래 「다시 맞추는 법」) → 충돌난 곳과 새 파일에 「change 보드 — 일반화한 곳」 다시 적용 |
| `~/.claude/tools/change/new-change.sh` · `review-request.sh` · `attach.py` · `transcribe.py` | `.claude/tools/change/` | 복사 → 「change 도구 — 일반화한 곳」 다시 적용 |
| `~/.claude/tools/change/ask.sh` · `qa.sh`(보드 v1.8 — 원본은 보드 저장소 `tools/ask.py` · `qa.py` 를 절대 경로로 부르는 두 줄) | `.claude/tools/change/ask.sh` · `qa.sh` | 템플릿에서 새로 씀 — `_env.sh` 를 source 하고 `change-board/tools/ask.py` · `qa.py` 를 부름 |
| change 보드 저장소 `voice/`(AI CTO) | `change-board/voice/` | 위와 같은 3-way 병합. 공개 판은 비공개 저장소의 `replace-public.json` 을 먼저 거친다(회사 이름 · 채널 · 캐릭터 이름). 빼는 파일은 `maintainers/sync-map.json` 의 `exclude` |
| `~/.claude/tools/change/watch.sh` 의 `vfmt()`(음성 줄) | `.claude/tools/change/watch.sh` 의 `vfmt()` | 함수째 옮긴다. 「· 붙인 것:」 줄과 `review-feedback` 경로는 템플릿 쪽을 남긴다. `change-board/voice/tests/test_grounded.py` 가 꼴을 지킨다 |
| (원본에 없음) | `install/ai_cto.py` · `change-board/voice/voicefront/wsenv.py` · `change-board/voice/README.md` · `docs/tutorial/14-ai-cto.md` | 템플릿에서 새로 씀 — 켜기 · 끄기 · 기본값(엔진 없음 · 이 컴퓨터에서만 · 올리지 않음) |
| `~/.claude/skills/tech-spike/`(보드 v1.8 「추가 연구」) | `.claude/skills/tech-spike/` | 복사 → 「tech-spike — 일반화한 곳」 다시 적용 |
| (원본에 없음) | `.claude/tools/change/_env.sh` · `watch.sh` | 템플릿에서 새로 씀 — 원본 감시 스크립트(작업 보드 시절)를 change 보드 `inbox.jsonl` · `collector.log` 용으로 |
| 원본 오케스트레이터가 따르는 절차(메모리 · 대화로 굳어진 것) | `.claude/skills/change-board/` | 템플릿에서 새로 씀 — 원본 메모리 change-first-requests · change-review-roles · merge-on-review 를 절차로 |
| (원본에 없음) | `.claude/skills/software-factory/` · `install/setup.py` · `install/doctor.py` · `doctor.sh` · `envset.py` | 템플릿에서 새로 씀 |
| `~/.claude/skills/feature-ship-studio` · `screen-review-ship` · `worktree-cleanup` · 그 밖의 스킬 | `.claude/skills/<같은 이름>/` | 본문을 견주어 바뀐 절만 옮긴다(회사 값 → `<YOUR_…>`, 작업 보드 · 시트 흐름 → change 흐름) |
| 원본 자동 메모리(`~/.claude/projects/<원본 작업 공간>/memory/*.md`) | `.claude/memory/` | 일하는 규칙만 골라 일반화 — 날짜 · 회사 · 제품 · 사람 이름을 빼고 사용자 말은 「사람이 정한 규칙」 꼴로, 그 회사의 사건 · 결정 번호 · 유튜브 ID 는 빼고 `MEMORY.md` 색인을 고친다 |
| 공개 교재 「일하는 방식」(https://www.uengine.org/docs/ai-dev-pipeline/) | `docs/tutorial/` | 복사하지 않는다 — 이식 튜토리얼은 따로 쓰고, 자세한 설명은 링크로 |

### change 보드 — 일반화한 곳

| 곳 | 원본 | 템플릿 |
|---|---|---|
| `collector/changeboard/config.py` 머리 | 상태 · 설정 폴더가 홈 아래 고정 경로, 라벨 · 시트 제목 · 도메인이 원본 회사 값 | `load_workspace_env()` 로 작업 공간 `.env` 의 `CHANGEBOARD_*` 를 읽고, 기본값은 모두 `<작업 공간>/.change-board/{state,config}`, `LABEL` = `local.changeboard.<작업 공간 폴더 이름>`, `SHEET_TITLE` 기본 「change 보드」, `DOMAIN` 기본 없음, `SOURCE_CRED_DIR` · `TOOLS_DIR` 추가 |
| `collector/changeboard/sheet.py` | 시트 ID 를 손으로 준비 | 첫 회차에 `config.SHEET_TITLE` 로 시트를 만든다. `TokenStore` 는 `SOURCE_CRED_DIR` 의 토큰을 설정 폴더로 한 번 복사한 뒤 거기서만 갱신. `domain_edit_sync` 는 도메인이 없으면 한 번 알리고 건너뜀 |
| `collector/launchd.py` | 라벨 고정 | `config.LABEL`, plist 환경에 `CHANGEBOARD_*`(비밀값 이름 빼고) · PATH(openspec · gh · git · node 폴더) |
| `collector/auth.py` | 없음(원본은 작업 보드 시절 도구의 토큰을 씀) | 새로 씀 — 설치형 앱 OAuth(PKCE, 127.0.0.1 빈 포트), `login` · `status` |
| `collector/repos.json` | 원본 회사 저장소 목록 | `repos.example.json`(자리표시자) — `repos.json` 은 커밋하지 않음 |
| `collector/tests/*` | 원본 회사 저장소 이름 · 도메인 · 경로 | `example-org/notes-app` · `example.com` · `notes`, `helpers.py` 가 `CHANGEBOARD_ENV_FILE=/dev/null` 로 작업 공간 `.env` 를 막음, 스크립트 경로는 `config.TOOLS_DIR` |
| `dashboard/tools/build.mjs` | 도메인 · 클라이언트 ID · 시트 ID 기본값이 원본 회사 값 | `--domain` > `CHANGEBOARD_DOMAIN`, `--client-id` > `CB_CLIENT_ID` > `CHANGEBOARD_CLIENT_ID`, 시트 ID 는 설정 폴더 `sheet.json`, 미리 보기판은 공개 위치(`*.github.io` · CNAME)에서 멈춤 |
| `dashboard/tools/deps.mjs` | 없음(Playwright · mermaid 경로가 원본 맥의 고정 경로) | 새로 씀 — `PW` · `PLAYWRIGHT_MJS` · `MERMAID_JS` > `.claude/tools/video/node_modules` > `dashboard/node_modules` |
| `dashboard/tools/test.mjs` · `shoot.mjs` | 고정 경로 · 원본 도메인 | `deps.mjs` 사용, 도메인 `example.com`, 로컬 mermaid 가 없으면 요청을 그대로 보냄 |
| `collector/changeboard/deployplan.py` · `deploys.py`(v1.6 운영 반영) | 운영 SQL 도구 · SQL 을 돌릴 Chrome 주소 · k8s 허용 목록의 기본값이 원본 맥 값, 실패 글에 원본 Chrome 포트 · DB 콘솔 이름 | 기본 도구 = 작업 공간 `.claude/tools/run_prod_sql.py`, `cdp` 는 이 맥 설정에만 둠(기본 없음), `k8s_repos` 기본 비어 있음, 대시보드 client_id 기본 `CHANGEBOARD_CLIENT_ID`. **이 맥 설정(`<설정 폴더>/deploy.json`)이 없으면 운영 반영은 꺼짐** — 반영 항목이 있는 Accept 만 「실패: 반영 준비 — 설정 없음(…)」으로 멈춤. 글은 「SQL 실행 Chrome(cdp)」 · 「DB 콘솔」 |
| `collector/changeboard/actions.py` `Ops.mut_prod_sql` | `[python, 도구, 파일, ref]`(원본 도구는 플래그 없이 실행) | 템플릿 도구 꼴 `… <파일> <ref> --approved` + 환경 `CHROME_DEBUG_PORT`(cdp 의 포트) — 대시보드 Accept 가 그 승인 |
| `collector/tests/test_deploys.py` · `test_deploy_precheck.py` | 원본 Chrome 포트 · DB 콘솔 · 워크플로 · 도메인 · k8s 저장소 이름, review-request.sh 를 원본 맥 경로에서 찾음 | `cdp 127.0.0.1:9400` · 「DB 콘솔」 · `app-build-and-deploy` · `corp.example` · `example-org/app-k8s`, 경로는 `config.TOOLS_DIR`. 더한 시험: 설정 없음 멈춤 · 설정 없이 항목 없는 Accept 는 병합 · cdp 없음 · 도구를 부르는 꼴 · client_id 를 `.env` 에서 |
| `dashboard/tools/test.mjs`(v1.6 시험) | 원본 도메인 메일 · DB 콘솔 폴더 이름 | `tester@example.com` · `db/migrations/` |
| `docs/CONTRACT.md` | 원본 저장소 · 사람 · 경로 예시 | `app/add-trash-bin` · `example-org/notes-app` · 상태/설정 폴더 · 라벨 일반화, 머리에 이 문서 안내. 「운영 반영」 절은 이 맥 설정을 `<설정 폴더>/deploy.json`(모양 `install/deploy.example.json`)으로, 「처음에는 꺼져 있다」 단락을 더함 |
| `README.md` | 원본 맥 기준 | 설정 표 · 명령으로 다시 씀 |

| `collector/changeboard/config.py` `LAUNCHD_LABEL`(v1.8) | `com.<원본 회사>.changeboard.collector` 고정 | `LAUNCHD_LABEL = LABEL`(작업 공간 라벨) — `launchd.py` 도 이것을 쓴다 |
| `collector/changeboard/queues.py` · `queuecli.py` · `tools/*.py`(v1.8 · v1.8.1) | 머리 주석의 상태 폴더가 홈 아래 고정 경로, 예시 key 가 원본 저장소 약칭, kickstart 라벨이 원본 값 | 「상태 폴더」 · `<작업 공간>/.change-board/state` · `app/…` · `<config.LAUNCHD_LABEL>` |
| `collector/tests/test_queues.py` · `test_sheet.py` · `test_marketing.py` | 원본 저장소 약칭 · 원본 도메인 · 원본 라벨 · 원본 사이트 주소 | `notes/…` · `example.com` · `config.LAUNCHD_LABEL` · `app-tutorial` |
| `dashboard/tools/test.mjs` · `example.mjs`(v1.7 ~ v1.9 시험) | 원본 도메인 메일(`tester@` · `architect@` · `reviewer@`) · `hd`, 보관본 경로가 원본 상태 폴더 | `example.com`, `~/work/.change-board/state/discarded/…` |
| `docs/CONTRACT.md`(v1.7 ~ v1.9 절) | 머리 판 · 정보 탭 예시 저장소 · 시트 ID 자리 · 상태 폴더 · kickstart 라벨 · 보관본 경로가 원본 값 | 판은 그대로 올리고 머리 안내 유지, 예시 `app=example-org/notes-app …`, `<상태 폴더>/discarded/…`, `<CHANGEBOARD_LABEL>`. accept 줄의 「설정 없음(…)」 문구 · 「역할」 절의 `CHANGEBOARD_DOMAIN` 일반화는 템플릿 쪽을 남긴다 |

### 설치 결함 수정(2026-12-14) — 다음 동기화 때 보존

- `collector/changeboard/privacy.py` · `runner.Log` · `sheet.py` · `collect.py` · `launchd.py`: 일반 출력과 로그에서 시트 주소를 숨긴다. 예전 로그를 `status`로 보여 줄 때도 가린다.
- `dashboard/tools/build.mjs`: 시트 ID를 오류와 성공 출력에 넣지 않는다.
- `dashboard/app.js`: 빈 상태를 그릴 때 열 너비를 한 열로 초기화한다. 대시보드 시험은 PC · 휴대폰의 가운데 정렬과 넘침도 확인한다.
- `install/placeholders.py`: doctor와 치환 도구가 파일 범위를 공유한다. `.env` · 상태 · 설명용 견본 · 시험 파일은 제외한다.
- `install/preview.py`: 작업 공간별 포트를 저장하고 같은 작업 공간의 서버만 재사용한다. `install/open-sheet.py`는 시트 주소를 출력하지 않고 브라우저로 연다.
- `install/doctor.py` · `doctor.sh` · `software-factory`: 정상 파이썬으로 점검을 계속할 수 있으면 시스템 파이썬 문제는 [경고]다. 재시작 보고도 시트 연결 여부만 쓴다.
- 설치 회귀 검사: `python3 -m unittest discover -s install/tests -v`(가상 데이터와 임시 로컬 HTTP 서버만 사용).

### 운영체제별 실행(2026-12-19) — 원본과 글자까지 같은 파일 · 같은 고침

원본 보드 change `factory-cross-platform`(가지 `feat/factory-cross-platform`)에서 만든 고침을 사본에 그대로 옮겼다. **아래 일곱 파일은 원본과 글자까지 같아야 한다**
(사본 쪽 일반화는 `config.py` 가 맡는다 — 라벨 `config.LAUNCHD_LABEL` · 경로 `config.STATE_DIR` …). 원본을 고치면 복사하고, 사본에서 고치면 원본에도 같은 고침을 낸다.

| 파일 | 하는 일 |
|---|---|
| `collector/changeboard/filelock.py` | 파일 잠금 — POSIX `fcntl.flock` · Windows `msvcrt.locking`(첫 1바이트), 잠금 파일은 `a+` 로 연다 |
| `collector/changeboard/scheduler.py` | 1분마다 — macOS launchd · Linux systemd 사용자 타이머(없으면 crontab) · Windows 작업 스케줄러(XML · pythonw · `run`), 깨우기 명령(`kick_cmd`), `describe()`(doctor 가 씀) |
| `collector/changeboard/privacy.py` | 화면 · 로그의 구글 문서 주소 가림(원본에도 넣음 — `status` 가 시트 주소를 찍지 않게) |
| `collector/changeboard/textio.py` | Windows 에서 stdout · stderr 를 UTF-8 로 · 하위 파이썬에 `PYTHONUTF8` · 읽는 중인 파일 바꾸기를 잠깐 되풀이(`changeboard/__init__.py` 가 한 번 부름 — 맥 · 리눅스는 그대로) |
| `collector/schedule.py` | 명령 `install [--via …] [--print] · uninstall · status · run [--env …] · loop` |
| `collector/launchd.py` | 옛 이름 — 같은 명령(`plist_dict` 도 그대로) |
| `collector/tests/test_scheduler.py` | 위 넷의 시험(가짜 crontab · 가짜 msvcrt · 다른 프로세스 잠금) |

같은 고침을 그 자리에 다시 적용한 곳(파일 전체는 원본과 다르다):

- `fcntl` 쓰는 곳 → `filelock`: `runner.run_once`(회차 잠금) · `queues.locked` · `events.ActionsLock` · `discard.collector_lock`(원본은 `issues` · `scout` · `tools/scout/run.py` 도).
- 깨우기 → `scheduler.kick_cmd`: `queues.kickstart`(원본은 `scout.kick` 도). crontab 은 깨우지 않고 「1분 안에 저절로」.
- `actions._local_check`: `git merge-tree --write-tree --quiet` 가 129(git 2.38 · 2.39 는 `--quiet` 를 모름)면 `--quiet` 없이 다시, 그래도 129 면 「git 2.38 이상이 필요함」.
- `discard.Procs`: `ps` · `lsof` 가 없는 리눅스는 `/proc`(명령줄 · cwd · 열린 파일)로. Windows 는 볼 수 없어 지우지 않는다(그대로).
- `gitlocal.list_worktrees` · `discard` 작업 트리 목록: 경로를 `os.path.normpath`(Windows 의 `C:/…` → `C:\…`). `sheet.short_path` · `deployplan._home`: `os.sep` 도.
- `discard` 되살리기 안내 · doctor 안내 글: `scheduler.py_cmd()`(Windows `python`).
- (2026-12-29 Windows CI) 모델을 부르는 도구: 환경 만들기를 `judge.clean_env` 하나로(조사 `tools/scout/run.py` · 아키텍처 `atlas.py` 가 `pwd` 를 쓰지 않게), 명령 글 나누기를 `judge.split_cmd` 로(역슬래시 경로), `tools/constitution.py` 의 change 폴더 찾기에 `os.sep`. 시험은 `helpers.stop_group` · `helpers.BASH` 를 쓰고, 권한 비트와 진행 훅은 Windows 에서 보지 않는다(훅을 설치하지 않으므로). `textio.patient_replace()` 가 `os.replace` 를 잠깐 되풀이한다 — 대시보드가 읽는 동안 수집기가 같은 파일을 바꿔 쓰는 경우. 진행 보고와 inbox 의 줄 덧붙이기는 `filelock.appending()` 으로 차례를 세운다(Windows 의 `O_APPEND` 는 나뉘어 돌아 함께 쓰면 줄이 사라진다).
- (2027-01-01 AI CTO 가지의 CI) `recall.lock` 을 `filelock.held` 로(`fcntl` 을 맨 위에서 읽지 않게) · `recall.save` 는 LF · `judge.Asker.ask` · `briefmake.run` · `tools/recall.py` 의 하위 프로세스 글은 UTF-8 ·
  `tools/briefing.py` 의 부하는 `load()`(Windows 에는 `os.getloadavg` 가 없음), `uninstall` 은 맥에서만 · `briefvoice._wait`(Windows 는 다른 스레드의 `shutdown` 으로 기다리던 읽기가 깨지 않음) ·
  `tools/congestion.py` 는 `resource-watch.py` 가 없는 판에서 잠금을 빈 것으로 봄(사본에는 그 파일을 넣지 않는다) · `code_graph/affected.py` 의 모듈 경로는 `posixpath` · `bin/affected-tests` 는 Windows 에서 UTF-8 모드로.
  AI CTO 앞단(`voice/voicefront/`)은 `fcntl` 을 그대로 쓴다 — Windows 에서는 켜지 않는다(`install/ai_cto.py` 가 받기 전에 알린다).
- (Windows CI 가 찾은 것 — 공개 저장소 PR #1) `changeboard/__init__.py` 가 `textio.utf8_stdio()` 를 부름 · `gh` 는 `shutil.which("gh")`(actions · github) ·
  `gitlocal.read_text` 가 CRLF 를 LF 로 · record.md 경로는 `os.path.normpath`(events · queues) · record.md · 승인 요청 줄은 `newline="\n"` · 운영 SQL 사본은 `newline=""` ·
  openspec 출력의 CRLF 를 LF 로 · `discard.fkey`(긴 경로 머리) · `PathIndex` · 명령줄 경로는 `os.path.isabs` · `discard.tilde` · `sheet.short_path` 는 `/` 로 보임.
  사본에만: `install/placeholders.py` 의 상대 경로를 `/` 로 견줌 · 진입 스크립트(claude_paths · envset · fill-placeholders · preview · transcribe)의 UTF-8 출력 ·
  `_py.sh`(Windows 는 python3 를 늘 `-X utf8` 로) · review-request.sh 의 보이는 경로 `/` · 시험(`helpers.BASH` · `write_exe` · `write` 는 LF · 권한 비트는 POSIX 만).
- 시험: `helpers.TempEnv` 가 리눅스에서 「systemd 로 올라 있다」고 친다(`scheduler.installed_via`) · `test_queues` 의 깨우기 명령은 `scheduler.kick_cmd` 와 견줌 ·
  `test_runner` 잠금은 `filelock` · `test_deploys` 의 대시보드 빌드 둘은 `node` 가 있을 때만 · `test_discard.RealProcsTest`(진짜 프로세스 — 맥 lsof · 리눅스 /proc).

같은지 보기(원본 보드 저장소를 `SRC` 로):

```bash
SRC=<원본 보드 저장소>
for f in collector/changeboard/filelock.py collector/changeboard/scheduler.py collector/changeboard/privacy.py collector/changeboard/textio.py \
         collector/schedule.py collector/launchd.py collector/tests/test_scheduler.py; do
  cmp -s "$SRC/$f" "change-board/$f" || echo "다름: $f"
done
```

사본에만 있는 운영체제별 설치 · 점검: `.gitattributes` · `install/claude_paths.py`(자동 메모리 폴더) · `install/pick-python.sh` · `install/pick-python.ps1` ·
`install/install.ps1` · `install/doctor.ps1` · `.claude/tools/change/_py.sh`(Git Bash 에서 python3 대신) · `docs/windows.md` · `.github/workflows/cross-platform.yml`.

### tech-spike — 일반화한 곳

| 곳 | 원본 | 템플릿 |
|---|---|---|
| `SKILL.md` · 스크립트 경로 | 홈 아래 사용자 스킬 경로 | 작업 공간 기준 `.claude/skills/tech-spike/…` |
| 스파이크 자리 | 원본 작업 폴더 아래 `spikes/` | `TECH_SPIKE_ROOT`(`.env` — 예 `<YOUR_WORKSPACE>/spikes`), 비면 `~/spikes`, 앞의 `~` 는 홈으로 |
| `gemini_deep_research.py` | 원본 맥의 `.env` 경로 · 공용 Chrome 포트 고정 · 금지 포트 고정 · 계정 번호 고정 | 작업 공간 `.env`(스크립트 위치에서 거슬러 찾음) · `CHROME_DEBUG_PORT`(없고 웹 방식이 필요하면 종료 3) · `TECH_SPIKE_FORBIDDEN_PORTS` · `GEMINI_AUTHUSER`(기본 0) |
| `codex_opinion.sh` | 모델 이름 고정 | `TECH_SPIKE_CODEX_MODEL`(문서에서는 `<YOUR_POLISH_MODEL>`) |
| 「실제로 돌려 본 기록」 | 날짜 · 계정이 든 실측 기록 | 「알게 된 것」 목록(화면 위치 · 완료 신호 · 이어 받기)만 |
| `tests/` | 원본 맥 `.env` · 원본 수집기 경로를 읽을 수 있음 | 가짜 Chrome · 가짜 codex 만, 수집기는 `<작업 공간>/change-board/collector` 가 있을 때만(25개) |

### change 도구 — 일반화한 곳

| 곳 | 원본 | 템플릿 |
|---|---|---|
| 모든 도구 | 원본 맥의 고정 경로(보드 저장소 · 홈 아래 상태 폴더) | `_env.sh` 를 source — 환경 변수 > 작업 공간 `.env` 의 `CHANGEBOARD_*` · `CHANGE_*` > 기본값(`CHANGEBOARD_COLLECT` = 이 작업 공간의 `change-board/collector/collect.py`) |
| `new-change.sh` | 기준 브랜치가 늘 `origin/main` — 원격 없는 저장소에서 실패 | origin 이 있으면 fetch 뒤 `origin/HEAD`(없으면 `origin/main`), 없으면 로컬 main → master → 지금 브랜치, 기준 커밋을 확인. 첨부 공유 문구는 `CHANGEBOARD_DOMAIN`. plist 로 수집기를 찾을 때 라벨은 `CHANGEBOARD_LABEL`. 출력의 단계 이름은 약속 v1.5(「구현 중」 · 「proposal 검토」 …) |
| `review-request.sh` | 원본 main 의 archive 미리 보기 · deploy.json 사전 점검판 | 주석만 일반화 |
| `attach.py` | 작업 보드 시절 `sheet.py` 에 기대어 드라이브를 씀 | 수집기 `config` · `TokenStore` 를 쓰는 작은 Drive 클라이언트로 다시 씀(루트 폴더 「작업 요청 첨부」(`CHANGE_ATTACH_ROOT`), change 이름 하위 폴더, MD5 중복 건너뜀, 도메인이 있을 때만 보기 공유) |
| `transcribe.py` | 원본 자격 증명 폴더 | 수집기 `config` 의 `CONFIG_DIR` · `SOURCE_CRED_DIR` |

### 스킬 · 문서 — 바꾼 곳

- 뺀 것: 작업 보드 스킬(`work-board`)과 훅 세 개(UserPromptSubmit · PostToolUse · Stop). 훅은 SessionStart `load-env.sh` 하나만 남김.
- `feature-ship-studio`: 칸 2(작업 트리는 `new-change.sh` 가 만듦), 칸 5(스펙 = change 의 스펙 델타, archive 는 Accept 때), 칸 6(영상 링크 = record.md 「## 영상」), 끝(검수 요청), 원본 12-07 판의 「접수 · 병합은 change 보드로」 절(같은 뜻, 도구 경로는 `.claude/tools/change/`). `scripts/ship_check.py` 가 스펙 델타 · archive 폴더를 읽음.
- `screen-review-ship`: 녹화 한 편 = change 하나, 첨부는 `attach.py`, 스펙은 같은 change, 병합은 검수로(채팅 「병합해」면 archive 뒤 병합). 원본 12-07 판의 「접수 · 병합은 change 보드로」 절 — 새 일 / 진행 중 change 에 덧붙이기 / review-request / 에이전트는 `gh pr merge` 를 스스로 하지 않음 / Accept 밖의 일은 `ask.sh`.
- `worktree-cleanup`: 「change 보드와 함께」 절(종료 · 버림 change 의 작업 트리, 원격 없는 저장소), 설정 `repos` 에 보드 저장소들.
- 메모리: 새로 넣음 — change-first-requests · change-review-roles · merge-on-review · accept-means-deploy · simple-work-no-ceremony · merge-after-conflict-fix · change-board-loop · board-progress-updates(tasks.md 판) · tutorial-prompt-first-order. 고침 — adr-at-implementation · spec-with-design-notes · decision-log-practice · small-fixes-spec-regression · upload-media-to-drive-by-issue · where-things-live · team-profile · human-approval-gates · explain-demo-videos-always · screen-recording-review-loop. 뺌 — work-board-loop.
- `CLAUDE.md` 「한 요청이 끝나는 모습」, `README.md`, `docs/how-we-work.md` · `skills-map.md` · `skills-index.md`, `docs/tutorial/` 0~13장, `install/*`(install.sh 6단계 · env.example 의 `CHANGEBOARD_*` · checklist · values · fill-placeholders 가 `.change-board/` 를 건너뜀).

## 다시 맞추는 법(change 보드)

`maintainers/sync.py` 가 파일마다 3-way 로 합친다. 템플릿 `change-board/` = 원본의 지난 기준 커밋 + 일반화이므로, 기준과 새 판에 **같은 글자 바꾸기**를 먼저 한 뒤 합치면 일반화는 남고 원본의 새 변경만 들어온다.

```bash
python3 maintainers/sync.py --src <원본 보드 저장소> plan    # 바뀐 파일 · 새 파일 · 빼는 파일(아무것도 바꾸지 않음)
python3 maintainers/sync.py --src <원본 보드 저장소> apply   # 합치기 — 충돌은 파일 안에 표시로 남음
python3 maintainers/sync.py check                            # 남은 충돌 표시 찾기(--src 를 주면 옮긴 결과도 견준다)
#   --rules <파일> 은 여러 번 줄 수 있고 차례대로 적용한다. 지난 기준에 없던 폴더를 처음 옮길 때는 --fresh <경로>
python3 maintainers/sync.py --src <원본 보드 저장소> mark    # 끝났으면 기준 커밋을 옮김(maintainers/sync-map.json)
python3 maintainers/leakcheck.py --strict                    # 새는 값 — 회사 · 고객 · 사람 이름, 메일, 시트 · 드라이브 주소, 이 컴퓨터 경로, 키 꼴
gitleaks dir . -c .gitleaks.toml --redact                    # 비밀값 — 가림 시험의 가짜 값만 넘긴다
```

- `maintainers/sync-map.json`: 기준 커밋 · 짝 폴더 · 빼는 파일 · 글자까지 같아야 하는 파일. 원본에 새로 생긴 회사 전용 파일은 `exclude` 에 더한다.
- `maintainers/private/`(비공개 사본에만 — 공개 저장소의 `.gitignore` 에 있음): `replace.json`(원본 글자 → 일반화한 글자)과 `names.txt`(새면 안 되는 이름). **실제 이름 목록은 공개 저장소에 두지 않는다** — 목록 자체가 새는 값이다.
  이 폴더가 없으면 `leakcheck.py` 는 누구나 볼 수 있는 규칙만 보고, `--strict` 는 멈춘다.
- 허용한 것은 `maintainers/leak-allow.json` 에 까닭과 함께.

충돌은 대개 일반화한 줄과 원본이 함께 고친 줄이다 — 원본의 새 내용을 받고 그 줄에 일반화를 다시 적용한다.

## 지금 판의 기준

원본 보드 약속 v1.44(기준 커밋은 `maintainers/sync-map.json` 의 `base`). 이 판에서 템플릿만의 것으로 더한 것:

| 곳 | 원본 | 템플릿 |
|---|---|---|
| 이 컴퓨터의 대시보드 | 다른 앱에 끼워 쓰는 출처(`dashboard/local.js`) | `collector/dashboard.py` · `collector/changeboard/localdash.py` · `dashboard/localhost.js` — 구글 없이 요청 · 검수 |
| 로컬 사건 길 | PO 의 단추 여덟 가지 | 이 컴퓨터의 주인이 세 역할을 모두 맡음(`roles.LocalGate`), 새 요청 · 문서 승인까지 |
| 초기 설정 안내 | 없음 | `install/setup.py` · `setup.sh` |
| 저절로 모델을 부르는 일 | 켜져 있음 | 가치 · 예상 시간 · 질문 동기화는 `.env` 에서 켰을 때만 |
| 조사 · 점검의 제품 목록과 원칙 | 코드 안 | `<설정 폴더>/products.md` · `scout/arch-rules/example.md` · `constitutions/example.md` |
| AI CTO(`voice/`) | 회사 채널 · 실시간 엔진 · 드라이브 올리기가 켜져 있고 launchd 로 늘 돎 | 엔진 없음 · 이 컴퓨터에서만 · 올리지 않음이 기본이고, 사람이 `install/ai_cto.py on` 할 때만 돎 |
| 요청 첨부의 저절로 지우기 | 있음(다른 도구의 드라이브 연결) | 없음 — 작업 공간 밖의 연결을 쓰지 않는다 |

### 가져오지 않은 것

- AI CTO 의 얼굴 화면(`web/face/` · three.js)과 얼굴 자료, 목소리 기준 녹음과 그 녹음으로 만든 시험 소리, 현장(CS) · 영업 창구 모듈, 원본의 `voice/README.md`(새로 씀), 원본 자리 도구에 대는 패치 시험, 측정 틀의 결과. 이것을 부르던 줄은 템플릿 쪽에서만 지웠다.

- 원본 보드 저장소의 `openspec/specs/`(보드 자체의 스펙). 템플릿을 쓰는 회사가 보드를 고쳐 쓸 때 필요하면 그때 옮긴다.

## 맞춘 뒤 확인

```bash
(cd change-board/collector && python3 -m unittest discover -s tests -t tests)        # 수집기 시험(Windows 는 python — 맥 · 리눅스 · Windows 에서 각각)
node change-board/dashboard/tools/test.mjs --shots <임시 폴더>                         # 대시보드 시험(Playwright 경로는 PW · PLAYWRIGHT_MJS, mermaid 는 MERMAID_JS)
bash -n .claude/tools/change/*.sh && python3 -m py_compile .claude/tools/change/*.py install/*.py
python3 -m unittest discover -s .claude/skills/tech-spike/tests                       # 추가 연구 스크립트(가짜 Chrome · codex)
bash .claude/tools/change/ask.sh list && bash .claude/tools/change/qa.sh list           # 승인 요청 · 질문 큐(상태 폴더가 없어도 「(없음)」)
bash install/doctor.sh --quick                                                         # 템플릿 자체에서는 .env · 메모리 · 토큰 [실패]/[사람] 이 정상
```

그다음 위생 검사 — 템플릿에 원본 회사 이름 · 사람 이름 · 메일 · 원본 시트 · 드라이브 ID · OAuth 클라이언트 ID · 원본 맥 경로가 없어야 한다
(허용: 공개 교재 링크 `https://www.uengine.org/docs/ai-dev-pipeline/`). 마지막으로 새 폴더에 클론해 설치 스킬로 처음부터 돌려 본다
(`claude -p "초기 설정 해 줘"` → 채팅 요청 하나 → 검수 요청 → Accept 흉내 → 「종료」).
