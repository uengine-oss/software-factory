# Windows 에서 설치하기 — WSL2(권장) · PowerShell 직접

소프트웨어 공장은 Windows 에서 두 길로 설치한다. **먼저 WSL2 를 권한다.** 맥 · 리눅스와 같은 셸 스크립트 · 같은 명령으로 돌아서 막히는 곳이 가장 적다.
WSL 을 쓸 수 없는 회사(보안 정책 등)는 PowerShell 로 직접 설치한다 — 수집기 · 대시보드 · 점검은 되고, 아래 표의 몇 가지는 Git Bash 가 있어야 하거나 아직 안 된다.

| 길 | 셸 | 1분마다 | 좋은 점 | 아쉬운 점 |
|---|---|---|---|---|
| **WSL2(Ubuntu) — 권장** | Ubuntu 창의 bash | systemd 사용자 타이머(systemd 를 켰을 때) 또는 crontab | 맥 · 리눅스와 같은 절차 · 시험이 가장 많이 된 길 · Claude Code 샌드박스도 됨 | 창을 모두 닫으면 잠시 뒤 WSL 이 멈춘다(그동안 수집기도 쉰다) |
| PowerShell 직접 | PowerShell + Git Bash | 작업 스케줄러 | WSL 없이 · 로그온한 동안 늘 돈다 | change 도구 · 감시 · 훅에 Git Bash 가 필요 · 버림 작업 트리 자동 정리 안 됨 |

## WSL2 로 설치하기(권장)

1. **WSL2 와 Ubuntu** — PowerShell 을 「관리자로 실행」해 한 번:
   ```powershell
   wsl --install -d Ubuntu
   ```
   다시 시작하라고 하면 다시 시작하고, 열린 Ubuntu 창에서 리눅스 사용자 이름 · 비밀번호를 만든다(사람 몫).
2. **systemd 켜기(권장)** — 수집기를 systemd 타이머로 돌리려면. 요즘 Ubuntu 는 이미 켜져 있다(`systemctl --user status` 가 되면 켜진 것).
   꺼져 있으면 Ubuntu 창에서:
   ```bash
   printf '[boot]\nsystemd=true\n' | sudo tee -a /etc/wsl.conf
   ```
   PowerShell 에서 `wsl --shutdown` 뒤 Ubuntu 창을 다시 연다. 켜지 않아도 된다 — 그때는 crontab 으로 돌고, 창을 열 때마다 `sudo service cron start` 가 필요하다.
3. **준비물** — Ubuntu 창에서(Node 는 20 이상이어야 해서 apt 기본판 대신 NodeSource 를 쓴다):
   ```bash
   sudo apt update && sudo apt install -y git python3 curl cron gh
   curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash - && sudo apt install -y nodejs
   mkdir -p ~/.local && npm config set prefix ~/.local && npm i -g @fission-ai/openspec@1.3.1
   curl -fsSL https://claude.ai/install.sh | bash
   ```
   `~/.local/bin` 이 PATH 에 없으면 `echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc` 뒤 창을 다시 연다.
4. **저장소는 리눅스 홈에** — `/mnt/c/…`(Windows 드라이브) 아래는 느리고 실행 비트 · 줄바꿈이 꼬인다.
   ```bash
   mkdir -p ~/work && cd ~/work
   git clone https://github.com/uengine-oss/software-factory.git && cd software-factory && claude "소프트웨어 공장 설치해 줘"
   ```
   그 뒤는 맥과 같다(튜토리얼 2장). Windows 의 VS Code 에서 열려면 그 폴더에서 `code .`(WSL 확장).
5. **브라우저** — 미리 보기판(`python3 install/preview.py`)은 Windows 브라우저의 `http://localhost:8791` 로 열린다.
   구글 연결(`auth.py login`)에서 브라우저가 저절로 안 열리면 출력된 주소를 Windows 브라우저에 붙여 넣고 「허용」한다(되돌아오는 `127.0.0.1` 주소는 WSL 로 이어진다).
6. **늘 돌리기** — WSL 은 마지막 창을 닫으면 잠시 뒤 멈춘다. 일하는 동안 Ubuntu 창(또는 그 안의 Claude Code)을 열어 둔다.
   대시보드에서 누른 일은 시트에 쌓였다가 수집기가 다시 돌 때 처리된다(잃지 않는다).

## PowerShell 로 직접 설치하기

