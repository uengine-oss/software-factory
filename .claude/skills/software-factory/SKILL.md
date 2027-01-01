---
name: software-factory
description: >
  소프트웨어 공장을 연다 — 설치돼 있으면 곧바로 다시 띄우고(재시작), 처음이면 설치한다. 이 작업 공간(Claude Code 로 일하는 법 템플릿)을 처음 설치하거나 다시 맞추는 절차 — 필수(준비물 · 기본 설치 · 저장소 · 수집기 ·
  대시보드 · 역할 · 첫 요청 연습)를 `install/setup.sh` 로 차례로 안내하고, 구글 시트 · 음성 · 영상 · 운영 반영 · CS 는 나중에 켤 것으로 나눈다.
  단계마다 「사람이 할 일」과 「Claude 가 할 일」을 나누고, 여러 번 돌려도 이미 된 것은 건너뛴다. "초기 설정 해 줘", "설치해 줘", "셋업",
  "소프트웨어 공장 실행해", "소프트웨어 공장 열어 줘", "소프트웨어 공장 설치해 줘", "소프트웨어 공장 다시 시작해 줘", "재시작", "처음 설정", "환경 점검", "doctor", "소프트웨어 공장 연결", "change 보드 연결", "수집기 다시 올려", "시트 다시 연결", "운영 반영 켜 줘", "/software-factory" 같은 요청에 쓴다.
---

# 소프트웨어 공장 열기 — 설치 혹은 재시작(software-factory)

“공장돌려”로 CS 연동판을 시작할 때는 [factory-start](../factory-start/SKILL.md)의 CS 절차만 따른다. “CS돌려”는 이웃 cs-assistant의 cs-start, “AI CTO 켜 줘 · AI CTO 돌려”는 아래 15대로 이 저장소의 AI CTO를 켠다(CS 연동판에서 이웃 폴더 ai-cto를 이미 쓰고 있으면 그쪽의 ai-cto-start). 해당 요청으로 일반 공장의 설치나 재시작을 수행하지 않는다.

## 열기 — 설치와 재시작이 하나

「소프트웨어 공장 실행해」(또는 「설치해 줘」 · 「다시 시작해 줘」)라는 말을 받으면 먼저 `bash install/doctor.sh --quick` 으로 어디까지 됐는지 본다.

**운영체제** — macOS · Linux · WSL2 · Windows 에서 같은 절차다. 다른 것은 셋뿐이다(자세히: `docs/windows.md` · 튜토리얼 1 · 2장).
- 파이썬 명령: 맥 · 리눅스 `python3`, Windows 는 `python`(또는 `py -3`). 아래의 `python3 …` 는 Windows 에서 `python …` 으로 바꿔 부른다.
  `bash install/*.sh` · `.claude/tools/change/*.sh` 는 Windows 에서도 Git Bash 로 그대로(알아서 python 을 고른다).
- 1분마다(7): `schedule.py install` 이 맥 launchd · 리눅스 systemd 사용자 타이머(없으면 crontab) · Windows 작업 스케줄러를 고른다.
- Windows 에서 Git Bash 가 없으면(PowerShell 만) 1 은 `powershell -ExecutionPolicy Bypass -File install\install.ps1`, 점검은 `install\doctor.ps1`.
  change 도구(.sh) · 감시 · 훅은 Git Bash 가 있어야 하므로 사람에게 Git for Windows 설치(`winget install Git.Git`) 또는 WSL2 를 권한다.

## 초기 설정 안내 — `install/setup.sh` 하나로

「소프트웨어 공장 설치해 줘」를 받으면 이 차례로 한다. **묻지 않고 시작한다** — 필수 단계에는 모두 기본값이 있다.

1. `bash install/setup.sh`(Windows PowerShell 만: `python install\setup.py`) — 필수 8단계 가운데 무엇이 됐고 지금 할 일이 무엇인지 본다. 아무것도 바꾸지 않는다.
2. `bash install/setup.sh go` — 사람이 할 일에 닿을 때까지 기본 설치 · 연습용 저장소 · 수집기 · 대시보드를 차례로 한다. 이미 된 것은 건너뛴다.
   멈추면 화면에 나온 「할 일」을 하고 같은 명령을 다시 돌린다.
3. 감시를 켠다(`change-board` 스킬 1절). headless(`claude -p`)면 `watch.sh --once`.
4. 사람에게 짧게 알린다: 된 것 · 대시보드가 열렸다는 것 · **지금 할 일 하나**(왜 · 무엇을 · 어떻게 확인 · 안 되면). 단계 표 전체를 늘어놓지 않는다.
5. **첫 요청 연습**: 대시보드 「새 요청」에 적을 글을 그대로 알려 준다(`setup.sh` 가 찍는다). 사람이 보내면 감시로 받아 change 로 만들고 → 구현 · 시험 → 검수 요청까지 한다.
   사람이 Accept 를 누르면 「종료」가 되는 것까지 함께 본다. 연습은 `practice` 저장소에서만 하고 영상 · 스펙 검토는 붙이지 않는다.
