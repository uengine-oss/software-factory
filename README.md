# 유엔진 소프트웨어 공장 — Claude Code AX 작업 공간 템플릿

한 회사가 Claude Code로 일하는 방식(유엔진 소프트웨어 공장)을 그대로 옮겨 적용할 수 있는 프로젝트 템플릿이다. 받은 폴더에서
Claude Code에 「소프트웨어 공장 설치해 줘」라고 말하면 지금 무엇이 되어 있고 다음에 무엇을 할지 차례로 안내하며 설정한다.
**구글 계정 연결 없이 바로 쓸 수 있다** — 대시보드는 이 컴퓨터에서 열리고, 연습용 저장소로 요청 하나를 병합까지 보내 본다.
이미 설치된 폴더에서는 묻지 않고 수집기 · 감시 · 대시보드를 다시 켠다.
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
brew install git node python gh && npm i -g @fission-ai/openspec@1.3.1 && curl -fsSL https://claude.ai/install.sh | bash
```

그다음 위의 설치 명령을 실행한다. 수집기는 launchd(`~/Library/LaunchAgents/<라벨>.plist`)로 1분마다 돈다.

### Linux(Ubuntu · Debian)

```bash
sudo apt update && sudo apt install -y git python3 curl cron gh
curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash - && sudo apt install -y nodejs   # Node 20 이상(apt 기본판은 18)
mkdir -p ~/.local && npm config set prefix ~/.local && npm i -g @fission-ai/openspec@1.3.1
curl -fsSL https://claude.ai/install.sh | bash
```

그다음 위의 설치 명령을 실행한다. 수집기는 사용자 systemd 가 돌면 타이머(`~/.config/systemd/user/<라벨>.timer`), 없으면 crontab 한 줄(`# changeboard:<라벨>` — cron 데몬이 돌아야 함)로 1분마다 돈다.
git 은 2.38 이상(원격 없는 저장소의 Accept).

### Windows — WSL2(권장)

PowerShell 을 관리자로 열어 `wsl --install -d Ubuntu` 를 한 번 하고, 열린 Ubuntu 창에서 Linux 절과 똑같이 한다(저장소는 `~/` 아래 — `/mnt/c` 아래는 느리고 줄바꿈 · 실행 비트가 꼬인다).
WSL 은 창을 모두 닫으면 잠시 뒤 멈추므로 일하는 동안 창을 열어 둔다. 자세히: [docs/windows.md](docs/windows.md).

### Windows — PowerShell 직접

```powershell
winget install Git.Git OpenJS.NodeJS.LTS Python.Python.3.12 GitHub.cli     # 새 창을 연다
npm i -g @fission-ai/openspec@1.3.1
irm https://claude.ai/install.ps1 | iex
git clone https://github.com/uengine-oss/software-factory.git; cd software-factory
powershell -ExecutionPolicy Bypass -File install\install.ps1
claude "소프트웨어 공장 설치해 줘"
```

파이썬은 `python`(또는 `py -3`), 점검은 `install\doctor.ps1`, 수집기는 작업 스케줄러(창 없이 · 로그온한 동안)로 돈다. change 도구 · 감시 · 세션 시작 훅은 Git for Windows 의 Git Bash 가 있어야 돌고,
버림 change 의 작업 트리 자동 정리는 하지 않는다 — 되는 것과 안 되는 것은 [docs/windows.md](docs/windows.md). 이 길은 GitHub Actions 의 Windows 에서 설치 · 점검 · 수집기 시험 · 작업 스케줄러까지 돈다(`.github/workflows/cross-platform.yml`).

수집기 주기 실행은 어느 운영체제든 `python3 change-board/collector/schedule.py install | status | uninstall`(Windows 는 `python`, 옛 이름 `launchd.py` 도 같음)이다.

### 처음 열 때 — 무엇부터 하나

Claude Code가 「이 폴더를 믿습니까?」라고 물으면 **Yes, I trust this folder**(신뢰하지 않은 폴더에서는 템플릿의 프로젝트 권한 허용 줄이 무시된다).
그다음은 Claude가 `install/setup.sh`로 진행한다. 직접 볼 때도 같은 명령이다.

```bash
bash install/setup.sh          # 지금 무엇이 됐고, 다음 할 일 하나(왜 · 할 일 · 확인 · 안 되면)
bash install/setup.sh go       # 묻지 않고 할 수 있는 단계를 끝까지 — 이미 된 것은 건너뜀
bash install/setup.sh later    # 나중에 켜도 되는 것과 켜는 법
```

(PowerShell 만 쓰면 `python install\setup.py …`)

