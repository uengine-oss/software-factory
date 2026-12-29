# 2장. 한 번에 설치하기 — 「소프트웨어 공장 설치해 줘」

> 템플릿을 받아 Claude Code를 열고 「소프트웨어 공장 설치해 줘」라고 말하면, 필수 8단계를 차례로 안내합니다. 단계마다 왜 하는지 · 무엇을 하는지 · 어떻게 확인하는지 · 안 되면 무엇을 할지 알려 줍니다. 구글 계정 연결은 필요 없습니다.

설치는 한 번에 끝나지 않아도 됩니다. 다음 날 다시 말하면 남은 단계부터 이어집니다. 설치가 끝난 폴더에서 「소프트웨어 공장 실행해」라고 하면 묻지 않고 수집기 · 감시 · 대시보드를 다시 켭니다.

## 필수 8단계와 나중에 켤 것

```bash
bash install/setup.sh          # 지금 상태와 다음 할 일 하나 — 아무것도 바꾸지 않음
bash install/setup.sh go       # 묻지 않고 할 수 있는 단계를 끝까지
bash install/setup.sh later    # 나중에 켜도 되는 것
```

`go` 를 돌리면 기본 설치 → 연습용 저장소 → 수집기 → 대시보드까지 저절로 되고, 사람이 할 일에서 멈춥니다. 이런 화면이 나옵니다.

```text
소프트웨어 공장 초기 설정 — 필수 8단계 가운데 6단계 됨

  [됨]   1. 준비물 — Claude Code(로그인됨) · git · node · openspec
  …
  [지금] 7. 첫 요청 연습 — 아직 보내지 않음
  [다음] 8. 내 저장소 등록 — 연습용 저장소만 있음

지금 할 일: 7. 첫 요청 연습 (사람)
  왜    요청 하나를 병합까지 보내 보면 흐름을 다 본 거예요.
  할 일  대시보드 「새 요청」에서 저장소 practice 를 고르고 이렇게 보낸다: …
  확인   1분 안에 「수집기가 받음」으로 바뀌고 Claude 가 change 를 만든다
  안 되면 …
```

### 첫 요청 연습

1. 대시보드에서 「새 요청」을 누르고 저장소 `practice` 를 고릅니다.
2. `setup.sh` 가 알려 준 글을 붙여 넣고 「보내기」를 누릅니다. 1분 안에 「접수」 열에 카드가 보입니다.
3. Claude가 change 를 만들어 구현하고 시험한 뒤 「검수 대기」에 올립니다. 카드를 열면 무엇을 바꿨는지 보입니다.
4. 「Accept」를 누릅니다. 3분쯤 뒤 카드가 「종료」로 가고, 연습용 저장소의 main 에 병합됩니다.
5. `bash install/setup.sh` 를 다시 돌리면 7이 [됨]이고, 마지막으로 내 저장소를 등록하라고 알려 줍니다.

요청을 만드는 것은 Claude 이므로 이 폴더의 Claude 창을 열어 둡니다. 창을 닫거나 컴퓨터를 다시 켜면 요청은 카드에 남은 채 멈춥니다. 이 폴더에서 `claude` 를 다시 열고 「소프트웨어 공장 실행해」라고 하면 남은 요청부터 이어서 처리합니다.

연습용 저장소는 `.change-board/practice` 에 있고 원격이 없어 이 컴퓨터 밖으로 나가지 않습니다. 다 봤으면 `repos.json` 에서 그 줄을 빼도 됩니다.

### 이 컴퓨터의 대시보드

`python3 change-board/collector/dashboard.py open` 으로 엽니다. 이 컴퓨터(127.0.0.1)에서만 열리고, 한 번 쓰는 주소로 들어갑니다. 요청 · 승인 · 피드백 · Accept 를 모두 누를 수 있습니다.
파일 · 음성 첨부, 휴대폰, 여러 사람의 역할은 구글을 연결해야 됩니다(4장). 컴퓨터를 다시 켠 뒤에는 「소프트웨어 공장 실행해」 또는 위 명령으로 다시 엽니다.

### 새 판 받기와 되돌리기

```bash
git -c core.fileMode=false pull      # 실행 권한만 바뀐 파일은 바뀐 것으로 보지 않음
bash install/setup.sh go             # 끝난 단계는 건너뛰고 새로 생긴 단계부터
```