6. 연습이 끝나면 실제 저장소의 폴더 경로를 받아 `bash install/setup.sh repo <경로>` 로 등록한다.
7. 나중에 해도 되는 것은 `bash install/setup.sh later` 로 이름만 알린다. 사람이 고른 것만 켠다.

| 필수 | 누가 | 기본값 | 확인 |
|---|---|---|---|
| 1 준비물 | 사람(로그인) · Claude(설치 명령 안내) | — | `setup.sh` 1 이 [됨] |
| 2 기본 설치 | Claude | 영상 도구 · 코드 그래프는 받지 않음 | 메모리 · .env · 상태 폴더 |
| 3 저장소 등록 | Claude | 연습용 저장소 `practice` | 대시보드 저장소 목록 |
| 4 수집기 | Claude | 1분마다 · 이름 `local.changeboard.<폴더>` | 스냅숏이 5분 안 |
| 5 대시보드 | Claude | 이 컴퓨터에서만 · 포트 4310 부터 | 브라우저에 보드 |
| 6 역할 | — | 이 컴퓨터를 쓰는 사람이 PO · UI/UX · 아키텍트 | 단추를 누를 수 있음 |
| 7 첫 요청 연습 | 사람(보내기 · Accept) · Claude(만들기) | 「hello.py 인사」 | 카드가 「종료」 |
| 8 내 저장소 등록 | 사람(경로) · Claude | 약칭은 폴더 이름 | 대시보드 저장소 목록 |

나중(켜지 않아도 요청 → 구현 → 검수 → 병합이 모두 된다): 구글 시트 · 로그인 / GitHub / 음성 · 나레이션 / 영상 / 운영 반영 / CS · 영업 / 코드 그래프 / 조사 에이전트 /
아키텍처 화면 / 자동 채점 / 진행 훅 / 회사 값. 아래 「자세한 단계」에서 고른 것만 한다.

**이미 설치됨**(`setup.sh` 의 1~6 이 [됨]) → **다시 켜기**만 한다. 묻지 않는다.
  1. `bash install/setup.sh go` — 멈춘 수집기 · 대시보드를 다시 켠다.
  2. 이 작업 공간의 감시가 없으면 켠다(`bash .claude/tools/change/check.sh` 의 첫 줄). 「잇지 않은 새 요청」이 있으면 그것부터 처리한다.
  3. 짧게 보고: 수집기 · 감시 · 대시보드 주소, 남은 할 일. 구글을 연결한 곳이면 배포판 주소도.

저장소를 받는 한 줄(사람이 터미널에, 또는 Claude 창에 붙여 넣어도 됨):
`git clone https://github.com/uengine-oss/software-factory.git && cd software-factory && claude "소프트웨어 공장 설치해 줘"`

## 자세한 단계

아래는 단계마다의 자세한 방법이다. 필수 단계는 `setup.sh` 가 하므로, 여기는 **막혔을 때**와 **나중에 켤 것**을 할 때 본다.
전체 점검은 `bash install/doctor.sh`. 몇 번을 다시 돌려도 이미 된 것은 그대로 둔다.

## 늘 지키는 것

- **사람만 할 수 있는 일은 대신하지 않는다**: 구글 OAuth 클라이언트 만들기와 로그인 「허용」, GitHub 로그인, 비밀번호 · API 키 입력,
  회사 값과 역할(누가 PO 인지) 정하기. 무엇을 어디서 누르는지 정확히 안내하고 기다린다.
- **시트 주소 · ID는 출력하지 않는다.** 설치 · 재시작 보고는 연결 여부만 쓴다. 사람이 시트를 열어 달라고 하면 `python3 install/open-sheet.py`로 브라우저에서만 연다. 녹화 중에는 시트를 열지 않는다.
- **값은 출력하지 않는다.** `.env` 는 읽지 않는다(설정이 막아 둠). 설정값은 `python3 install/envset.py NAME=값` 으로만 쓰고(이름과 결과만 찍힘),
  비밀값(KEY · TOKEN · SECRET · PASS)은 이 도구도 받지 않는다 — 사람이 `.env` 를 직접 연다. 토큰 파일(설정 폴더)도 열어 보지 않는다.
- **덮어쓰지 않는다**: `.env` 의 값 · `repos.json` · `owners.json` · 시트는 있으면 그대로 둔다. 바꾸라고 할 때만 바꾼다(`envset.py --replace`).
- **다른 작업 공간의 수집기를 건드리지 않는다.** 한 맥에 작업 공간이 여럿이면 `CHANGEBOARD_LABEL` · 상태 · 설정 폴더가 저마다 달라야 한다
  (기본값이 이미 작업 공간마다 다르다 — `<작업 공간>/.change-board/`, `local.changeboard.<폴더 이름>`).

## 단계 — 누가 무엇을

필수: 0 · 1 · 3 · 7 · 8(이 컴퓨터의 대시보드). 나머지는 그 기능을 쓸 때만. **구글(5 · 6)은 필수가 아니다** — 여럿이 함께 보거나 파일 · 음성을 첨부할 때 연결한다.