> 이 길은 GitHub Actions 의 Windows(windows-latest · Windows PowerShell 5.1 · 파이썬 3.12)에서 처음부터 끝까지 돈다 — `install.ps1` → 메모리 씨앗(`C--…`) → `doctor.ps1` → Git Bash 의 `install.sh` · change 도구 → 수집기 시험 → 설치 시험 → 작업 스케줄러 올리기 · 한 회차 · 내리기(`.github/workflows/cross-platform.yml`). 회사 PC 에서 막히면 doctor 결과(`install\doctor.ps1 --quick`)를 그대로 보내 달라. WSL2 길은 Ubuntu 24.04 · Debian 12 새 컨테이너에서 설치 → 점검 → 1분마다 실행 → 해제까지 확인했다.

```powershell
winget install Git.Git OpenJS.NodeJS.LTS Python.Python.3.12 GitHub.cli
# 새 PowerShell 창을 연다(PATH 반영)
npm i -g @fission-ai/openspec@1.3.1
irm https://claude.ai/install.ps1 | iex
git clone https://github.com/uengine-oss/software-factory.git
cd software-factory
powershell -ExecutionPolicy Bypass -File install\install.ps1        # -NoVideo · -Force · -User
claude "소프트웨어 공장 설치해 줘"
```

- 파이썬은 `python`(또는 `py -3`)으로 부른다. Windows 에는 `python3` 가 없거나 Microsoft Store 안내만 띄우는 별칭이 있다 — 설정 → 앱 → 「앱 실행 별칭」에서 끈다.
- 초기 설정 안내는 `python install\setup.py`(다음 할 일) · `python install\setup.py go`(할 수 있는 단계를 끝까지) · `later`(나중에 켤 것)다. 대시보드는 `python change-board\collector\dashboard.py open`.
- 점검은 `powershell -ExecutionPolicy Bypass -File install\doctor.ps1 --quick`(Git Bash 가 있으면 `bash install/doctor.sh --quick` 도 같다).
- 한국어가 깨지면 `setx PYTHONUTF8 1` 뒤 창을 다시 연다(install.ps1 · doctor.ps1 · 작업 스케줄러 작업은 알아서 UTF-8 로 돈다).
- 1분마다: `python change-board\collector\schedule.py install` 이 작업 스케줄러에 작업(이름 = `CHANGEBOARD_LABEL`)을 올린다.
  `pythonw` 로 돌아 창이 뜨지 않고, 로그온한 동안 · 노트북 배터리에서도 돈다. 결과는 `<상태 폴더>\launchd.out`, 상태는 `schedule.py status`.

### 되는 것과 안 되는 것

| 무엇 | PowerShell 직접(Git Bash 없음) | + Git for Windows(Git Bash) | WSL2 |
|---|---|---|---|
| 설치(`install.ps1`) · 메모리 씨앗(`C--Users-…`) · 점검(`doctor.ps1`) | 됨 | 됨(`install.sh` · `doctor.sh` 도) | 됨 |
| 수집기 · 1분마다 · 시트 · 대시보드 | 됨(작업 스케줄러) | 됨 | 됨 |
| change 도구(`new-change.sh` · `review-request.sh` · `ask.sh` · `qa.sh`) | **안 됨** | 됨(python3 대신 python 을 알아서 씀) | 됨 |
| 감시(`watch.sh` — Claude Code 의 Monitor 도구) | **안 됨**(Monitor 도구는 Git Bash 가 있어야 켜진다) | 됨 | 됨 |
| 세션 시작 훅(`load-env.sh` — `.env` 설정값을 명령에 넘김) | **안 됨**(훅이 PowerShell 로 돈다) | 됨 | 됨 |
| 코드 · 스펙 그래프(선택 — `install.ps1 -WithCodeGraph` · `change-board\tools\code-graph\install.py`) | 됨(가상 환경은 `%LOCALAPPDATA%\change-board\code-graph`, 한 시간마다 갱신은 작업 스케줄러) | 됨 | 됨 |
| 학습용 회사(선택 — `python install\setup.py company on`) | 제품 셋 · 방문 기록 수집 · 결과 화면은 됨. 요청을 change 로 만들려면 Git Bash 가 필요 | 됨 | 됨 |
| 버림 change 의 작업 트리 자동 정리 | **안 됨** — 쓰는 중인 프로세스를 볼 수 없어 안전하게 지우지 않는다(「지우지 못함(프로세스를 확인하지 못함)」) | 안 됨(같은 이유) | 됨(`/proc`) |
| 영상 도구(Playwright · ffmpeg) · 받아쓰기(whisper) | 이 판에서 확인하지 않음 | 확인하지 않음 | 리눅스와 같음 |
| AI CTO(선택 — `install/ai_cto.py on`) | **안 됨** — 아직 Windows에서는 쓸 수 없다(켜려고 하면 그렇게 알려 준다) | 안 됨(같은 이유) | 리눅스와 같음(자동 시험만 통과, 화면은 사람이 확인하지 않음) |
| 조사 스킬의 셸 스크립트(tech-spike 등) | 안 됨 | 됨 | 됨 |