`.env` · 등록한 저장소 · 요청과 기록(`.change-board/`)은 git이 추적하지 않는 곳에 있어 그대로 남습니다. 회사에 맞게 수정한 파일이 있으면 새 판을 받기 전에 커밋합니다. 예전 설치 도구가 실행 권한을 바꾼 파일이 있어, 그냥 `git pull`을 실행하면 「Your local changes … would be overwritten」 메시지와 함께 멈출 수 있습니다.

되돌리려면 `git -c core.fileMode=false checkout <앞 판>`으로 이전 판으로 옮긴 뒤 `python3 change-board/collector/schedule.py install`을 실행합니다. 설정과 기록은 남습니다. 다만 2026-12-21까지의 판에는 초기 설정 안내와 이 컴퓨터의 대시보드가 없어, 해당 판에서는 구글 시트를 연결해야 화면을 볼 수 있습니다.

그만 쓸 때는 `python3 change-board/collector/schedule.py uninstall`로 정기 실행을 내리고 `python3 change-board/collector/dashboard.py stop`으로 대시보드를 끕니다. 설정과 기록은 지워지지 않으며, `bash install/setup.sh go`를 다시 실행하면 이어서 쓸 수 있습니다.

## ① 말로 시키기

### 템플릿 받기 — 한 줄로

받기부터 「설치해 줘」까지 한 줄입니다. 터미널이 낯설면 Claude 창에 이 줄을 그대로 붙여 넣어도 됩니다.

```bash
git clone https://github.com/uengine-oss/software-factory.git && cd software-factory && claude "소프트웨어 공장 설치해 줘"
```

처음 열면 Claude Code가 이 폴더를 신뢰할지 묻습니다. 허용해야 프로젝트 설정(`.claude/settings.json`의 SessionStart 훅과 권한)이 적용됩니다.

### 운영체제별 순서

한 줄 설치는 macOS · Linux · WSL2 터미널에서 그대로 됩니다. Windows 는 WSL2 를 먼저 권합니다([Windows 설치](../windows.md)).

| 운영체제 | 1. 준비물(1장) | 2. 받기 · 설치 | 3. 1분마다(7단계) |
|---|---|---|---|
| macOS | Homebrew 로 git · node · python · gh | 위 한 줄 → 「소프트웨어 공장 설치해 줘」 | launchd |
| Linux(Ubuntu · Debian) | `apt install git python3 curl cron gh` + NodeSource 의 Node 22(1장) | 위 한 줄 | systemd 사용자 타이머, 없으면 crontab |
| Windows — WSL2(권장) | PowerShell(관리자) `wsl --install -d Ubuntu` → Ubuntu 창에서 Linux 와 같음 | Ubuntu 창에서 위 한 줄(저장소는 `~/` 아래 — `/mnt/c` 아래는 느림) | systemd 를 켰으면 타이머, 아니면 crontab |
| Windows — PowerShell 직접 | winget 으로 Git · Node · Python · gh | `git clone https://github.com/uengine-oss/software-factory.git; cd software-factory; powershell -ExecutionPolicy Bypass -File install\install.ps1` → `claude "소프트웨어 공장 설치해 줘"` | 작업 스케줄러 |

PowerShell 직접 설치에서 안 되는 것과 우회는 [Windows 설치](../windows.md) 「PowerShell 로 직접 — 되는 것과 안 되는 것」에 있습니다.

### 「초기 설정 해 줘」

```text
초기 설정 해 줘
```

Claude는 `software-factory` 스킬을 따라 `bash install/setup.sh go` 로 필수 단계를 하고, 사람이 할 일 하나를 알려 줍니다. 아래 표는 필수와 선택을 모두 편 자세한 단계입니다. 2(회사 값) · 5(구글) · 6(시트) · 8의 배포판 · 10 · 12는 그 기능을 쓸 때만 합니다.