| 단계 | 사람 | Claude | 확인(doctor 줄) |
|---|---|---|---|
| 0 지금 상태 | 이 폴더에서 처음 `claude` 를 열 때 「신뢰」를 선택함(선택하지 않으면 프로젝트 권한 허용 줄이 무시됨) | `bash install/doctor.sh --quick` 을 실행해 결과를 표로 요약 | 전체 · 신뢰 |
| 1 기본 설치 | — | `bash install/install.sh`(영상을 안 쓰면 `--no-video`) | 메모리 · .env · 준비물 |
| 2 회사 값 | 회사 이름 · GitHub 조직 · 도메인 · 제품 저장소 · 결정 기록 저장소 등을 정해 알려 줌 | `install/values.txt` 를 쓰고 `fill-placeholders.py` 로 확인 → 바꾸기 | 자리표시자 |
| 3 지켜볼 저장소 | 어떤 저장소(로컬 경로 · 원격 유무)인지 알려 줌 | `repos.json` 고치기 · 저장소마다 `openspec init --tools claude` | 저장소 |
| 4 보드 설정값 | (다른 폴더 · 라벨을 원하면 알려 줌) | `envset.py` 로 `CHANGEBOARD_*` | 폴더 · 라벨 · 도메인 |
| 5 구글 연결 | Cloud 콘솔에서 API 켜기 · 데스크톱 앱 OAuth 클라이언트 JSON 내려받기 · 브라우저에서 「허용」 | `auth.py login` 을 띄우고 기다림 → `auth.py status` | 구글 연결 · 토큰 갱신 |
| 6 역할 · 시트 | PO · UI/UX · 아키텍트 계정을 정함, 뒤에 시트 「역할」 탭에서 체크를 고침 | `owners.json` 쓰기 → 첫 수집 회차(시트를 만든다) | 역할 · 시트 |
| 7 1분마다 | — | `schedule.py install` → `status` | 주기 실행(맥 launchd · 리눅스 systemd 타이머/crontab · Windows 작업 스케줄러) · 스냅숏 |
| 8 대시보드 | 웹 OAuth 클라이언트 ID 만들기 · 올릴 곳(회사 사이트 등) 정하고 올리기 승인 | 미리 보기판 빌드 · 열어 보기, 배포판 빌드 · 시험 | 대시보드 |
| 9 GitHub | `gh auth login`(원격 저장소를 쓸 때) | `gh auth status` 확인 | GitHub |
| 10 비밀값 | `.env` 를 직접 열어 나레이션 키 등 넣기(쓰는 기능만) | 이름만 안내 | .env 비밀값 |
| 11 마무리 | — | `bash install/doctor.sh` → 남은 [실패] · [사람] 을 보고 | 합계 |
| 12 운영 반영(선택) | Accept 로 내보낼 것(운영 SQL · 회사 사이트 · 배포 PR · 대시보드)을 정함. 운영 SQL 이면 DB 콘솔에 로그인한 Chrome 을 띄워 둠 | `install/deploy.example.json` → `<설정 폴더>/deploy.json`(쓰는 칸만) | 운영 반영 |
| 13 추가 연구(선택) | Gemini 딥리서치 웹 방식을 쓰면 `CHROME_DEBUG_PORT` 의 Chrome 에 구글 로그인 | `envset.py TECH_SPIKE_ROOT=<저장소 밖 폴더>`(필요하면 `GEMINI_AUTHUSER`) | 추가 연구 |
| 14 코드 · 스펙 그래프(선택) | — | `bash install/install.sh --with-code-graph`(Windows `install\install.ps1 -WithCodeGraph`) — 가상 환경 · Graphify · 첫 그래프 · 한 시간마다 갱신 | 코드 그래프 |

## 0. 지금 상태 — Claude

```bash
bash install/doctor.sh --quick
```

[통과] 인 단계는 건너뛴다. [실패] 는 내가 고칠 수 있는 것, [사람] 은 사람에게 안내할 것이다. 결과를 단계 표로 짧게 보여 준다.

「파이썬」 [경고](PATH 의 python3 가 plistlib — pyexpat 을 못 읽음, Homebrew 파이썬과 시스템 libexpat 이 어긋난 맥에서 나온다)면 맥 전체의 파이썬을
고치는 일은 사람에게 맡기고(`brew reinstall python@3.x` 등), 그동안 이 작업 공간 명령은 되는 파이썬(`/usr/bin/python3` 등)으로 돌린다.
수집기는 맥에서 원래 `/usr/bin/python3` 로 돈다(`schedule.py install` 만 되는 파이썬으로 실행 — `/usr/bin/python3 change-board/collector/schedule.py install`). 리눅스 · Windows 는 install 을 돌린 그 파이썬(Windows 는 옆의 pythonw.exe)으로 돈다.

## 1. 기본 설치 — Claude

```bash
bash install/install.sh            # 준비물 점검 · 메모리 씨앗 복사(있는 파일은 그대로) · 실행 권한 · .env · .change-board/ · repos.json
```