그래서 PowerShell 로 시작했더라도 **Git for Windows 는 꼭 설치한다**(`winget install Git.Git` — git 과 Git Bash 가 함께 온다). Claude Code 는 Git Bash 를 찾으면 Bash 도구로 쓰고, 못 찾으면 `settings.json` 의 `env.CLAUDE_CODE_GIT_BASH_PATH` 로 알려 준다.

### Windows에서 학습용 회사 실행하기

다음 명령으로 학습용 회사의 저장소 셋을 만들고 제품을 실행한다. 실행한 제품에 접속할 주소도 확인할 수 있다.

```powershell
python install\setup.py company on        # 저장소 셋을 company\ 에 만들고 대시보드에 등록
python install\setup.py company open      # 켜고 주소를 알림
python install\setup.py company off       # 멈추고 대시보드에서 뺌
```

- Node 20.19 이상이 필요하다. `winget install OpenJS.NodeJS.LTS`로 설치할 수 있다. 기업용 제품까지 만들려면 JDK 17 이상도 필요하며, `winget install EclipseAdoptium.Temurin.21.JDK`로 설치할 수 있다. 설치한 뒤에는 명령을 입력할 창을 새로 연다.
- 기업용 저장소에서 명령을 직접 실행할 때는 `./mvnw` 대신 `mvnw.cmd`를 쓴다. 예를 들어 시험을 실행하는 명령은 `.\mvnw.cmd test`다.
- 설치 묶음을 Windows 서버에서 실행할 때는 `bin\muldang.ps1`을 쓴다. 묶음 안의 설치 안내는 리눅스 서버를 기준으로 작성되어 있다.
- GitHub Actions에서 학습용 회사를 켜고 끄는 동작과 세 제품의 시험을 Windows에서 실행하도록 설정해 두었다. 다만 2027-01-02 현재 한 번도 실행되지 않았다. 사람이 Windows에서 직접 켜 본 적도 없다.

## 자주 막히는 곳

| 보이는 것 | 이유 | 할 일 |
|---|---|---|
| `$'\r': command not found` · `pipefail\r` | `.gitattributes` 가 없던 옛 판을 `core.autocrlf=true` 로 받아 `.sh` 가 CRLF | `git rm -r --cached -q . ; git reset --hard`(바꾼 파일은 먼저 커밋) |
| 메모리 씨앗이 `-c-Users-…` 폴더에 | 옛 install.sh 가 Git Bash 경로로 이름을 계산함. Claude Code 는 `C--Users-…` | 새 판 `install.ps1` 또는 `install.sh` 를 다시. 옛 폴더는 지워도 됨 |
| `python3` 를 못 찾음 · 스토어가 열림 | Windows 에는 `python3` 가 없다 | `python` · `py -3`. 스크립트 · change 도구는 알아서 고른다 |
| 작업 스케줄러 작업이 「등록됐지만 돌지 않음」 | 작업이 꺼졌거나 로그온하지 않음 | `python change-board\collector\schedule.py install` 로 다시 쓴다 |
| `bash` 가 WSL 을 연다 | `C:\Windows\System32\bash.exe` 는 WSL 이다 | Git Bash(`C:\Program Files\Git\bin\bash.exe`)를 쓴다. doctor 는 Git Bash 를 따로 찾는다 |

## 자동 메모리 폴더 이름

Claude Code 는 저장소 경로에서 글자 · 숫자가 아닌 것을 모두 `-` 로 바꾼 이름의 폴더에 자동 메모리를 둔다(작업 트리 · 하위 폴더는 저장소 하나로 묶임).

| 어디서 | 저장소 경로 | 메모리 폴더 |
|---|---|---|
| macOS | `/Users/kim/work/acme` | `~/.claude/projects/-Users-kim-work-acme/memory` |
| Linux · WSL2 | `/home/kim/work/acme` | `~/.claude/projects/-home-kim-work-acme/memory` |
| Windows | `C:\Users\kim\work\acme` | `%USERPROFILE%\.claude\projects\C--Users-kim-work-acme\memory` |

`install/claude_paths.py` 가 이 규칙(+ `CLAUDE_CONFIG_DIR` · `autoMemoryDirectory` · 200자 넘는 이름)으로 계산해 씨앗을 복사한다. 확인: `python install/claude_paths.py memory-dir`.