| 단계 | 사람 | Claude | 확인(doctor 줄) |
|---|---|---|---|
| 0 지금 상태 | — | `bash install/doctor.sh --quick`, 결과를 표로 요약 | 전체 |
| 1 기본 설치 | — | `bash install/install.sh`(영상을 쓰지 않으면 `--no-video`) | 메모리 · .env · 준비물 |
| (선택) 코드 · 스펙 그래프 | — | `bash install/install.sh --with-code-graph`(PowerShell `install\install.ps1 -WithCodeGraph`) — 지켜볼 저장소를 고친 뒤. 가상 환경 · Graphify · 첫 그래프 · 한 시간마다 갱신, 이 컴퓨터 안에만 | 코드 그래프(경고만) |
| 2 회사 값 | 회사 이름 · GitHub 조직 · 도메인 · 제품 저장소 · 결정 기록 저장소 등을 정해 알려 줌 | `install/values.txt`에 적고 `fill-placeholders.py`로 미리 본 뒤 바꿈 | 자리표시자 |
| 3 지켜볼 저장소 | 어떤 저장소인지(로컬 경로 · 원격 유무) 알려 줌 | `repos.json`에 적고, 저장소마다 `openspec init --tools claude` | 저장소 |
| 4 보드 설정값 | (다른 폴더 · 라벨을 원하면 알려 줌) | `envset.py`로 `CHANGEBOARD_*` 설정 | 폴더 · 라벨 · 도메인 |
| 5 구글 연결 | Cloud 콘솔에서 API 켜기 · 데스크톱 앱 OAuth 클라이언트 JSON 내려받기 · 브라우저에서 「허용」 | `auth.py login`을 띄우고 기다린 뒤 `auth.py status` | 구글 연결 · 토큰 갱신 |
| 6 역할 · 시트 | PO · UI/UX · 아키텍트 계정을 정하고, 나중에 시트 「역할」 탭에서 체크를 고침 | `owners.json` 쓰기 → 첫 수집 회차(시트 만들기) | 역할 · 시트 |
| 7 1분마다 | — | `schedule.py install` → `status` | 주기 실행(맥 launchd · 리눅스 systemd 타이머/crontab · Windows 작업 스케줄러) · 스냅숏 |
| 8 대시보드 | 웹 OAuth 클라이언트 ID 만들기, 올릴 곳 정하기와 올리기 승인 | 미리 보기판 빌드 · 열어 보기, 배포판 빌드 · 시험 | 대시보드 |
| 9 GitHub | `gh auth login`(원격 저장소를 쓸 때) | `gh auth status`로 확인 | GitHub |
| 10 비밀값 | `.env`를 직접 열어 쓰는 기능의 키 넣기 | 이름만 안내 | .env 비밀값 |
| 11 마무리 | — | `bash install/doctor.sh` → 남은 [실패] · [사람] 보고 | 합계 |
| 12 운영 반영(선택) | Accept로 내보낼 것을 정하기, 운영 SQL이면 DB 콘솔에 로그인한 Chrome 띄우기 | `install/deploy.example.json` → 설정 폴더 `deploy.json` | 운영 반영 |

2단계(회사 값)는 3장에서, 3~8단계(소프트웨어 공장)는 4장에서 자세히 다룹니다. 이 장에서는 0 · 1 · 9 · 10 · 11단계를 봅니다.

### 사람만 할 수 있는 일

Claude는 다음 일을 대신하지 않습니다.

- 구글 OAuth 클라이언트 만들기와 브라우저에서 「허용」 누르기
- GitHub 로그인 — 사람이 `gh auth login`을 실행합니다(Claude Code 안이라면 `! gh auth login`)
- 비밀번호 · API 키 넣기 — 사람이 `.env`를 직접 열어 넣습니다. 이 템플릿에서 사람이 파일을 직접 여는 것은 이 작업뿐입니다. 비밀값이 대화에 나오지 않게 하기 위해서입니다
- 회사 값과 역할(누가 PO인지) 정하기

### Claude가 이렇게 부른다 — 1단계

```bash
bash install/install.sh
```

| 옵션 | 언제 |
|---|---|
| `--no-video` | 영상 도구의 npm 패키지(playwright · pg)를 받지 않을 때 |
| `--force` | 메모리 씨앗을 다시 덮어쓸 때(씨앗을 바꾼 뒤 — 3 · 12장) |
| `--user` | 스킬을 사용자 범위(`~/.claude/skills`)에도 연결할 때. 다른 프로젝트에 있는 같은 이름의 스킬과 섞일 수 있어 사람이 원할 때만 씁니다 |

## ② 화면 — install.sh와 doctor 출력

`install.sh`는 여섯 절(선택으로 일곱째 — 「7. 코드 · 스펙 그래프」, `--with-code-graph`)을 차례로 출력합니다. 여러 번 실행해도 이미 있는 것은 그대로 둡니다.