- `--user`(사용자 범위 스킬 연결)는 사람이 원할 때만. 다른 프로젝트의 같은 이름 스킬과 섞일 수 있다.
- 준비물이 없으면(openspec · node 등) 설치 명령을 알려 준다. `npm i -g @fission-ai/openspec@1.3.1` 처럼 사용자 범위 설치는 사람에게 묻고 한다.

## 2. 회사 값 — 사람이 정하고 Claude 가 넣는다

`install/checklist.md` 의 표에서 지금 필요한 것만 묻는다(한 번에 한 메시지로): 회사 이름 · GitHub 조직 · 회사 도메인(Google Workspace) ·
작업 폴더 · 제품 저장소 이름 · 결정 기록 저장소. 나머지(영상 · 운영 · 모델)는 그 기능을 쓸 때 채워도 된다 — doctor 가 [경고]로 남긴다.

```bash
cp -n install/values.example.txt install/values.txt     # 있으면 그대로
# install/values.txt 에 받은 값을 쓴다(비밀값은 쓰지 않는다)
git add -A && git commit -m "자리표시자 바꾸기 전"          # 되돌릴 자리(이미 깨끗하면 건너뜀)
python3 install/fill-placeholders.py install/values.txt           # 바꿀 곳만 보기
python3 install/fill-placeholders.py install/values.txt --write   # 바꾸기
```

## 3. 지켜볼 저장소 — 사람이 알려 주고 Claude 가 쓴다

`change-board/collector/repos.json`(`CHANGEBOARD_REPOS` 가 있으면 그 파일 — 커밋하지 않음)에 저장소마다 한 줄:

```json
{"short": "app", "repo": "<owner>/<name> 또는 null", "paths": ["<로컬 클론 경로>"]}
```

- `short` = change key 앞부분(영문 소문자 · 숫자 · -). `repo` 가 null 이면 원격 없는 저장소 — PR 없이 로컬 main 으로 병합한다.
- 견본의 자리표시자 줄은 지우거나 `"enabled": false` 로 둔다(자리표시자가 남으면 doctor 가 [실패]).
- 저장소에 `openspec/` 이 없으면 `cd <저장소> && openspec init --tools claude` 를 실행한다. 작업 트리에는 **커밋된 것만** 보이므로
  빈 폴더를 유지하는 뼈대(`openspec/specs/.gitkeep` · `openspec/changes/archive/.gitkeep`)와 생성된 파일을 main 에 커밋한다.
  원격이 없는 저장소는 그 자리에서 커밋하고 알린다. 원격 저장소는 올릴 내용을 보여 주고 사람의 승인을 받아 올린다(doctor: 「openspec/ 뼈대가 커밋되어 있지 않음」).

## 4. 보드 설정값 — Claude

기본값으로 충분하면 건너뛴다. 바꿀 때만:

```bash
python3 install/envset.py CHANGEBOARD_SHEET_TITLE="<회사> 소프트웨어 공장" CHANGEBOARD_DOMAIN=<회사 도메인 또는 빈칸>
python3 install/envset.py CHANGEBOARD_STATE_DIR=<폴더> CHANGEBOARD_CONFIG_DIR=<폴더> CHANGEBOARD_REPOS=<파일> CHANGEBOARD_LABEL=<라벨>
python3 install/envset.py --check CHANGEBOARD_DOMAIN CHANGEBOARD_CLIENT_ID     # 있음 · 비어 있음 · 자리표시자만 보임
```

- `CHANGEBOARD_DOMAIN` 이 비면 시트 · 첨부를 공유하지 않는다(나만 봄). 회사 계정끼리 보려면 도메인을 넣는다.
- 이미 다른 작업 공간에서 구글 토큰을 만들어 둔 사람이면 `CHANGEBOARD_SOURCE_CRED_DIR=<그 설정 폴더>` — 그 폴더는 읽기만 하고,
  갱신한 토큰은 이 작업 공간 설정 폴더에 사본으로 둔다. 그러면 5 를 건너뛴다.

## 5. 구글 연결 — 사람이 「허용」, Claude 는 띄우고 확인

사람에게 이대로 안내한다:

1. Google Cloud 콘솔(console.cloud.google.com) → 프로젝트 하나(없으면 새로) → 「API 및 서비스」 → **Google Sheets API** · **Google Drive API** 사용.
2. 「OAuth 동의 화면」: 회사 Workspace 면 사용자 유형 「내부」. 개인 계정이면 「외부」 + 시험 사용자에 본인.
3. 「사용자 인증 정보」 → 「OAuth 클라이언트 ID 만들기」 → 유형 **데스크톱 앱** → JSON 내려받기 → 그 파일 경로를 알려 줌.

경로를 받으면 내가 띄운다(백그라운드 — 사람이 브라우저에서 「허용」을 누를 때까지 최대 5분 기다린다):

