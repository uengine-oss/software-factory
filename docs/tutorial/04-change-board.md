# 4장. 소프트웨어 공장 — 수집기 · 시트 · 대시보드

> 수집기가 1분마다 등록된 저장소의 change 폴더를 읽고, 대시보드가 그것을 보여 줍니다. 혼자 쓸 때는 이 컴퓨터의 대시보드(2장)면 됩니다. **이 장은 여러 사람이 함께 보도록 구글 시트를 연결하는 방법**입니다. 저장소 등록 → 구글 연결 → 역할과 첫 시트 → 1분마다 돌리기 → 배포판 대시보드 순서로 진행합니다.

구글을 연결하면 소프트웨어 공장은 세 부분으로 구성됩니다. 연결하지 않으면 가운데 시트가 빠지고, 이 컴퓨터의 대시보드가 수집기의 자료를 바로 보여 줍니다(누른 것은 이 컴퓨터의 사건 장부로 가서 똑같이 처리됩니다).

```
등록 저장소의 openspec/changes/*  ── 수집기(1분마다) ──▶  구글 시트 「소프트웨어 공장」  ──▶  대시보드
 (작업 트리 · PR 브랜치 · main)                          변경 · 문서 · 받은 사건 · 정보 · 역할
              ▲                                                         │
              └── 수집기가 처리(승인 줄 · 병합 · archive) ◀── 「받은 사건」 ◀── 사람이 누른 단추
```

- **수집기**(`change-board/collector/`)는 Python 표준 라이브러리로 작동합니다. 시트에 쓰는 것은 수집기뿐입니다.
- **시트**는 사람이 고치지 않습니다. 예외는 「역할」 탭 하나로, 시트 주인이 체크박스를 고칩니다.
- **대시보드**(`change-board/dashboard/`)는 정적 페이지입니다. 단추를 누르면 「받은 사건」 탭에 한 줄을 덧붙이고, 수집기가 다음 회차(1분 안)에 그 줄을 처리합니다.

## ① 말로 시키기

「초기 설정 해 줘」를 이어서 하면 Claude가 아래 순서로 진행합니다. 단계마다 따로 말해도 됩니다.

### 3단계 — 지켜볼 저장소

```text
notes-app 을 소프트웨어 공장에 등록해 줘. ~/work/notes-app 에 있고 GitHub 은 ganasoft/notes-app 이야.
```

Claude는 `repos.json`에 한 줄을 적고, 그 저장소에 `openspec/`이 없으면 OpenSpec을 초기화합니다. 생긴 파일을 그 저장소에 커밋할지는 사람에게 알립니다.

```bash
cd ~/work/notes-app && openspec init --tools claude
```

OpenSpec CLI부터 없다면 간단히 「OpenSpec 설치해 줘」라고 말하면 됩니다.

### 4단계 — 보드 설정값

기본값으로 충분하면 건너뜁니다. 회사 계정끼리 시트와 첨부를 보려면 도메인을 넣습니다.

```text
보드 시트 제목은 「가나소프트 소프트웨어 공장」로 하고, 회사 도메인은 example.com 이야.
```

```bash
python3 install/envset.py CHANGEBOARD_SHEET_TITLE="가나소프트 소프트웨어 공장" CHANGEBOARD_DOMAIN=example.com
```

맥 한 대에 작업 공간이 여러 개 있으면 `CHANGEBOARD_LABEL`과 상태 · 설정 폴더가 서로 달라야 합니다. 기본값이 이미 작업 공간마다 다르게 정해집니다(`<작업 공간>/.change-board/`, `local.changeboard.<폴더 이름>`).

### 5단계 — 구글 연결

```text
구글 연결해 줘
```

Claude가 사람에게 할 일을 안내합니다.

1. Google Cloud 콘솔에서 프로젝트 하나를 고르고(없으면 새로 만들고) 「API 및 서비스」에서 **Google Sheets API**와 **Google Drive API**를 사용 설정합니다.
2. 「OAuth 동의 화면」을 만듭니다. 회사 Workspace라면 사용자 유형을 「내부」로, 개인 계정이라면 「외부」로 하고 시험 사용자에 본인을 넣습니다.
3. 「사용자 인증 정보」 → 「OAuth 클라이언트 ID 만들기」 → 유형 **데스크톱 앱** → JSON을 내려받고, 그 파일 경로를 채팅으로 알려 줍니다.

경로를 받으면 Claude가 로그인 창을 띄우고 기다립니다(최대 5분).

```bash
python3 change-board/collector/auth.py login --client-json <내려받은 JSON 경로>
python3 change-board/collector/auth.py status
```

