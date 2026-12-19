---
name: where-things-live
description: (회사가 채움) 결정 기록·스펙·시험 카탈로그·소프트웨어 공장·시트·영상·설명서가 있는 곳 — 자리표시자를 우리 회사의 값으로 바꾼다
metadata:
  type: reference
---
| 무엇 | 어디 |
|---|---|
| 결정 기록 | `<YOUR_DECISIONS_REPO>` 의 `docs/decisions/YYYY-MM.md` (항목 `D-MMDD-NN`, 형식은 같은 폴더의 README) |
| 스펙 | 제품 저장소 `openspec/specs/<capability>/spec.md`, 증거는 그 아래 `e2e/`, 프로젝트 헌법은 `openspec/config.yaml` |
| 시험 카탈로그 | 제품 저장소 `e2e/README.md` 「테스트 카탈로그」 (`F-XX-NN`), 결과는 `e2e/results/` |
| 아키텍처 그림 · 영상 대본 | 제품 저장소 `docs/architecture/<기능>/` |
| 요청 · 진행 | 저장소마다 `openspec/changes/<이름>/`(요청 1건 = change 1건), 끝난 것은 `openspec/changes/archive/` · 스킬 `change-board` |
| 소프트웨어 공장 | 수집기 `change-board/collector/`(1분마다 — `schedule.py status`), 상태 · 설정 폴더는 `.env` 의 `CHANGEBOARD_STATE_DIR` · `CHANGEBOARD_CONFIG_DIR`(기본 `.change-board/`) |
| 소프트웨어 공장 시트 · 대시보드 | 시트 주소는 `bash install/doctor.sh --quick` 의 「시트」 줄, 대시보드는 `<YOUR_DASHBOARD_URL>` |
| 첨부(그림 · 녹화) | 드라이브 「작업 요청 첨부/<change 이름> · 제목」 ([[upload-media-to-drive-by-issue]]) |
| 영상 | `<YOUR_YOUTUBE_CHANNEL>` (기본은 일부 공개), 7일이 지난 원본은 `<YOUR_VIDEO_DRIVE_FOLDER>` (스킬 `video-cleanup`) |
| 튜토리얼 · 제품 페이지 | `<YOUR_DOCS_SITE>` · `<YOUR_DOMAIN>` |
| 배포 설정 | `<YOUR_DEPLOY_REPO>` (GitOps) |
| 설치 · 운영 설명서 | 제품 저장소 `install/` · `.env.example` ([[settings-to-manuals]]) |
| 공개 저장소 목록 | `<YOUR_PUBLIC_REPOS>` ([[public-repo-no-live-vuln]]) |