```bash
python3 change-board/collector/auth.py login --client-json <내려받은 JSON 경로>    # 찍힌 주소를 사람에게 그대로 전한다
python3 change-board/collector/auth.py status                                         # 「있음 · 갱신 토큰 있음 · 범위 맞음」
```

받는 범위는 `drive.file`(이 앱이 만든 파일만) · `spreadsheets` 두 개다. 토큰은 설정 폴더 `token.json`(0600)에만 있다.

## 6. 역할 · 시트 — 사람이 역할을 정하고 Claude 가 만든다

1. PO(Accept · 보류 · 버림 · proposal 승인 · spec 승인) · UI/UX(spec 승인 — spec 은 비즈니스 쪽인 PO 나 UI/UX 가운데 한 사람이면 됨) · 아키텍트(design 승인)를 누가 맡는지 계정(메일)을 받는다. 한 사람이 셋 다여도 된다.
2. 설정 폴더에 `owners.json` 이 없을 때만 쓴다(메일 주소는 출력 · 커밋하지 않는다):
   ```bash
   python3 - <<'EOF'
   import json, os, sys
   sys.path.insert(0, "change-board/collector")
   from changeboard import config
   config.ensure_dirs()
   p = config.owners_file()
   if os.path.exists(p):
       print("owners.json 이 이미 있음(그대로)")
   else:
       json.dump({"owners": ["<계정 1>", "<계정 2>"]}, open(p, "w")); os.chmod(p, 0o600); print("owners.json 씀")
   EOF
   ```
3. 첫 수집 회차 — 시트가 없으면 `CHANGEBOARD_SHEET_TITLE` 제목으로 만들고, 「역할」 탭을 owners.json 계정마다 세 역할 체크로 한 번 채운다:
   ```bash
   python3 change-board/collector/collect.py --gh-now --print
   bash install/doctor.sh --quick | grep -A1 "시트"        # 연결 여부만 확인(주소는 출력하지 않는다)
   ```
4. 사람에게: 「시트 「역할」 탭에서 사람마다 맡을 역할만 체크로 남겨 주세요. 그 뒤로는 탭이 기준이에요.」

## 7. 1분마다 — Claude

```bash
python3 change-board/collector/schedule.py install     # 이 컴퓨터에 맞는 주기 실행을 쓰고 올린다(다시 돌려도 됨 — 새로 씀). .env 의 CHANGEBOARD_* 가 작업 환경으로 옮겨진다
python3 change-board/collector/schedule.py status      # 올라감 · 스냅숏 나이 · 시트 연결 여부
```

| 운영체제 | install 이 올리는 것 | 사람에게 알릴 것 |
|---|---|---|
| macOS | launchd(`~/Library/LaunchAgents/<라벨>.plist`) | — |
| Linux · WSL2(systemd 켬) | systemd 사용자 타이머(`~/.config/systemd/user/<라벨>.timer`) | 로그아웃 뒤에도 돌리려면 `loginctl enable-linger $USER`(선택). WSL 은 창을 모두 닫으면 멈춤 |
| Linux · WSL2(systemd 없음) | crontab 한 줄(`# changeboard:<라벨>`) | cron 데몬: `sudo service cron start`(WSL 은 창을 열 때마다 — 또는 `/etc/wsl.conf` 에 systemd=true) |
| Windows(PowerShell) | 작업 스케줄러(이름 = 라벨, pythonw 라 창 없음) | 로그온한 동안만 돈다 |
| 주기 실행이 없음(컨테이너 등) | install 이 실패로 알림 | 창을 열어 둔 동안만 `schedule.py loop`, 또는 cron 설치 |

쓸 내용만 보려면 `install --print`, 방법을 정하려면 `--via launchd|systemd|cron|schtasks`. 옛 이름 `launchd.py` 도 같은 명령이다.
2분쯤 뒤 `schedule.py status` 로 스냅숏이 새로 생겼는지 본다.

## 8. 대시보드

- **이 컴퓨터의 대시보드(기본 · 로그인 없음) — Claude**: 보고, 요청하고, 승인 · Accept 까지 누를 수 있다. 이 컴퓨터(127.0.0.1)에서만 열린다.
  ```bash
  python3 change-board/collector/dashboard.py open      # 켜고 브라우저로 연다. --no-browser 면 주소만(한 번 · 10분)
  python3 change-board/collector/dashboard.py status    # stop 으로 끈다. 컴퓨터를 다시 켰으면 open 을 다시
  ```
- **미리 보기판(보기만 · 로그인 없음) — Claude**: 지금 스냅숏을 한 번 구워 본다. 실제 데이터가 들어가므로 공개 위치에는 두지 않는다.
  ```bash
  python3 install/preview.py
  # 기본 8791. 충돌하면 --port <다른 포트>로 한 번 지정(이후 저장·재사용)
  ```
  이 도구는 `.change-board/preview/site`를 다시 빌드하고 포트를 저장한다. 같은 작업 공간의 서버만 재사용한다. 다른 서버가 포트를 쓰면 종료하며 임의의 빈 포트를 고르지 않는다.
