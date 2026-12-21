# 공장에 CS와 AI CTO 연결하기

공개판의 선택 기능입니다. macOS에서 전용 계정으로 설치하고 `~/workspace/` 아래에 `software-factory`, `cs-assistant`, `ai-cto`, `process-gpt-lite`를 나란히 둡니다. 기본 공장과 CS용 수집기를 같은 시트에 동시에 연결하지 마세요. CS용 수집기는 `~/.claude/change-board`와 `~/.config/change-board`를 사용합니다. 기존 운영 장부가 없는 환경에서 시작하세요. 사내 조사 에이전트, 제품별 아키텍처 규칙, 사내 배포 절차는 제공하지 않습니다.

[처리 순서 그림](CS-sequence.md)에서 접수, 사이트 등록, 기술회의, 패치, 현장 확인을 볼 수 있습니다.

## 1. 설치와 연결

Python 3.11 이상, git, gh, Node.js 20 이상, Docker가 필요합니다. 아래 명령은 `software-factory/change-board-cs` 기준입니다. 저장소 목록 예시를 복사한 뒤 로컬 경로와 저장소 이름을 수정합니다. Google Cloud에서 Sheets와 Drive를 활성화하고 설치형 OAuth 클라이언트 JSON은 저장소 밖에 둡니다.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install google-api-python-client google-auth websockets pytest
cp -n collector/repos.example.json collector/repos.json
python collector/auth.py status
python collector/auth.py login --client-json "$HOME/.config/desktop-client.json"
```

`CHANGEBOARD_DOMAIN`에 조직의 Google 도메인을, `CS_GITHUB_ORG`에 사이트 전용 비공개 저장소를 생성할 GitHub 조직명을 지정합니다. 수집 대상과 권한을 확인하고 처음 한 번 수집한 뒤 역할 탭에서 담당자에게 cs 권한을 부여합니다. 반복 실행은 macOS에서 launchd로 등록할 수 있습니다.

```sh
python collector/collect.py --gh-now --print
python collector/launchd.py install
python collector/launchd.py status
```

`cs-assistant/docs/maintenance.md`에 따라 작업 공간과 maintenance-case 스킬을 준비하세요. 사이트 등록에는 같은 조직 설정으로 `cs-assistant`에서 실행한 `python3 poller/poll.py run`이 필요합니다. CS용 Google 시트와 위키의 ID는 로컬 cs-agent.json에서 확인하세요. 아래 빌드에 필요한 값은 셸 환경에만 둡니다. 빌드 결과는 배포 계정에서 관리하고 공개 저장소에 커밋하지 마세요.

```sh
node dashboard/tools/build.mjs "$HOME/factory-dashboard" --client-id "$CB_CLIENT_ID" --domain "$CHANGEBOARD_DOMAIN" --cs-sheet-id "$CB_CS_SHEET_ID" --cs-wiki-folder-id "$CB_CS_WIKI_FOLDER_ID" --base /factory/
```

웹 OAuth 클라이언트에 배포할 HTTPS 출처를 등록합니다. 실제 계정으로 로그인한 뒤 현장·CS 메뉴에서 등록된 사이트와 연결 상태를 확인합니다.

기존 Codex 공장 스킬이 있으면 `python tools/cs/install.py`로 계획을 확인한 뒤 `--apply`로 적용합니다. 새 설치에서는 아래처럼 공개 기본 스킬을 복사할 수 있습니다. 변경 전 파일은 .before-cs로 보관됩니다.

```sh
mkdir -p ~/.codex/skills/software-factory
cp -n ../.claude/skills/software-factory/SKILL.md ~/.codex/skills/software-factory/
python tools/cs/install.py
python tools/cs/install.py --apply
```

## 2. Codex 전용 수신기

기존 수신기가 정상이라면 두 번째 수신기를 시작하지 않는다. Codex 앱의 로컬 app-server 제어 소켓과 공용 software-factory/.claude/tools/change/watch.sh, Python의 websockets.sync.client가 필요하다. 패키지가 없으면 전용 가상환경에 websockets 15를 설치한다. 수신기는 해당 로컬 Codex 세션에서 작업을 시작할 수 있으므로 신뢰하는 공장 계정으로만 실행한다.

```sh
python3 -c 'from websockets.sync.client import unix_connect'
python3 tools/cs/receive.py --prepare
python3 -u tools/cs/receive.py
```

--prepare는 로컬 전용 대화를 생성하거나 다시 연결한다. 마지막 명령은 계속 실행된다. 종료는 해당 터미널에서 Ctrl-C로 한다. 재기동할 때 기존 전용 대화와 위치를 보존한다. 수신기를 Monitor와 동시에 사용하지 않는다.

- 원문은 ~/.claude/change-board 아래 inbox.jsonl과 voice-inbox.jsonl에 남는다. Codex는 같은 디렉터리의 codex-poll/inbox-thread에 전용 대화 ID를, board.seen과 voice.seen에 마지막 전달 행 번호를 기록한다.
- 처음에는 기존 .orchestrator-seen과 .orchestrator-voice-seen을 각각 가져온다. 기록이 비어 있으면 0부터 시작한다. 기존 행이 있는데 전달 위치가 없다면 자동 재생하지 않는다. 이전 처리 이력과 대조해 마지막 전달 완료 행 번호를 해당 .seen 파일에 한 줄로 저장한 후 재개한다. 임의로 마지막 행까지 건너뛰지 않는다.
- accepted는 대화가 수신했다는 뜻이다. 작업 완료는 CS 카드와 결과로 확인한다. AI CTO 질문은 같은 번호의 전송·대기 기록을 대조해 중복 회신을 막는다.
- active writer 오류가 나면 현재 열린 채팅을 수신 대상으로 재지정하지 않는다. 전용 대화와 watch.lock을 보유한 프로세스 수를 확인한다. 소켓 접근이나 앱 버전이 맞지 않으면 수신 위치를 유지한 채 연결부터 복구한다.

## 3. AI CTO에서 현장 질문하기

AI CTO 루트에서 README에 따라 Python 환경을 준비하고 아래 명령을 실행합니다.

```sh
./bin/ai-cto --cs --check
./bin/ai-cto --cs
```

http://127.0.0.1:7860/ 에서 고객명과 사이트명으로 질문한다. 예를 들어 “가상물류 업무 포털의 DB 판을 확인해 줘”라고 입력한다. 후보가 여러 개면 현장을 확인한다. 이미지 붙여넣기와 영상 첨부를 지원한다. 기본 모드는 로컬 받아쓰기와 Codex 직접 전달이다. 실시간 대화도 필요하면 위 실행 명령 대신 OPENAI_API_KEY가 설정된 환경에서 --realtime을 붙여 실행한다. 실시간 음성은 외부 서비스로 전송되고 비용이 발생할 수 있다. 기본 선택은 음성 입력이다.

## 4. 접수 후 무엇을 확인하나

| 요청 | 공장과 CS의 처리 | 완료 확인 |
|---|---|---|
| 사이트 추가 | 등록 지문을 공장 수신함과 대조한 후 CS 폴러가 사이트 번호를 발급한다. | 사이트 목록에 비공개 Lite 프런트 저장소와 Drive 문서 링크가 보인다. |
| 기술회의 | 담당자가 회의록을 첨부해 유지보수를 접수한다. 폴러가 해당 사건 자료를 준비한다. | 조회 범위와 인증 조건을 확인하고 검토한 계약으로 모의 서버를 만든다. |
| 유지보수 | 수집기가 확인한 사건을 Codex가 maintenance-case에 연결한다. | 분석중 카드와 시험 로그를 확인한다. 기존 기능 검사에 실패하면 전달을 중단한다. |
| 현장 결과 | 담당자가 같은 사건에 실제 조치를 남긴다. | 현장 성공을 확인하고 지원 이력과 차이를 기록한다. 재사용할 절차는 위키 검토함에 제안한다. |

Drive 폴더에 파일을 올리는 것만으로는 접수되지 않는다. 공장에는 사건 번호와 지문만 보내고 원문은 CS에 보관한다. 사이트 등록 때 문서 폴더와 저장소를 준비하며, 컨테이너는 구현할 때 연다. 공용 main에 고객별 패치를 병합하지 않는다.

## 5. 검증

```sh
python -m pytest -q tools/cs collector/tests
npm install --prefix dashboard --no-save --package-lock=false playwright mermaid
dashboard/node_modules/.bin/playwright install chromium
node dashboard/tools/test-sites.mjs --shots /tmp/cs-sites
node dashboard/tools/test-maintenance.mjs --shots /tmp/cs-maintenance
```

브라우저 시험은 모의 Google 응답을 사용합니다. 접수에서 멈추면 수집기 상태, inbox.jsonl의 검증 기록, 폴러 로그, CS 카드 순서로 확인합니다. 원문이나 고객 정보를 공용 로그에 복사하지 마세요.