```
== 1. 준비물
  …(없으면 무엇을 못 쓰는지만 알리고 멈추지 않음)
== 2. 메모리 씨앗
  ~/.claude/projects/-Users-garam-work-ganasoft-ax/memory 에 N 개 복사, 이미 있던 0 개는 그대로(--force 로 덮어쓰기)
== 3. 실행 권한
  스킬 · 도구 스크립트
== 4. 영상 도구
  건너뜀(--no-video)
== 5. .env
  .env 를 만들었어요 — 값을 채워 넣으세요(커밋하지 않음)
== 6. 소프트웨어 공장
  .change-board/{state,config} (0700 · git 이 무시) — .env 의 CHANGEBOARD_STATE_DIR · CHANGEBOARD_CONFIG_DIR 로 다른 곳을 줄 수 있어요
  repos.json 을 견본에서 만들었어요 — 지켜볼 저장소로 고치세요(커밋하지 않음)
```

출력에 「채워 넣으세요」 · 「고치세요」라는 말이 나오지만, 이 일도 말로 시킵니다. 설정값은 4단계에서 Claude가 `envset.py`로 넣고, 저장소 목록은 3단계에서 Claude가 고칩니다. 사람이 직접 넣는 것은 비밀값뿐입니다(10단계).

11단계의 doctor 전체 점검은 여덟 절(코드 그래프를 점검하는 선택 절이 하나 더 붙음)로 나옵니다.

```
== 1. 준비물
== 2. .env (이름만 — 값은 보지 않음)
== 3. 자리표시자 · 메모리 · 훅
== 4. change 도구
== 5. 소프트웨어 공장 설정
== 6. 지켜볼 저장소(repos.json)
== 7. 수집기가 도는지
== 8. 대시보드
…
합계: 통과 41 · 경고 1 · 실패 0 · 사람 0 · 선택 6
```

마지막에 Claude는 단계 표(누가 · 무엇을 · 결과), 시트 주소, 남은 [실패] · [사람]과 그 안내, 그리고 다음 할 일을 보고합니다. 다음 할 일은 「이제 채팅으로 요청하면 change가 돼요. 회차를 시작할 때 감시를 띄워요」입니다.

## ③ 만들어진 것 읽기

| 생긴 것 | 어디 | 읽는 법 |
|---|---|---|
| 자동 메모리 | `~/.claude/projects/<저장소 경로의 영문자 · 숫자가 아닌 글자를 - 로 바꾼 이름>/memory/` — 예: macOS `-Users-garam-work-ganasoft-ax` · Linux/WSL `-home-garam-ganasoft-ax` · Windows `C--Users-garam-ganasoft-ax` | 씨앗(`.claude/memory/*.md`)이 복사된 곳입니다. 이름은 `install/claude_paths.py` 가 Claude Code 와 같은 규칙(작업 트리는 주 체크아웃 기준 · `CLAUDE_CONFIG_DIR` · 200자)으로 계산합니다. 12장 |
| `.env` | 작업 공간 루트(권한 0600 — Windows 는 사용자 폴더 권한, git이 무시) | `install/env.example`에서 만들어집니다. Claude는 읽지 않습니다(설정에서 막아 둠) |
| `.change-board/state` · `.change-board/config` | 작업 공간 루트(0700, git이 무시) | 수집기의 상태와 토큰 · 시트 정보입니다. 4장 |
| `change-board/collector/repos.json` | 견본에서 만들어짐(커밋하지 않음) | 지켜볼 저장소 목록입니다. 4장 |

`.env`가 어떤 상태인지는 값을 보지 않고 이름별 상태로만 확인합니다. Claude가 이렇게 부릅니다.

```bash
python3 install/envset.py --check CHANGEBOARD_DOMAIN CHANGEBOARD_CLIENT_ID
```

```
CHANGEBOARD_DOMAIN: 있음
CHANGEBOARD_CLIENT_ID: 자리표시자
```

상태는 `있음` · `비어 있음` · `자리표시자` · `줄 없음` 네 가지 중 하나입니다. `envset.py NAME=값`은 비어 있거나 자리표시자인 값만 채우고, 다른 값이 이미 있으면 그대로 둡니다(바꾸려면 `--replace`).
이름에 KEY · TOKEN · SECRET · PASS가 들어간 값은 받지 않고 「사람이 .env 를 직접 열어 넣어 주세요」라고 답합니다.