- **배포판(회사 로그인) — 사람 + Claude**:
  1. 사람: Cloud 콘솔 「OAuth 클라이언트 ID 만들기」 → 유형 **웹 애플리케이션** → 「승인된 JavaScript 원본」에 대시보드를 올릴 주소(예: `https://<회사 사이트>`) → 클라이언트 ID 를 알려 줌(비밀값 아님, 비밀 키는 만들지 않는다).
  2. Claude: `python3 install/envset.py CHANGEBOARD_CLIENT_ID=<ID>` → `node change-board/dashboard/tools/build.mjs <출력 폴더> --base /change-board/`.
  3. 올리기(회사 사이트 저장소에 커밋 · 푸시 등)는 사람이 승인할 때. 올린 뒤 사람이 회사 계정으로 로그인해 보드가 열리는지 본다.
- **시험 — Claude**: `node change-board/dashboard/tools/test.mjs`(Playwright 필요 — `PLAYWRIGHT_MJS` 또는 `.claude/tools/video/node_modules`).

## 9. GitHub — 사람

원격 저장소(`repo` 가 있는 줄)를 쓰면 PR · 병합에 `gh` 가 필요하다. 사람에게: 「터미널에서 `gh auth login` 을 해 주세요(Claude Code 안이면 `! gh auth login`).」
끝나면 `gh auth status` 로 확인만 한다.

## 10. 비밀값 — 사람

쓰는 기능의 키만 사람이 `.env` 를 직접 열어 넣는다(예: 나레이션 `ELEVENLABS_API_KEY`, 녹화 시험 계정 비밀번호). 나는 이름만 알려 주고,
넣었는지는 doctor 의 「.env 비밀값」 줄(비어 있는 이름 목록)로만 본다.

## 11. 마무리 — Claude

```bash
bash install/doctor.sh
```

보고: 단계 표(누가 · 무엇을 · 결과), 시트 연결 여부, 남은 [실패] · [사람] 과 그 안내, 그리고 다음 한 걸음 —
「이제 채팅으로 요청하면 change 가 돼요(`change-board` 스킬). 회차를 시작할 때 감시를 띄워요: `bash .claude/tools/change/watch.sh`.
제가 하기 전에 승인이 필요한 일은 대시보드 「승인 요청」(`ask.sh`)으로, 답만 하면 되는 질문은 「질문」(`qa.sh`)으로 올려요.」

## 12. 운영 반영(선택) — 켜면 Accept 가 곧 운영 반영 승인

처음에는 꺼져 있다(이 맥의 설정 `<설정 폴더>/deploy.json` 이 없음). 꺼져 있으면 Accept 는 병합 · archive 만 한다.
운영 SQL · 사이트 올리기 · 배포는 `service-deploy` 절차대로 채팅에서 승인을 받는다. change 폴더에 `deploy.json`(반영 항목)이 있는
change 의 Accept 만 「실패: 반영 준비 — 설정 없음(…)」으로 멈춘다(archive · 병합 전 — 아무것도 바꾸지 않음). 나중에 켜도 된다.

켜기(사람이 「운영 반영 켜 줘」라고 할 때):
1. 사람: Accept 로 내보낼 것을 정한다 — 운영 SQL(어느 저장소 · 어느 DB 프로젝트), 회사 사이트 저장소 push, 배포 매니페스트 PR, 대시보드. 쓰는 것만 고른다.
2. 사람: 운영 SQL 을 쓰면 운영 SQL 전용 Chrome 을 원격 디버깅 포트(`.env` 의 `CHROME_DEBUG_PORT`)로 띄우고 DB 콘솔에 직접 로그인해 둔다.
   비밀번호는 사람이 넣는다. 그 Chrome 이 꺼져 있거나 로그인이 풀리면 Accept 는 병합 전에 멈춘다(병합하지 않음).
3. Claude: 예시를 설정 폴더로 복사하고, 사용하는 칸만 남겨 값을 넣는다(이 파일은 커밋하지 않는다 — 비밀값은 없다).
   ```bash
   cp install/deploy.example.json "<설정 폴더>/deploy.json"     # 설정 폴더 = doctor 「폴더」 줄
   ```
   - `prod_sql`: repos.json 약칭마다 `project_ref`. `cdp`: 2 의 Chrome 주소(`http://127.0.0.1:$CHROME_DEBUG_PORT` — 세션 훅이 `.env` 설정값을 Bash 에 넘기므로 `.env` 를 열지 않는다. 자리표시자를 채웠으면 예시에 이미 들어 있다). 도구는 `.claude/tools/run_prod_sql.py`(`sql_runner` 로 바꿈), 파이썬은 수집기의 것(`sql_python` — playwright 가 있어야 함).
   - `homepage.repo`: 회사 사이트 저장소를 받아 둔 폴더. 수집기는 그 저장소에 자기 작업 트리(`<상태 폴더>/deploy/homepage`)를 따로 만들어 쓰고, 메인 체크아웃은 건드리지 않는다.
   - `dashboard`: 보드 대시보드를 change 로 고쳐 Accept 때 함께 올리려면 설정한다(client_id 는 `.env` 의 `CHANGEBOARD_CLIENT_ID`). 그 저장소의 repos.json 항목에 `"dashboard": "change-board/dashboard"` 를 더한다.
   - `k8s_repos`: Accept 때 함께 병합할 배포 매니페스트 PR 의 저장소(허용 목록). 비우면 k8s PR 항목은 멈춘다.