요청하는 권한 범위는 `drive.file`(이 앱이 만든 파일만)과 `spreadsheets` 두 가지입니다. 토큰은 설정 폴더의 `token.json`(0600)에만 저장됩니다.

### 6단계 — 역할과 첫 시트

```text
역할 정할게. PO 는 po@example.com, UI/UX 는 uiux@example.com, 아키텍트는 architect@example.com 이야.
```

Claude는 설정 폴더에 `owners.json`이 없을 때만 씁니다. 메일 주소는 출력하지도 커밋하지도 않습니다. 그다음 첫 수집 회차를 돌려 시트를 만듭니다.

```bash
python3 change-board/collector/collect.py --gh-now --print
bash install/doctor.sh --quick | grep -A1 "시트"
```

첫 회차에서 시트가 만들어지고, 「역할」 탭에는 `owners.json`의 계정마다 세 역할이 모두 체크된 줄이 들어갑니다. Claude는 시트 주소를 알려 주며 「시트 「역할」 탭에서 사람마다 맡을 역할만 체크로 남겨 주세요. 그 뒤로는 탭이 기준이에요」라고 안내합니다.

### 7단계 — 1분마다

```text
수집기 1분마다 돌게 올려 줘
```

```bash
python3 change-board/collector/schedule.py install
python3 change-board/collector/schedule.py status
```

`install`은 다시 돌려도 됩니다. 운영체제마다 알맞은 주기 실행을 새로 쓰고, `.env`의 `CHANGEBOARD_*` 값(비밀값 이름은 빼고)을 그 작업의 환경으로 옮깁니다. 2분쯤 뒤에 `status`로 스냅숏이 새로 생겼는지 확인합니다.

| 운영체제 | 올리는 것 | 확인 · 주의 |
|---|---|---|
| macOS | launchd 사용자 작업 `~/Library/LaunchAgents/<라벨>.plist` | 맥이 잠자면 쉬었다가 깨면 이어 돕니다 |
| Linux · WSL2(systemd 켬) | systemd 사용자 타이머 `~/.config/systemd/user/<라벨>.timer` · `.service` | 로그아웃한 뒤에도 돌리려면 `loginctl enable-linger $USER`. WSL 은 창을 모두 닫으면 잠시 뒤 멈춥니다 |
| Linux · WSL2(systemd 없음) | `crontab` 한 줄(끝에 `# changeboard:<라벨>`) | cron 데몬이 돌아야 합니다(`sudo service cron start`) |
| Windows(PowerShell) | 작업 스케줄러 작업(이름 = 라벨) — `pythonw` 로 돌아 창이 뜨지 않습니다 | 로그온한 동안만 돕니다. 노트북 배터리에서도 돕니다 |

Windows 에서는 `python3` 대신 `python` 으로 씁니다. 주기 실행이 없는 곳(컨테이너 등)에서는 창을 열어 둔 동안만 `python3 change-board/collector/schedule.py loop` 로 돌립니다. 쓸 내용만 보려면 `install --print`, 방법을 고르려면 `install --via launchd|systemd|cron|schtasks` 입니다(옛 이름 `launchd.py` 도 같은 명령).

### 8단계 — 대시보드

```text
대시보드 미리 보기 보여 줘
```

**미리 보기판**은 지금 스냅숏으로 바로 볼 수 있고, 로그인이 없습니다. 실제 데이터가 들어 있으므로 공개된 곳에는 두지 않습니다(빌드 도구가 공개 위치를 거절합니다).

```bash
node change-board/dashboard/tools/build.mjs <scratchpad>/cb-preview --preview <상태 폴더>/snapshot.json
python3 -m http.server <빈 포트> --bind 127.0.0.1 -d <scratchpad>/cb-preview
```

```text
대시보드 배포판 만들어 줘
```

**배포판**은 회사 계정으로 로그인해서 엽니다. 사람은 Cloud 콘솔에서 「OAuth 클라이언트 ID 만들기」 → 유형 **웹 애플리케이션**을 고르고, 「승인된 JavaScript 원본」에 대시보드를 올릴 주소(예: `https://<YOUR_DOMAIN>`)를 넣은 뒤 클라이언트 ID를 알려 줍니다. 클라이언트 ID는 비밀값이 아니며, 비밀 키는 만들지 않습니다.

```bash
python3 install/envset.py CHANGEBOARD_CLIENT_ID=<클라이언트 ID>
node change-board/dashboard/tools/build.mjs <출력 폴더> --base /change-board/
node change-board/dashboard/tools/test.mjs
```

회사 사이트 저장소에 커밋하고 푸시하는 등 실제로 올리는 일은 사람이 승인할 때만 합니다. 올린 뒤에는 사람이 회사 계정으로 로그인해 보드가 열리는지 봅니다.