| 꼭 필요한 것 | 누가 | 기본값 |
|---|---|---|
| 1 준비물 — Claude Code 로그인 · git · Node · OpenSpec | 사람 | — |
| 2 기본 설치 — 작업 규칙 · 상태 폴더 · `.env` | Claude | — |
| 3 저장소 등록 | Claude | 연습용 저장소 `practice` 를 만들어 등록 |
| 4 수집기 켜기 | Claude | 1분마다 |
| 5 대시보드 열기 | Claude | 이 컴퓨터에서만(127.0.0.1) |
| 6 역할 | — | 이 컴퓨터를 쓰는 사람이 PO · UI/UX · 아키텍트를 모두 맡음 |
| 7 첫 요청 연습 — 보내기 → 만들기 → Accept → 병합 | 사람과 Claude | 적을 글을 알려 준다 |
| 8 내 저장소 등록 — `bash install/setup.sh repo <경로>` | 사람(경로) | 약칭은 폴더 이름 |

| 나중에 켜도 되는 것 | 켜면 좋은 점 |
|---|---|
| 구글 시트 · 로그인 | 여러 사람이 각자 계정으로 보고 역할을 나눔 · 파일과 음성 첨부 · 휴대폰 |
| GitHub(`gh`) | 원격 저장소의 change 를 PR 로 올리고 CI 뒤에 병합 |
| 학습용 회사: 「학습용 회사 켜 줘」 | 지어낸 회사 「두잎상회」의 제품 셋을 모두 이 컴퓨터에서만 실행해 기능 개발부터 홍보, 사용자 반응 분석, 개선안 적용, 개선 효과 측정까지 실습한다 |
| AI CTO — 「AI CTO 켜 줘」 | 말이나 글로 묻고, 데모 영상 · 그림 · 붙인 화면 위에 표시해 고칠 점을 보냄. 이 컴퓨터에서만 · 유료 엔진 없이. 맥과 리눅스에서 켜지고, 아직 Windows에서는 쓸 수 없다 |
| 음성 · 나레이션, 영상 | 말로 요청하기 · 기능마다 설명 영상 |
| 운영 반영 | Accept 가 곧 운영 반영 승인(꺼져 있으면 병합만) |
| CS · 영업 | 고객 문의와 유지보수를 공장 요청으로 |
| 코드 그래프 · 조사 에이전트 · 아키텍처 화면 · 자동 채점 · 진행 훅 | 근거 붙은 답 · 매일 새 소식 · 구조 지도 · 가치와 예상 시간 · 실시간 진행 |

단계마다 확인하는 법과 안 될 때 할 일은 `setup.sh` 가 그 단계에서 보여 준다. 전체 점검은 `bash install/doctor.sh`(빠르게 `--quick`, 다른 도구로 넘길 때 `--json`) — 아무것도 바꾸지 않는다.

### 두잎상회에서 그로스 해킹 실습하기(선택)

그로스 해킹은 제품을 만들고 홍보한 뒤 사용자의 반응을 숫자로 확인하고, 그 결과로 제품을 조금씩 고쳐 가입과 이용을 늘리는 방법이다. 학습용 회사에서는 기능 개발부터 홍보, 사용자 반응 분석, 개선안 적용, 개선 효과 측정까지 직접 해 볼 수 있다.

학습용 회사를 켜기 전에는 달라지는 것이 없다. 켜면 화분에 물 줄 날을 챙기는 「물당번」을 만드는 지어낸 회사 「두잎상회」의 저장소 셋이 `company/`에 생긴다.

| 제품 | 배우는 것 |
|---|---|
| 물당번 기업용: Spring Boot로 만든 제품으로, 회사 서버에 설치해 부서와 역할, 작업 지시와 승인, 감사 기록, REST API를 제공한다 | 설치 묶음 만들기, 리눅스 서버에 설치하기, 버전 올리기와 되돌리기 |
| 물당번 함께: Node.js로 만든 온라인 서비스로, 가입해서 바로 쓴다 | 방문자에게 두 화면을 나눠 보여 주고 어느 쪽이 나은지 측정하기 |
| 두잎상회 홈페이지: VitePress로 만든 웹사이트로, 제품 소개 · 블로그 · 변경 소식 · 튜토리얼을 제공한다 | 만든 기능을 사실대로 홍보하기 |

```bash
bash install/setup.sh company          # 지금 상태와 더 필요한 것
bash install/setup.sh company on       # 저장소 셋을 만들고 대시보드에 등록
bash install/setup.sh company open     # 제품 셋과 방문 기록 수집을 켜고, 준비되는 것부터 주소를 알림
bash install/setup.sh company off      # 멈추고 대시보드에서 뺌. 폴더와 방문 기록은 남긴다
```

