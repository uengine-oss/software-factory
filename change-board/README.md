# 소프트웨어 공장

요청 1건 = OpenSpec change 1건. 등록한 저장소들의 열린 change(작업 트리의 미커밋 포함 · PR · main)를 1분마다 모아 이 컴퓨터의 대시보드(구글을 연결했으면 시트에도)에 비추고,
정적 대시보드로 본다. 대시보드에서 누른 일(새 요청 · 문서 승인 · 거절 · Accept · 피드백 · 보류 · 버림)은 시트 「받은 사건」 탭의 한 줄이 되고,
수집기가 처리한 뒤 오케스트레이터(채팅 세션)에게 `inbox.jsonl` 한 줄로 알린다.
Accept 를 받으면 수집기가 archive · 병합한다. 운영 반영(선택 — 약속 v1.6)을 켜면 change 폴더 `deploy.json` 에 적힌 운영 SQL · 사이트 가지 ·
배포 PR · 배포 확인까지 한다. 켜는 법은 `software-factory` 12, 약속은 `docs/CONTRACT.md` 「운영 반영」.

| 폴더 | 무엇 |
|---|---|
| `collector/` | 수집기(파이썬 표준 라이브러리만) — `collect.py`(한 회차) · `schedule.py`(1분마다 — 맥 launchd · 리눅스 systemd 타이머 또는 crontab · Windows 작업 스케줄러, 옛 이름 `launchd.py`) · `dashboard.py`(이 컴퓨터의 대시보드 — 구글 없이) · `auth.py`(구글 연결) · `repos.example.json` · `tests/` |
| `dashboard/` | 정적 대시보드 — `tools/build.mjs`(배포판 · 미리 보기판) · `tools/test.mjs`(가짜 구글로 도는 시험) · `tools/shoot.mjs`(미리 보기 사진) |
| `docs/CONTRACT.md` | 수집기 ↔ 시트 ↔ 대시보드 약속(단계 · 스냅숏 · 시트 탭 · 받은 사건 · 역할 · 검수 요청 · 운영 반영). 바꿀 때는 이 문서를 먼저 고친다 |

## 설정(작업 공간 `.env` 의 `CHANGEBOARD_*` — 환경 변수가 있으면 그것이 먼저)

| 이름 | 뜻 | 기본 |
|---|---|---|
| `CHANGEBOARD_STATE_DIR` | 스냅숏 · 로그 · `inbox.jsonl` · 사건 처리 기록 | `<작업 공간>/.change-board/state` |
| `CHANGEBOARD_CONFIG_DIR` | `sheet.json`(시트 ID) · `token.json` · `client_secret.json` · `owners.json` · (선택) `deploy.json` 운영 반영 설정 — 모양은 `install/deploy.example.json` (0700) | `<작업 공간>/.change-board/config` |
| `CHANGEBOARD_SOURCE_CRED_DIR` | 토큰 원본을 다른 폴더에서 읽기만 할 때 | 설정 폴더 그 자체 |
| `CHANGEBOARD_REPOS` | 등록 저장소 목록 | `change-board/collector/repos.json`(견본에서 복사, 커밋하지 않음) |
| `CHANGEBOARD_LABEL` | 주기 실행 라벨 — launchd 라벨 · systemd 유닛 · crontab 표시 · 작업 스케줄러 이름(작업 공간마다 달라야 함) | `local.changeboard.<작업 공간 폴더 이름>` |
| `CHANGEBOARD_SHEET_TITLE` | 첫 회차에 만들 시트 제목 | `소프트웨어 공장` |
| `CHANGEBOARD_DOMAIN` | 회사 Google Workspace 도메인(대시보드 로그인 · 첨부 공유 · `domain_edit`) | 없음(공유 안 함) |
| `CHANGEBOARD_CLIENT_ID` | 대시보드 OAuth 웹 클라이언트 ID(비밀값 아님) | 없음 |
| `CHANGEBOARD_COLLECT` | change 도구가 부를 `collect.py` | `change-board/collector/collect.py` |

## 자주 쓰는 명령(작업 공간 루트에서)

```bash
python3 change-board/collector/auth.py login --client-json <내려받은 JSON>   # 사람이 브라우저에서 허용
python3 change-board/collector/collect.py --gh-now --print                   # 한 회차(첫 회차에 시트를 만든다)
python3 change-board/collector/schedule.py install | status | uninstall       # 1분마다
python3 -m unittest discover -s change-board/collector/tests -t change-board/collector/tests   # 수집기 시험
node change-board/dashboard/tools/test.mjs --shots /tmp/cb-shots              # 대시보드 시험(Playwright — tools/deps.mjs)
node change-board/dashboard/tools/build.mjs <출력 폴더> --base /change-board/ # 배포판(.env 의 시트 · 도메인 · 클라이언트 ID)
node change-board/dashboard/tools/build.mjs <출력 폴더> --preview <상태 폴더>/snapshot.json   # 로컬 미리 보기판
```

처음에는 `bash install/setup.sh` 가 안내한다. 절차 전체(구글 연결 · 시트 · 수집기 · 대시보드 배포)는 설치 스킬 `software-factory` 과 튜토리얼 4장에 있다.