## ② 화면

### 시트

| 탭 | 무엇 | 누가 쓰나 |
|---|---|---|
| 변경 | 한 행 = change 하나(key · 저장소 · 이름 · 제목 · 단계 · PR · CI · 진행 · 영상 · 승인 · 거절 …) | 수집기 |
| 문서 | change마다 proposal · design · spec:<capability> · tasks · record 본문 | 수집기 |
| 받은 사건 | 대시보드가 덧붙인 줄(시각 · 누가 · key · 종류 · 글)과 수집기의 처리 시각 · 처리 결과 | 대시보드가 덧붙이고 수집기가 처리 |
| 정보 | 마지막 수집 시각 · 수집한 맥 · 수집기 판 · change 수 · 단계별 수 · 등록 저장소 | 수집기 |
| 역할 | 이메일 · 이름(선택) · po · uiux · architect 체크박스 | 시트 주인(직접) |

「역할」 탭에서는 사람마다 한 줄에 체크박스로 역할을 고릅니다. 체크박스를 쓰는 까닭은 `po` · `uiux` · `architect`를 직접 입력하다가 잘못 적을 일이 없기 때문입니다. 이름 칸을 채우면 승인 줄과 화면에 메일 주소 대신 그 이름이 보입니다.

시트는 처음에 아무에게도 공유되지 않습니다. 동료가 대시보드로 보려면 시트 주인이 회사 도메인에 보기 권한으로 공유합니다.
보기 권한으로만 공유하면 「받은 사건」에 줄을 덧붙일 수 있는 사람은 주인뿐입니다. 역할이 있는 다른 사람도 단추를 누르게 하려면 설정 폴더 `sheet.json`의 `"domain_edit": true`(기본 꺼짐)를 켭니다. 그러면 수집기가 먼저 탭 보호를 설정한 뒤 도메인에 편집 권한을 부여합니다. 실제 권한 검사는 수집기가 맡습니다. 회차마다 「누가」를 「역할」 탭으로 다시 확인하고, 대시보드는 단추를 숨기기만 합니다.

### 대시보드

- 상단: 「새 요청」 · 「새로 읽기」 · 보드/목록 보기 전환
- 요약 칸: 「열린 change」 · 「승인 기다림」 · 「검수 대기」 · 「병합 실패」 · 「미커밋 있음」 · 「오늘 바뀐 것」
- 「접수 대기」 줄: 대시보드에서 보냈지만 아직 change가 되지 않은 요청(5장)
- 보드: 단계 열 10개. 넓은 화면에서도 다 들어가지 않으면 보드만 옆으로 스크롤되고, 휴대폰에서는 열 하나가 화면 폭을 채웁니다
- 카드를 누르면 자세히 보기가 열려 문서(마크다운과 Mermaid 그림) · 승인 줄 · 단추가 보입니다

시트에 쓸 권한이 없는 사람에게는 단추 옆에 「소유자만」이, 역할이 없는 사람에게는 「역할 없음」이 보입니다. 미리 보기판에서는 단추를 눌러도 요청이 전송되지 않는다는 안내가 나옵니다.

### schedule.py status

```
local.changeboard.ganasoft-ax: 올라 있음 · plist ~/Library/LaunchAgents/…      (리눅스: systemd 타이머 … · Windows: 작업 스케줄러 …)
스냅숏: 3건 · 2026-12-07T10:20:01+09:00 · 14초 전
시트: 연결됨(주소 숨김)
로그 끝:
  …
```

## ③ 만들어진 것 읽기

### repos.json

```json
{
  "repos": [
    {"short": "notes", "repo": "ganasoft/notes-app", "paths": ["~/work/notes-app"]},
    {"short": "handbook", "repo": null, "paths": ["~/work/handbook"]}
  ]
}
```

- `short`는 change key의 앞부분입니다(영문 소문자 · 숫자 · `-`). key는 `notes/add-dark-mode-toggle`처럼 됩니다. `auto`는 약속된 낱말이라 약칭으로 쓰지 않습니다.
- `repo`가 `null`이면 원격이 없는 저장소입니다. PR 없이 로컬 `main`으로 병합합니다(7장).
- `paths`는 이 맥의 로컬 클론입니다(`~` 사용 가능). 수집기는 그 클론의 작업 트리를 모두 읽습니다.
- `"enabled": false`는 건너뜁니다. `"direct_archive": true`는 코드 없는 change의 Accept가 archive 커밋을 원격 main에 바로 푸시해도 되는 저장소에만 켭니다. main에 푸시하면 운영 배포가 일어나는 저장소에는 켜지 않습니다.
- 견본의 자리표시자 줄이 남아 있으면 doctor가 [실패]로 알립니다.