Node 20.19 이상이 필요하다. 기업용 제품까지 만들려면 JDK 17 이상도 필요하다. JDK가 없으면 나머지 둘만 만든다.

기능을 병합하면 소프트웨어 공장이 홍보할 기능이 있다고 안내한다. 홍보 글은 검수에서 사람이 Accept해야 병합되고, 홈페이지에 게시된다. 이후 기록 수집에 동의한 방문자의 기록으로 사용자 반응을 분석하고, 근거 숫자가 붙은 개선안을 제출한다. 사람이 승인한 개선안만 change로 만들며, 적용한 뒤에는 개선 효과를 측정한다.

방문자가 적어 판단할 수 없으면 「아직 모름」이라고 답한다. 연습용 방문 기록을 만들어 전체 과정을 실습할 수도 있다. 홍보 글 자동 작성은 기본으로 꺼져 있다. 이를 켜기 전에는 감시 기능이 모델을 호출하지 않는다.

모은 방문 기록은 이 컴퓨터에만 보관한다. 실제 방문 기록은 학습용 회사를 켜 둔 상태에서 30일이 지나면 자동으로 지워진다. 학습용 회사를 멈추거나 꺼 둔 동안에는 30일이 지나도 그대로 남는다.

연습용 기록은 학습용 회사를 켜 두어도 자동으로 지워지지 않는다. 30일이 지난 연습용 기록은 연습용 결과를 읽을 때만 지워진다.

`company off`를 실행하면 남은 기록과 이를 지우는 명령을 안내한다.

**처음이면 [튜토리얼 15장](docs/tutorial/15-company-loop.md)을 따라 한다.** 대시보드에 입력할 내용과 각 화면에서 확인할 내용을 순서대로 안내한다.

### CS 유지보수를 함께 쓸 때

기본 설치에는 필요 없다. 사이트 등록 · 유지보수 칸반 · Codex 접수가 필요하면 별도 컴퓨터 계정에 CS 판을 설치하고 **「공장돌려」** 라고 말한다([기동 스킬](.claude/skills/factory-start/SKILL.md)).
[CS 유지보수 연결](change-board-cs/docs/CS.md) · [처리 순서 그림](change-board-cs/docs/CS-sequence.md)

설치가 끝나면 채팅으로 요청한다(예: 「<제품> 에 다크 모드 토글 붙여 줘」). Claude가 change 위치 · 작업 트리 · 브랜치를 알린 뒤 곧바로 구현한다.
처음 사용한다면 [이식 튜토리얼](docs/tutorial/README.md) 0장부터 따라 한다. 자리표시자의 뜻은 [install/checklist.md](install/checklist.md)에 있다.

## 들어 있는 것

