# 1장. 준비물

> 꼭 필요한 것은 Claude Code · git · Node 20 이상 · Python 3.9 이상 · openspec CLI · Google Cloud 프로젝트(Sheets · Drive API)입니다. gh는 원격 저장소를 쓸 때 필요하고, ffmpeg · whisper · codex · ElevenLabs · 업로드 전용 Chrome은 해당 기능을 쓸 때만 필요합니다.

준비물이 갖춰졌는지는 사람이 하나씩 확인하지 않습니다. 템플릿을 받은 뒤(2장 첫 단계) Claude에게 점검을 맡기면 `doctor`가 한 줄씩 알려 줍니다.

## 준비물 한눈에

| 준비물 | 어디에 쓰나 | 꼭 필요한가 | doctor 줄 |
|---|---|---|---|
| Claude Code | 오케스트레이터 · 모든 스킬 | 꼭 | `claude` |
| git(2.38 이상) | 저장소 · change마다 작업 트리 | 꼭 | `git` |
| gh(GitHub CLI) | PR · CI · 병합 | 원격 저장소를 쓸 때 | `gh` · `GitHub` |
| Node 20 이상 | 대시보드 빌드 · 시험 · 녹화 | 꼭 | `node` |
| Python 3.9 이상 | 수집기 · change 도구(맥 · 리눅스는 `python3`, Windows 는 `python` 또는 `py -3`) | 꼭 | `python` · `파이썬`(다른 파이썬으로 점검했을 때) |
| openspec CLI | change 만들기 · 검증 · archive | 꼭 | `openspec` · `openspec 버전` |
| Google Cloud 프로젝트 | Google Sheets API · Google Drive API, OAuth 클라이언트(데스크톱 앱 하나 · 대시보드용 웹 하나) | 소프트웨어 공장에 꼭 | `구글 연결` · `시트`(4장) |
| ffmpeg | 영상 · 녹화 받아쓰기 | 선택 | `ffmpeg` |
| whisper | 녹화 · 음성 요청 받아쓰기(로컬, 키 없이) | 선택 | `whisper` |
| codex | 한국어 윤문 | 선택 | `codex` |
| ElevenLabs | 영상 나레이션 | 선택 | `.env 비밀값` |
| 업로드 전용 Chrome | 유튜브 업로드 · 운영 SQL 실행(원격 디버깅 포트 `<CHROME_DEBUG_PORT>`) | 선택 | — |

- **회사 구글 계정**이 있어야 시트와 첨부를 회사 안에서만 열 수 있습니다. Google Workspace를 쓰는 회사라면 OAuth 동의 화면을 「내부」로 만들 수 있습니다(4장).
- **whisper**는 처음 한 번 모델을 내려받습니다(`~/.cache/whisper`). 그 뒤에는 네트워크 없이 받아씁니다.
- **업로드 전용 Chrome**에는 전용 프로필을 하나 따로 둡니다. 유튜브 로그인은 사람이 그 프로필에서 직접 합니다.

## 운영체제별 준비

소프트웨어 공장은 macOS · Linux · Windows 에서 돕니다. 수집기를 1분마다 돌리는 방법과 설치 명령만 다릅니다.

| 운영체제 | 권하는 길 | 준비물 설치(예) | 1분마다 |
|---|---|---|---|
| macOS | 터미널 | `brew install git node python gh ffmpeg` · `npm i -g @fission-ai/openspec@1.3.1` · `curl -fsSL https://claude.ai/install.sh \| bash` | launchd |
| Linux(Ubuntu · Debian) | 터미널 | `sudo apt install git python3 curl cron gh` · Node 20 이상은 NodeSource(`curl -fsSL https://deb.nodesource.com/setup_22.x \| sudo -E bash - && sudo apt install nodejs` — apt 기본판은 18) · `npm i -g @fission-ai/openspec@1.3.1` · Claude Code 설치 명령은 맥과 같음 | systemd 사용자 타이머(없으면 crontab) |
| Windows — **WSL2(권장)** | Ubuntu 창 안에서 리눅스와 똑같이 | PowerShell(관리자)에서 `wsl --install -d Ubuntu` 한 번 → Ubuntu 창에서 위 Linux 줄 | systemd 사용자 타이머(WSL 에서 systemd 를 켰을 때) 또는 crontab |
| Windows — PowerShell 직접 | PowerShell | `winget install Git.Git OpenJS.NodeJS.LTS Python.Python.3.12 GitHub.cli` · `npm i -g @fission-ai/openspec@1.3.1` · `irm https://claude.ai/install.ps1 \| iex` | 작업 스케줄러 |

- Windows 는 [WSL2 로 설치하기](../windows.md)를 먼저 권합니다. 맥 · 리눅스와 같은 명령 · 같은 셸 스크립트로 돌아서 막히는 곳이 가장 적습니다.
- PowerShell 로 직접 설치할 때도 **Git for Windows(Git Bash)** 는 꼭 둡니다. change 도구(`.sh`) · 감시 · 세션 시작 훅을 Git Bash 가 돌리고, Claude Code 의 Bash 도구도 Git Bash 를 씁니다.
- git 은 2.38 이상이어야 원격 없는 저장소의 Accept(충돌 미리 보기)가 됩니다. Ubuntu 22.04 의 기본 git(2.34)은 `sudo add-apt-repository ppa:git-core/ppa` 뒤 올립니다.