`.claude/settings.json`에서는 두 곳을 봅니다.

- `hooks.SessionStart`: `load-env.sh` 하나뿐입니다. 회차를 시작할 때 `.env`의 **설정값**(비밀값 제외)을 Bash 명령에 넘깁니다(12장).
- `permissions.deny`: `Read(./.env)` · `Read(./**/.env)` · `Read(./.change-board/config/**)`가 들어 있습니다. Claude가 비밀값과 토큰 파일을 열지 못하게 막는 설정입니다. `permissions.allow`에는 doctor · change 도구 · 읽기 전용 git/gh 명령이 들어 있어, 매번 허용할지 묻지 않습니다.

## 빈 폴더에서 해 본 회차에서 겪은 것

빈 폴더에 템플릿을 받아 「설치해 줘」 한 마디로 시트 · 수집기 · 대시보드까지 세워 본 회차(Claude Code 2.1.333)에서 실제로 겪은 일입니다. 「초기 설정 해 줘」와 「설치해 줘」는 같은 스킬을 부릅니다. 회사 값은 Claude가 한 메시지로 묻습니다.

| 겪은 일 | 어떻게 |
|---|---|
| doctor가 `import plistlib`에서 멈춤(Homebrew 파이썬의 pyexpat가 시스템 libexpat과 어긋난 맥) | doctor가 되는 파이썬(`/usr/bin/python3` 등)으로 점검을 이어 가고 「파이썬」 [실패]로 알립니다. 맥 전체의 파이썬을 고치는 일은 사람 몫입니다. 맥의 수집기는 원래 `/usr/bin/python3`로 돕니다 |
| 「신뢰」를 묻지 않았는데 신뢰 [경고] | 권한 모드에 따라 Claude Code가 신뢰 창을 띄우지 않습니다. 그대로 두어도 됩니다 |
| 승인 요청에 답할 대시보드가 없음(배포판을 올리는 일 자체가 승인 대상) | 로그인되는 배포판을 먼저 `http://localhost:<포트>`로 띄우고, 웹 OAuth 클라이언트의 「승인된 JavaScript 원본」에 그 주소를 넣습니다(사람). 회사 사이트에 올리는 일은 그 대시보드에서 승인합니다 |
| 로그인 창이 `origin_mismatch` | 원본과 글자까지 같은 주소로 엽니다. `127.0.0.1`과 `localhost`는 다른 원본입니다. 콘솔에 넣은 뒤 반영까지 몇 분 걸릴 수 있습니다 |
| 미리 보기판이 바뀌지 않음 | 빌드할 때의 스냅숏만 보여 줍니다. 「미리 보기판 다시 빌드해 줘」라고 하거나 배포판을 씁니다 |
| 넓게 말하면 Claude가 템플릿 코드를 고치기도 함(예: 「이 작업 공간만 파이썬 3.12로」) | 커밋 전에 바뀐 파일을 보고, 원하지 않으면 말로 되돌리게 합니다 |

## 확인 문제

1. 설치 도중에 구글 「허용」을 아직 누르지 못했습니다. 다음 날 무엇이라고 말하면 되나요?
2. `install.sh`가 「.env 를 만들었어요 — 값을 채워 넣으세요」라고 출력했습니다. 설정값과 비밀값은 각각 어떻게 넣나요?
3. Claude가 `.env`의 값을 확인하지 못하는 까닭은 무엇이고, 대신 무엇을 보나요?

<details><summary>정답</summary>

1. 다시 「초기 설정 해 줘」라고 말합니다. doctor 결과에서 끝난 단계는 건너뛰고 남은 단계(구글 연결)부터 이어서 진행합니다.
2. 설정값은 말로 시키면 Claude가 `envset.py`로 넣습니다. 비밀값(키 · 비밀번호)은 사람이 `.env`를 직접 열어 넣습니다. Claude는 이름만 알려 줍니다.
3. `.claude/settings.json`의 `permissions.deny`가 `.env` 읽기를 막기 때문입니다. 대신 `envset.py --check`의 이름별 상태와 doctor의 「.env 비밀값」 줄(비어 있는 이름 목록)을 봅니다.

</details>

이전: [1장. 준비물](01-prerequisites.md) · 다음: [3장. 우리 회사에 맞추기](03-customize.md)