| 무엇 | 어디 | 설명 |
|---|---|---|
| 규칙 | `CLAUDE.md` | 회차마다 Claude가 먼저 읽는 짧은 규칙: 요청 하나를 마무리하는 방식과 항상 지켜야 할 사항 |
| 스킬 26개 | `.claude/skills/` | 핵심 흐름을 잇는 스킬 9개(change-board · software-factory · feature-ship-studio · screen-review-ship · tutorial-video-studio · product-shorts-studio · service-deploy · video-cleanup · worktree-cleanup), 학습용 회사의 `growth-loop`, 산출물 · 제안 · 설계 방법에 관한 스킬. 전체 구성은 [docs/skills-map.md](docs/skills-map.md)에 있다 |
| 훅 | `.claude/settings.json` | SessionStart 하나: `load-env.sh`가 `.env`의 설정값(비밀값 제외)을 Bash에 전달한다 |
| 메모리 씨앗 | `.claude/memory/` | 일하는 규칙 · 주의할 점 · 판단 기준. `install.sh`가 Claude Code 자동 메모리 폴더로 복사한다 |
| change 도구 | `.claude/tools/change/` | `new-change.sh`(change · 작업 트리 · 브랜치 만들기), `review-request.sh`(검수 요청), `watch.sh`(감시), `check.sh`(놓친 일 보기), `spec-check.sh`(스펙이 요청에 맞는지), `attach.py`(첨부 올리기), `transcribe.py`(음성 받아쓰기) |
| 소프트웨어 공장 | `change-board/` | (선택) `tools/code-graph/`(코드 · 스펙 그래프), 수집기 `collector/`(1분마다 등록 저장소의 change를 모으고, 대시보드에서 누른 동작을 처리), 대시보드 `dashboard/`(이 컴퓨터에서는 `collector/dashboard.py`, 구글을 연결하면 시트를 읽는 정적 페이지), 약속 `docs/CONTRACT.md` |
| 학습용 회사 | `templates/company/` | (선택) 제품 셋의 원본과 공통 자료 형식이 있다. `install/company.py`(`setup.sh company`)로 켜고 끈다. 자세한 내용은 [README](templates/company/README.md)에 있다 |
| 방문 기록 수집 · 그로스 해킹 실습 도구 | `change-board/growth/` · `change-board/loop/` | (선택) 동의한 방문자의 기록을 이 컴퓨터에 모아 보고서를 만들고, 홍보 글 작성 · 개선안 작성 · 개선 효과 측정을 이어서 진행하는 데 쓴다. 자세한 내용은 [README](change-board/growth/README.md)에 있다 |
| AI CTO | `change-board/voice/` | (선택) 묻고 답하는 화면과 판서. 켜기 · 끄기는 `install/ai_cto.py`, 설정과 구조는 [README](change-board/voice/README.md) |
| 도구 | `.claude/tools/` | `reclock.sh`(긴 시험 · 녹화를 한 번에 하나씩 실행), `prodcheck.sh`(운영 반영 확인), `run_prod_sql.py`(운영 SQL — 승인 후에만 실행), `check_mermaid.mjs`(Mermaid 그림 확인), `load-env.sh`, `video/`(녹화 · 편집 · 나레이션 · 업로드) |
| 일하는 방식 | [docs/how-we-work.md](docs/how-we-work.md) | 요청에서 change · 검수 · Accept · 병합까지의 흐름, 역할, 승인, 사람만 하는 일 |
| 이식 튜토리얼 | [docs/tutorial/](docs/tutorial/README.md) | 0 소개 · 1 준비물 · 2 설치 · 3 맞추기 · 4 소프트웨어 공장 · 5 요청 → change · 6 계획 검토 · 7 검수 → Accept → 병합 · 8 기능 묶음 · 9 녹화 검토 · 10 영상 · 11 운영 반영 · 12 메모리 · 훅 · 도구 · 13 점검표 · 14 AI CTO(선택) · 15 두잎상회에서 그로스 해킹 실습하기(선택) |
| 설치 · 점검 | `install/` | `setup.sh`(초기 설정 안내), `install.sh` · `install.ps1`(Windows PowerShell), `doctor.sh` · `doctor.ps1`, `company.py`(학습용 회사 켜기 · 끄기), `ai_cto.py`(AI CTO 켜기 · 끄기), `claude_paths.py`(자동 메모리 폴더), `envset.py`, `env.example`, `checklist.md`, `fill-placeholders.py`, `values.example.txt` |

## 들어 있지 않은 것

- 비밀값(API 키 · 토큰 · 비밀번호), 이 맥의 소프트웨어 공장 상태 · 설정(`.change-board/`, 커밋하지 않음), 원래 회사의 제품 코드 · 고객 자료 · 사람 이름
- 저장소별로 두는 스킬: `openspec-*`(`software-factory` 3단계가 지켜볼 저장소마다 `openspec init --tools claude` 실행), `e2e-tests`(저장소마다 작성 — 형식은 `feature-ship-studio/references/tests-and-regression.md`)
- 원래 회사의 제품에만 맞는 스킬, 개인 용도 스킬(투자 분석 등), 특정 고객의 업무에 쓰는 스킬

## 사람만 하는 일

문서 승인(proposal · spec · design)과 Accept · 보류 · 버림은 사람이 대시보드에서만 누른다.
로그인(구글 · GitHub · 유튜브 · 운영 콘솔), 비밀번호 입력, 운영 DB SQL 승인, 릴리스 태그, 실제 메일 발송, 유료 생성(나레이션 · 영상) 승인도 사람이 직접 한다.
그 밖의 일은 Claude가 묻지 않고 끝까지 수행하며, 위임받아 정한 사항은 proposal과 결정 기록에 남긴다.

## 라이선스

[Apache License 2.0](LICENSE). 단, `.claude/skills/ddd-starter/` 의 DDD Crew 자료는 원 저작물과 같은 CC BY-SA 4.0 을, `lecture-studio` 의 highlight.js 는 BSD 3-Clause 를, AI CTO 화면에 묶어 넣은 라이브러리는 저마다의 라이선스(MIT · BSD · Apache-2.0)를 따릅니다. 학습용 회사의 `mvnw` 는 Apache Maven Wrapper(Apache-2.0)이고, 설치 묶음에 들어가는 Java 라이브러리의 라이선스는 묶음 안의 `THIRD-PARTY.txt` 에 있습니다. 자세한 것은 [NOTICE](NOTICE) 를 보세요.