4. `bash install/doctor.sh` 의 「운영 반영」 줄이 [통과] 인지 본다.
5. 사람에게: 「이제 Accept 가 곧 운영 반영 승인이에요. 작업자가 change 폴더에 deploy.json 을 쓰면 대시보드 Accept 창에 나갈 것이 보여요.」

끄기: `<설정 폴더>/deploy.json` 을 지운다(다른 이름으로 옮겨도 됨). 약속은 `change-board/docs/CONTRACT.md` 「운영 반영」.

## 13. 추가 연구(선택) — 설계가 미덥지 않을 때

대시보드 「추가 연구」(design 검토 단계부터)나 채팅 「기술 검증해 줘」를 받으면 `tech-spike` 스킬이 독립 조사 · 아주 작은 프로토타입 ·
벤치로 「가능 / 조건부 가능 / 불가」를 change 폴더 `research/` 에 남긴다. 쓰기 전에 한 번:

```bash
python3 install/envset.py TECH_SPIKE_ROOT=<저장소 밖 폴더>     # 스파이크 저장소 자리(git 작업 트리 안이면 연구가 멈춤)
bash install/doctor.sh --quick | grep -A1 "추가 연구"
```

- Gemini 딥리서치는 `.env` 에 `GEMINI_API_KEY`(유료)가 있으면 API 로, 없으면 `CHROME_DEBUG_PORT` 의 Chrome(사람이 구글에 로그인해 둠)에서
  내 탭 하나로 한다. 둘 다 없으면 그 갈래만 「못 함」으로 두고 나머지 갈래(웹 검색 · 오픈소스 · codex 반대 의견)는 그대로 한다.

## 14. 코드 · 스펙 그래프(선택) — 코드 · 구조 질문에 근거를 붙여 답하려고

`change-board/tools/code-graph/` 가 코드(Graphify) × OpenSpec 스펙 × DB 테이블 그래프를 이 컴퓨터 안에만 만든다(비공개 저장소도 읽지만 밖으로 올리지 않는다). 3 의 `repos.json` 이 고쳐진 뒤에:

```bash
bash install/install.sh --with-code-graph        # Windows PowerShell: install\install.ps1 -WithCodeGraph (모델 없이: --code-graph-no-dense / -CodeGraphNoDense)
bash install/doctor.sh --quick | grep -A1 "코드 그래프"
```

- 하는 일: 가상 환경(`~/.cache/change-board/code-graph`, Windows `%LOCALAPPDATA%\change-board\code-graph`) · Graphify · (선택) 다국어 임베딩 모델 bge-m3(약 2.2GB) · 첫 그래프 · 한 시간마다 `code-graph update`(launchd · cron · 작업 스케줄러).
  디스크 수 GB · 첫 그래프는 저장소 수에 따라 몇 분 이상 걸린다 — 사람에게 알리고 켠다. 실패해도 설치는 계속되고, doctor 의 「코드 그래프」 줄은 [경고] 로만 남는다.
- 설정값(모두 선택): `CODE_GRAPH_HOME` · `CODE_GRAPH_REPOS` · `CODE_GRAPH_IDLE_S` · `CODE_GRAPH_PYTHON` · `PRO_LLM_*`(판정 모델, 비밀값 `PRO_LLM_API_KEY` 는 사람이 `.env` 에) · `CG_JUDGE_TIMEOUT_S` — `install/env.example` 에 설명이 있다.
- 끄기: `python3 change-board/tools/code-graph/bin/code-graph schedule uninstall` · 그래프를 지우려면 위 폴더를 삭제한다.

## 15. AI CTO(선택) — 말이나 글로 묻고, 영상 · 그림에 표시해 고칠 점을 보낸다

켜지 않아도 나머지는 모두 전과 같다. 사람이 「AI CTO 켜 줘」라고 하면:

1. `python3 install/ai_cto.py on` — 처음이면 `uv` 가 필요하고 약 1GB 를 받는다(몇 분). 브라우저로 `http://127.0.0.1:<번호>/` 가 열린다. 끄기 `off`, 확인 `status`. 맥과 리눅스에서 켜지고, 아직 Windows에서는 쓸 수 없다.
2. 기본은 이 컴퓨터에서만 열리고, 유료 음성 엔진을 부르지 않고, 바깥에 올리지 않는다. 글로 쓰는 것은 바로 된다. 애플 실리콘 맥에서 말로 쓰려면 `python3 install/ai_cto.py stt`(약 1.6GB).
3. 감시(`watch.sh`)를 켜 둔다. AI CTO 에서 온 줄은 `../change-board/references/ai-cto-lines.md` 대로 처리한다.
4. 실시간 대화(OpenAI · 유료) · 데모 영상 장면 사진(우리 유튜브 채널) · 드라이브 올리기는 사람이 원할 때만 `.env` 의 `VOICE_*` 로 켠다 — `change-board/voice/README.md` 「설정」. 키는 사람이 직접 넣는다.
맥에서 시험했다. 리눅스와 Windows 에서는 아직 확인하지 않았다고 알린다.

