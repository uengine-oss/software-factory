# 유엔진 소프트웨어 공장 — Claude Code AX 작업 공간 템플릿

**“공장돌려”** 라고 이 저장소를 연 Codex 또는 Claude Code에서 요청하세요. [기동 스킬](.claude/skills/factory-start/SKILL.md)이 설치 상태를 확인하고 멈춘 서비스만 시작합니다. 최초 Google 로그인 등 계정 소유자가 직접 해야 하는 단계가 있으면 안내합니다. 새 스킬이 보이지 않으면 저장소에서 새 세션을 여세요.

[CS 유지보수와 AI CTO 연결](change-board-cs/docs/CS.md) · [처리 순서 그림](change-board-cs/docs/CS-sequence.md)

기본 설치는 기존 change-board를 사용합니다. 사이트 등록, 유지보수 칸반과 Codex 접수 기능이 필요하면 별도 macOS 계정에서 change-board-cs 설치 안내를 따르세요.

한 회사가 Claude Code로 일하는 방식(유엔진 소프트웨어 공장)을 그대로 옮겨 적용할 수 있는 프로젝트 템플릿이다. 받은 폴더에서
Claude Code에 「소프트웨어 공장 설치해 줘」(또는 「열어 줘」)라고 말하면 설치 스킬 `software-factory`이 스킬 · 훅 · 메모리 · 도구 · 소프트웨어 공장을 차례로 설정한다.
이미 설치된 폴더에서는 묻지 않고 수집기 · 감시 · 대시보드를 다시 띄운다(설치와 재시작이 한 스킬).
이후에는 요청 1건을 OpenSpec change 1건으로 만들어 구현 → 시험 → 회귀 → 스펙 → 결정 기록 → 영상 두 편 → 튜토리얼까지 한 묶음으로 마치고
「검수 대기」로 올린다. 사람이 대시보드에서 Accept하면 수집기가 archive와 병합을 수행한다.

## 한 번에 설치하기 — 한 줄로

macOS · Linux · WSL2 에서 같다. 준비물(Claude Code · git 2.38 이상 · Node 20 이상 · Python 3.9 이상 · openspec)은 [튜토리얼 1장](docs/tutorial/01-prerequisites.md)에 운영체제별로 있다.

```bash
git clone https://github.com/uengine-oss/software-factory.git && cd software-factory && claude "소프트웨어 공장 설치해 줘"
```

저장소를 받고, 그 폴더에서 Claude Code를 열어 「소프트웨어 공장 설치해 줘」까지 한 번에 보낸다.
터미널이 낯설면 Claude 창에 이 줄을 그대로 붙여 넣어도 된다. 다음부터는 그 폴더에서 `claude "소프트웨어 공장 실행해"`(창 안에서는 `/software-factory`) — 설치돼 있으면 묻지 않고 다시 띄운다.

### macOS

```bash
brew install git node python gh && npm i -g @fission-ai/openspec && curl -fsSL https://claude.ai/install.sh | bash
```

그다음 위 한 줄. 수집기는 launchd(`~/Library/LaunchAgents/<라벨>.plist`)로 1분마다 돈다.

### Linux(Ubuntu · Debian)

```bash
sudo apt update && sudo apt install -y git python3 curl cron gh
curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash - && sudo apt install -y nodejs   # Node 20 이상(apt 기본판은 18)
mkdir -p ~/.local && npm config set prefix ~/.local && npm i -g @fission-ai/openspec
curl -fsSL https://claude.ai/install.sh | bash
```

그다음 위 한 줄. 수집기는 사용자 systemd 가 돌면 타이머(`~/.config/systemd/user/<라벨>.timer`), 없으면 crontab 한 줄(`# changeboard:<라벨>` — cron 데몬이 돌아야 함)로 1분마다 돈다.
git 은 2.38 이상(원격 없는 저장소의 Accept).

### Windows — WSL2(권장)

PowerShell 을 관리자로 열어 `wsl --install -d Ubuntu` 를 한 번 하고, 열린 Ubuntu 창에서 Linux 절과 똑같이 한다(저장소는 `~/` 아래 — `/mnt/c` 아래는 느리고 줄바꿈 · 실행 비트가 꼬인다).
WSL 은 창을 모두 닫으면 잠시 뒤 멈추므로 일하는 동안 창을 열어 둔다. 자세히: [docs/windows.md](docs/windows.md).