### .env의 CHANGEBOARD_*

| 이름 | 비우면 |
|---|---|
| `CHANGEBOARD_STATE_DIR` | `<작업 공간>/.change-board/state` |
| `CHANGEBOARD_CONFIG_DIR` | `<작업 공간>/.change-board/config` |
| `CHANGEBOARD_REPOS` | `change-board/collector/repos.json` |
| `CHANGEBOARD_LABEL` | `local.changeboard.<작업 공간 폴더 이름>` |
| `CHANGEBOARD_SHEET_TITLE` | 첫 회차에 만들 시트 제목 |
| `CHANGEBOARD_DOMAIN` | 비우면 공유하지 않음(나만 봄). 대시보드 로그인도 이 도메인으로 묶임 |
| `CHANGEBOARD_CLIENT_ID` | 대시보드 배포판의 OAuth 웹 클라이언트 ID |
| `CHANGEBOARD_SOURCE_CRED_DIR` | 이미 다른 작업 공간에 구글 토큰이 있으면 그 폴더(읽기만 — 5단계를 건너뜀) |

### 상태 폴더와 설정 폴더

두 폴더는 Claude가 열어 보지 않습니다. 이름만 알아 둡니다.

- 설정 폴더: `sheet.json`(시트 ID · 주소) · `token.json` · `client_secret.json` · `owners.json`
- 상태 폴더: `snapshot.json` · `inbox.jsonl`(오케스트레이터에게 가는 알림) · `events.json` · `actions.json` · `holds.json` · `requests.json` · `feedback/` · `collector.log`

### 단계 열 10개

수집기가 change마다 단계를 계산합니다. 기준 문서는 `change-board/docs/CONTRACT.md` 「단계」 절입니다.

| 단계 | 언제 |
|---|---|
| 접수 | proposal에 아직 요청 원문만 있고 해석이 없을 때 |
| proposal 검토 | 해석을 쓴 proposal이 PO 승인을 기다릴 때 |
| spec 검토 | 계획 검토 change에서 proposal이 승인되고 spec 승인(비즈니스 그룹)을 기다릴 때 |
| design 검토 | 계획 검토 change에서 spec이 승인되고 design 승인(아키텍트)을 기다릴 때 |
| 구현 중 | 작업 트리에서 일하는 중이고 아직 검수 요청 전이거나, PR이 초안일 때 |
| 검수 대기 | 초안이 아닌 열린 PR이 있거나, PR 없는 change의 record.md에 검수 요청 줄이 있을 때. **Accept는 이 단계에서만 받습니다** |
| 병합 실패 | 열린 PR이 충돌하거나 필수 CI가 실패했을 때 |
| 스펙 반영 대기 | PR은 병합됐지만 change가 아직 archive되지 않았을 때 |
| 종료 | archive됨(30일 동안만 보임) |
| 버림 | PR이 병합 없이 닫혔거나 proposal이 거절됐을 때(30일 동안만 보임) |

계획 검토가 아닌 change도 이미 구현 흔적이 있으면 proposal 승인 전이라도 「구현 중」으로 갑니다. 구현 흔적이란 열린 PR · 검수 요청 줄 · tasks.md 체크 · record.md의 작업 기록 · openspec/ 밖의 커밋이나 미커밋 변경을 말합니다. 이때 카드에는 「proposal 승인 전」이 붙습니다.

## 확인 문제

1. 시트의 칸이 틀려 보입니다. 시트에서 직접 고치나요?
2. 도메인에 보기로만 공유한 시트에서 PO 하윤이 Accept를 눌렀는데 보내지지 않습니다. 무엇을 켜야 하나요?
3. 원격이 없는 저장소를 등록할 때 `repos.json`의 `repo`에는 무엇을 적나요?

<details><summary>정답</summary>

1. 고치지 않습니다. 시트는 수집기만 씁니다. 원본인 change 폴더의 내용이 맞는지 확인하고, 틀렸으면 Claude에게 말해 그 change를 고치게 합니다. 사람이 손으로 고치는 탭은 「역할」 하나뿐입니다.
2. 하윤이 시트 주인이 아니라면 「받은 사건」에 쓸 수 없습니다. `sheet.json`의 `"domain_edit": true`를 켜면, 수집기가 보호를 설정한 뒤 역할이 있는 사람에게 「받은 사건」을 열어 줍니다.
3. `null`을 적습니다. PR 없이 로컬 `main`으로 병합하는 저장소가 됩니다.

</details>

이전: [3장. 우리 회사에 맞추기](03-customize.md) · 다음: [5장. 요청 → change](05-request-to-change.md)