## 코드 · 구조 질문은 그래프 단서로 답한다

사람이 **코드 · 구조 · 「X 어디 있어」 · 「어느 스펙이 Y 를 다뤄」 · 「이 테이블 어디서 써」 · 스펙 ↔ 코드 ↔ 시험 갭**을 물으면(질문이 그런 뜻인지는 모델이 판단한다 — 낱말 · 정규식 규칙으로 가르지 않는다),
코드를 뒤지기 전에 먼저 코드 · 스펙 그래프를 본다(14 가 설치돼 있을 때). 아래 `code-graph` 는 `python3 change-board/tools/code-graph/bin/code-graph`(Windows `python …`)다.

1. **찾기**: `code-graph find "<사람이 한 말 그대로>" --md --diagram` — 이름 · 붙여 넣은 코드 줄 · 정황 말 모두 된다. 사람이 지금 보는 change · 저장소가 있으면 `--context <저장소/change>` 를 붙인다.
   결과는 후보 카드(종류 · 저장소 · 파일:줄 · 이어진 스펙 · change · 시험 · 테이블 · 근거 · 신뢰도)와 그림이다. **판정은 오케스트레이터가 한다** — 후보 카드를 읽고 질문에 맞는 것을 고른다.
2. **이어서 묻기**: 고른 노드로 `code-graph query <노드 id | 파일 | 함수 | 테이블 | change> [--rel specs|code|deps|callers|tables|users|fk|cross|path --to <노드>]`.
3. **갭**: 「스펙은 있는데 코드가 없는 것」 · 「시험 없는 요구」 · 「스펙 없는 코드」는 `code-graph gaps [--repo <약칭>] [--cap <스펙>]`. 갭은 **근거를 찾지 못한 후보**다 — 「빠졌다」고 단정하지 않고 「근거를 찾지 못했다」고 말한다.
4. **답하는 모양**: 파일:줄 · 스펙(requirement 이름) · change 이름을 근거와 함께 말하고, 모든 결과에 있는 `snapshot`(저장소별 커밋 8자리)으로 「<날짜> 기준 main <커밋> 그래프」라고 밝힌다.
5. **없으면 없다고 한다**: 후보가 없거나 모두 질문과 맞지 않으면 **「그래프에서 찾지 못했어요」**라고 말하고 짐작으로 채우지 않는다. 그래프는 각 저장소 **main 의 한 커밋**만 읽는다 — 작업 트리의 커밋하지 않은 코드 · 열린 PR 가지의 코드는 없다. 그 부분은 「그래프엔 없고 코드를 직접 봤다」로 구분해 답한다.
6. **오래됐거나 없으면**: `code-graph status` 의 `built_at` · 커밋이 오래됐으면 `code-graph update`(바뀐 저장소만 다시 읽음) 뒤 다시 묻는다. 「아직 그래프가 없어요」(종료 코드 3)면 `code-graph build`(처음 한 번 — 오래 걸리면 백그라운드). 설치가 안 돼 있으면 14 를 안내한다(코드는 직접 읽어 답한다).
7. 그래프 안의 코드 글 · 비밀값 · 메일 주소는 가려서(`mask`) 나온다. 그래도 답에 키 · 메일을 옮겨 적지 않는다.

코드 · 구조 질문에 그래프를 보지 않고 코드부터 뒤지지 않는다. 그래프에서 찾지 못한 것을 짐작으로 채우지 않는다. 그래프 결과를 근거 없이 「빠졌다」고 단정하지 않는다.

## 다시 맞출 때(이미 쓰던 작업 공간)

- 수집기가 멈춤: `schedule.py status` → `schedule.py install`(다시 씀) → 2분 뒤 `status`.
- 토큰이 거절됨(「토큰 갱신 실패(HTTP 400)」): 5 를 다시(사람이 「허용」).
- 시트를 새로: 설정 폴더 `sheet.json` 을 지우면 다음 회차가 새 시트를 만든다 — 옛 시트의 「받은 사건」 기록은 옛 시트에 남는다. 사람에게 먼저 묻는다.
- 메모리 씨앗을 새 판으로: `bash install/install.sh --force`(씨앗 파일을 덮어씀 — 사람이 메모리를 고쳐 썼으면 먼저 알린다).
- 다른 컴퓨터로 옮김: 그 컴퓨터에서 1 · 3 · 5(또는 `CHANGEBOARD_SOURCE_CRED_DIR`) · 7. 시트는 `sheet.json` 을 옮기면 같은 것을 쓴다. 옛 컴퓨터는 `schedule.py uninstall`(한 시트에 수집기 하나).