### Windows — PowerShell 직접

```powershell
winget install Git.Git OpenJS.NodeJS.LTS Python.Python.3.12 GitHub.cli     # 새 창을 연다
npm i -g @fission-ai/openspec
irm https://claude.ai/install.ps1 | iex
git clone https://github.com/uengine-oss/software-factory.git; cd software-factory
powershell -ExecutionPolicy Bypass -File install\install.ps1
claude "소프트웨어 공장 설치해 줘"
```

파이썬은 `python`(또는 `py -3`), 점검은 `install\doctor.ps1`, 수집기는 작업 스케줄러(창 없이 · 로그온한 동안)로 돈다. change 도구 · 감시 · 세션 시작 훅은 Git for Windows 의 Git Bash 가 있어야 돌고,
버림 change 의 작업 트리 자동 정리는 하지 않는다 — 되는 것과 안 되는 것은 [docs/windows.md](docs/windows.md). 이 길은 GitHub Actions 의 Windows 에서 설치 · 점검 · 수집기 시험 · 작업 스케줄러까지 돈다(`.github/workflows/cross-platform.yml`).

수집기 주기 실행은 어느 운영체제든 `python3 change-board/collector/schedule.py install | status | uninstall`(Windows 는 `python`, 옛 이름 `launchd.py` 도 같음)이다.

### 처음 열 때

1. Claude Code가 「이 폴더를 믿습니까?」라고 물으면 **Yes, I trust this folder**(신뢰하지 않은 폴더에서는 템플릿의 프로젝트 권한 허용 줄이 무시된다).
2. 처음이면 회사 값 · 지켜볼 저장소 · 역할을 한 메시지로 묻는다. 구글 「허용」 · OAuth 클라이언트 만들기처럼 사람만 할 수 있는 일은 어디서 무엇을 누르는지 안내하고 기다린다.

- `software-factory`이 시작과 마무리 단계에서 `bash install/doctor.sh`로 점검하고, 단계 0~11(기본 설치 · 회사 값 · 지켜볼 저장소 · 보드 설정값 · 구글 연결 · 역할과 시트 · 1분마다 실행되는 수집기 · 대시보드 · GitHub · 비밀값 · 마무리)과 선택 단계 12(운영 반영 — 켜면 Accept 가 곧 운영 반영 승인)를 사람 몫과 Claude 몫으로 나눠 진행한다. 여러 번 실행해도 이미 끝난 단계는 건너뛴다.
- 사람 몫은 구글 「허용」과 OAuth 클라이언트 만들기, `gh auth login`, `.env`에 비밀값 넣기, 회사 값과 역할(누가 PO인지) 정하기다. Claude는 어디서 무엇을 눌러야 하는지 안내하고 기다린다.
- 미리 보기판은 `python3 install/preview.py`로 연다. 기본 포트 8791 또는 `--port`로 한 번 지정한 포트를 저장하고 재사용한다. 다른 서버가 쓰는 포트는 건드리지 않는다.
- 설치 · 상태 출력은 시트 주소를 숨긴다. 사람이 시트를 열어 달라고 할 때 `python3 install/open-sheet.py`로 브라우저에서만 연다.
- 언제든 `bash install/doctor.sh`(빠르게는 `--quick`, 다른 도구로 넘길 때는 `--json`)로 상태를 확인한다. 아무것도 바꾸지 않으며, [실패]나 [사람]이 남으면 종료 코드 1로 끝난다.

설치가 끝나면 채팅으로 요청한다(예: 「<제품> 에 다크 모드 토글 붙여 줘」). Claude가 change 위치 · 작업 트리 · 브랜치를 알린 뒤 곧바로 구현한다.
처음 사용한다면 [이식 튜토리얼](docs/tutorial/README.md) 0장부터 따라 한다. 자리표시자의 뜻은 [install/checklist.md](install/checklist.md)에 있다.

## 들어 있는 것