## ① 말로 시키기

템플릿 폴더에서 Claude Code를 열고 이렇게 말합니다.

```text
준비물 점검해 줘
```

Claude는 아무것도 바꾸지 않는 빠른 점검을 실행하고, 그 결과를 표로 요약합니다.

```bash
bash install/doctor.sh --quick
```

없는 것이 있으면 「없는 것 설치해 줘」라고 이어서 말합니다. Claude는 설치 명령을 알려 줍니다. `npm i -g @fission-ai/openspec@1.3.1`처럼 사용자 범위에 설치하는 명령은 먼저 물어본 뒤 실행합니다.
OpenSpec은 보드와 함께 시험한 판(1.3.1)을 적었습니다. 새 판(2.x)은 틀린 스펙을 병합 전에 막는 방식이 달라 아직 맞추지 않았습니다.
Node · Python · git처럼 운영체제에 설치하는 도구는 사람이 평소 쓰는 방식(패키지 관리자 등)으로 설치합니다.

## ② 화면 — doctor의 「1. 준비물」

```
== 1. 준비물
[통과] claude — Claude Code
[통과] git — 저장소 · 작업 트리
[통과] node — 대시보드 빌드 · 시험 · 녹화
[통과] python — python3 3.12.3 — 수집기 · change 도구        (Windows: python 3.12.8)
[실패] openspec — 없음 — change 만들기 · archive
        → npm i -g @fission-ai/openspec@1.3.1
[통과] gh — PR · CI(원격 저장소를 쓸 때 필수 — 아래 저장소 점검에서 다시 봄)
[선택] ffmpeg — 없음 — 영상 · 녹화 받아쓰기
[선택] whisper — 없음 — 녹화 받아쓰기(screen-review-ship)
[통과] codex — 한국어 윤문
```

각 줄의 형식은 `[등급] 영역 — 메시지`이고, 고칠 방법이 있으면 아래에 `→ 고칠 것`이 붙습니다. 등급은 다섯 가지입니다.

| 등급 | 뜻 | 누가 |
|---|---|---|
| [통과] | 됨 | — |
| [경고] | 작동하지만 수정이 필요합니다 | 대개 Claude |
| [실패] | 하네스가 작동하지 않습니다 | Claude가 고칠 수 있는 것 |
| [사람] | 사람만 할 수 있는 일(로그인 · 「허용」 · 클라이언트 ID 만들기) | 사람 |
| [선택] | 쓰지 않아도 됨 | — |

`gh`가 없으면 여기서는 [선택]으로 나옵니다. 원격 저장소를 등록하면 6절 「지켜볼 저장소」에서 `GitHub` 줄로 다시 확인하고, 로그인이 안 되어 있으면 [사람]이 됩니다.

## ③ 만들어진 것 읽기 — doctor 결과

doctor는 값을 출력하지 않습니다. `.env` 값 · 토큰 · 비밀번호 대신 이름 · 있음/없음 · 개수 · 경로만 보여 줍니다.
끝에는 1~8절의 결과를 모두 합산한 줄이 나오고, [실패]나 [사람]이 하나라도 있으면 종료 코드 1로 끝납니다. 아래는 설치 전에 나올 수 있는 결과의 예입니다.

```
합계: 통과 18 · 경고 3 · 실패 4 · 사람 2 · 선택 4
남은 일: [실패] 는 Claude 가 고칠 수 있는 것, [사람] 은 사람만 할 수 있는 것(설치 스킬 software-factory 이 차례로 안내)
```

다른 도구에 넘길 때는 Claude가 `bash install/doctor.sh --json`을 실행합니다. 결과는 `{"summary": {...}, "results": [{"level", "area", "msg", "fix"}, …]}` 한 덩어리입니다.
`--quick`은 네트워크와 빌드(구글 토큰 갱신 · 시트 읽기 · 대시보드 빌드)를 건너뛰고, 아무것도 붙이지 않으면 전부 확인합니다. doctor는 아무것도 바꾸지 않으므로 여러 번 실행해도 괜찮습니다.

## 확인 문제

1. `gh`가 없을 때 「1. 준비물」에서는 어떤 등급으로 나오나요? 원격 저장소를 쓰면 어디서 다시 확인하나요?
2. [실패]와 [사람]은 어떻게 다른가요?
3. Claude가 `npm i -g @fission-ai/openspec@1.3.1`를 묻지 않고 바로 실행하나요?

<details><summary>정답</summary>

1. [선택]으로 나옵니다. 원격 저장소를 등록하면 「6. 지켜볼 저장소」의 `GitHub` 줄에서 로그인 여부를 다시 확인합니다(안 되어 있으면 [사람]).
2. [실패]는 Claude가 고칠 수 있는 것이고, [사람]은 로그인 · 「허용」 · 클라이언트 ID 만들기처럼 사람만 할 수 있는 일입니다. 둘 다 종료 코드를 1로 만듭니다.
3. 아닙니다. 사용자 범위에 설치하는 명령은 사람에게 먼저 묻습니다.

</details>

이전: [0장. 소개](00-introduction.md) · 다음: [2장. 설치](02-install.md)