| 무엇 | 어디 | 설명 |
|---|---|---|
| 규칙 | `CLAUDE.md` | 회차마다 Claude가 먼저 읽는 짧은 규칙: 요청 하나를 마무리하는 방식과 항상 지켜야 할 사항 |
| 스킬 24개 | `.claude/skills/` | 핵심 흐름을 잇는 스킬 9개(change-board · software-factory · feature-ship-studio · screen-review-ship · tutorial-video-studio · product-shorts-studio · service-deploy · video-cleanup · worktree-cleanup)와 산출물 · 제안 · 설계 방법에 관한 스킬. 전체 구성은 [docs/skills-map.md](docs/skills-map.md)에 있다 |
| 훅 | `.claude/settings.json` | SessionStart 하나: `load-env.sh`가 `.env`의 설정값(비밀값 제외)을 Bash에 전달한다 |
| 메모리 씨앗 | `.claude/memory/` | 일하는 규칙 · 주의할 점 · 판단 기준. `install.sh`가 Claude Code 자동 메모리 폴더로 복사한다 |
| change 도구 | `.claude/tools/change/` | `new-change.sh`(change · 작업 트리 · 브랜치 만들기), `review-request.sh`(검수 요청), `watch.sh`(감시), `attach.py`(첨부 올리기), `transcribe.py`(음성 받아쓰기) |
| 소프트웨어 공장 | `change-board/` | 수집기 `collector/`(1분마다 등록 저장소의 change를 구글 시트에 쓰고, 대시보드에서 선택한 동작을 처리), 대시보드 `dashboard/`(시트를 읽는 정적 페이지), 약속 `docs/CONTRACT.md` |
| 도구 | `.claude/tools/` | `reclock.sh`(긴 시험 · 녹화를 한 번에 하나씩 실행), `prodcheck.sh`(운영 반영 확인), `run_prod_sql.py`(운영 SQL — 승인 후에만 실행), `check_mermaid.mjs`(Mermaid 그림 확인), `load-env.sh`, `video/`(녹화 · 편집 · 나레이션 · 업로드) |
| 일하는 방식 | [docs/how-we-work.md](docs/how-we-work.md) | 요청에서 change · 검수 · Accept · 병합까지의 흐름, 역할, 승인, 사람만 하는 일 |
| 이식 튜토리얼 | [docs/tutorial/](docs/tutorial/README.md) | 0 소개 · 1 준비물 · 2 설치 · 3 맞추기 · 4 소프트웨어 공장 · 5 요청 → change · 6 계획 검토 · 7 검수 → Accept → 병합 · 8 기능 묶음 · 9 녹화 검토 · 10 영상 · 11 운영 반영 · 12 메모리 · 훅 · 도구 · 13 점검표 |
| 설치 · 점검 | `install/` | `install.sh` · `install.ps1`(Windows PowerShell), `doctor.sh` · `doctor.ps1`, `claude_paths.py`(자동 메모리 폴더), `envset.py`, `env.example`, `checklist.md`, `fill-placeholders.py`, `values.example.txt` |

## 들어 있지 않은 것

- 비밀값(API 키 · 토큰 · 비밀번호), 이 맥의 소프트웨어 공장 상태 · 설정(`.change-board/`, 커밋하지 않음), 원래 회사의 제품 코드 · 고객 자료 · 사람 이름
- 저장소별로 두는 스킬: `openspec-*`(`software-factory` 3단계가 지켜볼 저장소마다 `openspec init --tools claude` 실행), `e2e-tests`(저장소마다 작성 — 형식은 `feature-ship-studio/references/tests-and-regression.md`)
- 원래 회사의 제품에만 맞는 스킬, 개인 용도 스킬(투자 분석 등), 특정 고객의 업무에 쓰는 스킬

## 사람만 하는 일

문서 승인(proposal · spec · design)과 Accept · 보류 · 버림은 사람이 대시보드에서만 누른다.
로그인(구글 · GitHub · 유튜브 · 운영 콘솔), 비밀번호 입력, 운영 DB SQL 승인, 릴리스 태그, 실제 메일 발송, 유료 생성(나레이션 · 영상) 승인도 사람이 직접 한다.
그 밖의 일은 Claude가 묻지 않고 끝까지 수행하며, 위임받아 정한 사항은 proposal과 결정 기록에 남긴다.

## 라이선스

[Apache License 2.0](LICENSE). 단, `.claude/skills/ddd-starter/` 의 DDD Crew 자료는 원 저작물과 같은 CC BY-SA 4.0 을, `lecture-studio` 의 highlight.js 는 BSD 3-Clause 를 따릅니다. 자세한 것은 [NOTICE](NOTICE) 를 보세요.
