# 스킬 · 도구 목록

이 문서는 이 템플릿의 `.claude/skills/`에 있는 스킬 26개와 `.claude/tools/`의 주요 도구를 정리한 목록이다. 스킬은 요청에 맞춰 Claude Code가 알아서 고르며, `/<스킬 이름>`으로 직접 부를 수도 있다.
등급 1은 일하는 방식의 중심이므로 회사에 맞게 꼭 고쳐 쓴다. 등급 2는 문서 · 제안 · 방법론 스킬로, 그대로 써도 된다.
처음 사용하기 전에 채워야 할 값(`<YOUR_...>`)은 `install/checklist.md`에 모여 있다.

## 등급 1 — 일하는 방식

| 스킬 | 언제 쓰나 | 무엇이 나오나 | 등급 |
|---|---|---|---|
| `feature-ship-studio` | 기능 하나를 "끝까지" 완성할 때(구현 · 시험 · 스펙 · 영상 · 튜토리얼 · 제품 페이지까지). 일부만 요청해도 이 절차를 따른다 | 작업 트리의 구현과 PR, 단위 · E2E 시험과 회귀 카탈로그, change의 OpenSpec 스펙 델타, 구현 설명 영상과 데모 영상, 튜토리얼 장, 제품 페이지 카드, 변경 기록 · 메모리, `ship_check.py` 점검 결과 | 1 |
| `screen-review-ship` | 검토 의견을 음성으로 담은 화면 녹화 파일만 받았을 때 | 받아쓰기와 장면 사진, 지적 사항 목록, 수정 · 시험 · 회귀 · 스펙 · 결정 기록, 튜토리얼 반영, 운영 배포 확인, 결과 보고서 | 1 |
| `change-board` | 늘(회차를 시작할 때 · 채팅으로 기능 · 결함 · 화면 요청을 받을 때 · 감시 줄 「change 보드: …」를 받을 때). "change 만들어", "검수 요청", "감시 시작" | 요청 1건 = OpenSpec change 1건: 해석 proposal과 작업 트리 · 브랜치(`new-change.sh`), 곧바로 구현하거나 계획 검토(proposal · spec · design 승인) 뒤 구현, `review-request.sh`로 「검수 대기」. 감시 사건(새 요청 · 승인 · 거절 · 피드백 · Accept · 보류 · 버림 · 승인 요청 답 · 질문 · 추가 연구) 처리, 승인 요청(`ask.sh`) · 질문 큐(`qa.sh`). 단순 작업은 change 없이 바로 | 1 |
| `software-factory` | 「소프트웨어 공장 실행해」 · 처음 설치하거나 다시 맞출 때. "초기 설정 해 줘", "환경 점검", "doctor", "수집기 다시 올려", "시트 다시 연결", "운영 반영 켜 줘" | 단계 0~11을 사람 몫과 Claude 몫으로 나눠 진행(기본 설치 · 회사 값 · 지켜볼 저장소 · 구글 연결 · 소프트웨어 공장 시트 · 1분마다 실행되는 수집기 · 대시보드 · GitHub · 비밀값)하고, 선택 단계 12에서 운영 반영을 켬, 시작과 마무리 단계의 `install/doctor.sh` 점검 결과 | 1 |
| `tutorial-video-studio` | 제품 따라 하기 튜토리얼 사이트와 장별 설명 영상을 만들 때. 장 하나를 다시 만들거나 영문판만 만들 때도 사용 | 튜토리얼 사이트, 장별 나레이션 영상과 유튜브 재생목록, 영문판(앱 영어 모드 · 영문 화면 · 영문 영상) | 1 |
| `product-shorts-studio` | 쇼츠 · 릴스 광고를 만들 때 | 세로 9:16 30~55초 광고(실사 앞뒤 장면 + 모바일 화면 녹화 + 독백 나레이션 + 엔드 카드), 일부 공개 업로드 | 1 |
| `video-cleanup` | 영상 도구가 남긴 로컬 미디어로 디스크가 찼을 때 | 드라이브 「영상 원본/<단위>/」 업로드, 크기 · MD5 확인 후에만 로컬 삭제, 정리 보고 | 1 |
| `tech-spike` | 설계가 미덥지 않을 때 · 대시보드 「추가 연구」 · "기술 검증", "스파이크", "프로토타입으로 먼저" | 독립 조사 갈래 · 의견 조율 · 아주 작은 프로토타입 · 벤치 → change 폴더 `research/` 에 「가능 / 조건부 가능 / 불가」 | 1 |
| `growth-loop` | 학습용 회사를 켜고 끄거나 병합한 기능을 홍보하고 사용자 반응을 분석할 때 "학습용 회사 켜 줘", "홍보할 글의 초안을 써 줘", "사용자 반응을 분석해 줘", "개선안을 써 줘", "개선 효과를 측정해 줘"라고 요청한다. 예전 요청인 "반응 읽어 줘", "다음에 뭘 만들까"도 그대로 통하며, 감시 메시지 「루프: …」에서도 이어서 작업할 수 있다 | 제품 셋의 저장소, 홍보 글의 change, 사용자 반응 분석 보고서와 결과 화면, 근거가 붙은 개선안, 병합 뒤 개선 효과를 측정한 결과가 만들어진다. 개선안은 사람이 승인한 것만 change로 만든다 | 1 |
| `factory-start` | "공장돌려" · CS 판을 함께 쓸 때 | 수집기와 감시 켜기, CS 판의 빠진 설치 단계 이어 하기 | 1 |
| `worktree-cleanup` | 병합이 끝났거나 구현이 없는 워크트리가 쌓였을 때 | 데이터 손실 없이 삭제한 워크트리와 브랜치 목록, 그대로 둔 트리와 그 이유 | 1 |
| `service-deploy` | 운영 배포 · 운영 설정 변경 · 새 서비스 추가 · 운영 SQL 실행 시 | 앱 CI → GitOps 저장소 → Argo CD 순서로 배포, 새 서비스 매니페스트 · CI 파일, 일회용 DB에서 두 번 시험한 SQL 파일(사람의 승인 후 실행), 운영 확인 보고 | 1 |

## 등급 2 — 문서 · 제안 · 방법론

| 스킬 | 언제 쓰나 | 무엇이 나오나 | 등급 |
|---|---|---|---|
| `brochure` | 제품 소개서 · 도입 제안서 PDF가 필요할 때 | 실제 화면을 넣은 A4 HTML → PDF, 페이지 넘침 검사, 고객용 문체 교정 | 2 |
| `manual` | spec.md로 사용자 매뉴얼을 만들 때 | Playwright로 시연한 스크린샷을 넣은 DOCX 매뉴얼 | 2 |
| `playwright-docx-manual` | 화면 시연을 그대로 매뉴얼로 만들 때 | 브라우저 창을 띄워 시연한 스크린샷을 배치한 DOCX 매뉴얼 | 2 |
| `impl-spec` | 구현이 끝난 코드를 개발자용 문서로 정리할 때 | Mermaid 클래스 · 시퀀스 다이어그램, API · 데이터 흐름 · 파일 구조가 담긴 `INTEGRATION.md` | 2 |
| `si-proposal` | SI · 솔루션 구축 입찰 RFP를 받았을 때(참가 자격 · Go/No-Go 포함) | 자격 · 사업성 검토, RFP 목차를 그대로 따른 제안서, 요구사항 조견표, "우리가 가지지 않은 자원" 표 | 2 |
| `rnd-proposal` | 국가 R&D 과제 RFP를 바탕으로 사업계획서를 쓸 때 | 양식을 그대로 따른 사업계획서 DOCX, 아키텍처 그림, 개념 덱 · 시연 키트 | 2 |
| `ddd-starter` | DDD로 새 시스템을 설계하거나 레거시를 분해할 때 | 단계별 산출물(EventStorming, Bounded Context Canvas, Aggregate Design Canvas 등) | 2 |
| `essence-board` | Essence 알파 상태를 한눈에 볼 때 | `.essence/essence-board.md`의 Mermaid 보드(7개 알파 상태) | 2 |
| `essence-user-story` | 사용자 스토리 · 인수 조건을 쓸 때 | 체크리스트를 갖춘 사용자 스토리, Requirements · Stakeholders 알파 갱신 | 2 |
| `essence-ci-pipeline` | CI 파이프라인을 구성할 때 | CI 구성과 체크리스트, Software System · Way of Working 알파 갱신 | 2 |
| `oda-specify` | TM Forum ODA 표준에 따라 기능 스펙을 쓸 때 | SID · TMF Open API에 맞춘 스펙과 `oda-conformance.md` | 2 |
| `oda-plan` | ODA 스펙을 구현 계획으로 옮길 때 | `plan.md`, SID 기반 `data-model.md`, TMF API `contracts/`, ODA 컴포넌트 구조 | 2 |
| `oda-componentize` | 기존 REST API를 ODA 컴포넌트로 감쌀 때 | Helm 차트 · 컴포넌트 CRD, Canvas 배포와 Keycloak 연동, BDD 수명 주기 시험 | 2 |
| `lecture-studio` | 실라버스 · 강의계획서로 강의 패키지를 만들 때 | 동작하는 실습 시스템, 그림 · 개념도, 차수별 교재(DOCX · HTML · PDF), 실습 과제, 차수별 실습 영상 | 2 |

## 도구 (`.claude/tools/` · `install/`)

| 도구 | 언제 쓰나 | 무엇을 하나 |
|---|---|---|
| `change/new-change.sh` | 요청을 change로 만들 때 | change 폴더 · 작업 트리 `<저장소>-<이름>` · 브랜치 `feat/<이름>` · proposal(원문 「## 요청」 + 해석)을 한 번에 만든다 |
| `change/review-request.sh` | 일을 마치고 검수를 받을 때 | archive를 임시 사본에서 미리 돌려 보고, 통과하면 record.md에 검수 요청 줄을 쓴다. 통과하지 못하면 종료 코드 2로 고칠 곳을 알린다 |
| `change/watch.sh` | 회차를 시작할 때(백그라운드) | 수집기가 처리한 사건과 수집기 오류를 한 줄씩 알린다 |
| `change/attach.py` · `change/transcribe.py` | 그림 · 녹화 · 음성 요청을 받았을 때 | 드라이브 「작업 요청 첨부/<이름>」에 올린다 · 음성을 로컬 whisper로 받아쓴다 |
| `reclock.sh` | 긴 시험 · 화면 녹화 · Electron 실행할 때마다 | 한 번에 하나만 실행되도록 잠근다. 다른 실행이 설정한 잠금은 절대 지우지 않는다 |
| `prodcheck.sh` | 푸시한 커밋이 운영에 실제로 배포됐는지 확인할 때 | 배포 실행 → GitOps 이미지 태그 → 운영 번들의 글자까지 차례로 확인한다(읽기만) |
| `run_prod_sql.py` | 검토한 SQL 파일을 운영 DB에 적용할 때 | 사람이 로그인해 둔 크롬에 전용 탭 하나를 열어 먼저 모의 실행(`--dry`)을 하고, 사람의 승인 후(`--approved`) 실행한다. 자신이 연 탭만 닫는다 |
| `check_mermaid.mjs` | ADR · 문서의 Mermaid 그림을 확인할 때 | Mermaid 11로 실제로 그려 오류를 보고한다 |
| `load-env.sh` | 회차를 시작할 때(SessionStart 훅이 부름) | `.env`의 설정값(비밀값 제외)을 그 회차의 Bash 명령에 넘긴다 |
| `install/setup.sh company` | 학습용 회사를 켜고 끌 때 | `on`은 저장소 셋을 `company/`에 만들고 대시보드에 등록한다. `open`은 제품 실행, `stop`은 실행 중지, `off`는 대시보드에서 등록을 빼는 데 쓴다 |
| `change-board/growth/growth.mjs` · `change-board/loop/loop.py` | 학습용 회사의 방문 기록을 수집하고 사용자 반응을 분석할 때 | 방문 기록 수집기와 연습용 기록을 제공하고, 사용자 반응 분석 보고서 작성 · 홍보할 기능 확인 · 개선안 검사와 승인 요청 · 개선 효과 측정 · 결과 화면 생성을 수행한다. 모델을 호출하지 않는다 |
| `install/doctor.sh` | 설치 전후 · 문제가 생겼을 때 | 준비물 · .env · 자리표시자 · 메모리 · 훅 · change 도구 · 보드 설정 · 저장소 · 수집기 · 대시보드를 점검한다(아무것도 바꾸지 않음). [실패] · [사람]이 남으면 종료 코드 1 |

소프트웨어 공장 자체(수집기 `change-board/collector/` · 대시보드 `change-board/dashboard/`)는 `docs/skills-map.md`의 「소프트웨어 공장」 절에 있다.

## 따로 설치하는 것

- 웹사이트에 글을 쓰는 스킬 넷(`site-product` · `site-blog` · `site-news` · `site-seo`)은 학습용 회사를 켜면 생기는 `company/site/.claude/skills/`에 있다.
- 회사 제품 저장소 안에 두는 스킬(`openspec-*`, `e2e-tests` 등)은 이 템플릿에 없다. `openspec-*`는 `software-factory` 3단계가 지켜볼 저장소마다 `openspec init --tools claude`로 만든다. `docs/how-we-work.md`에서 설명한다.
- 외부 공개 스킬(`find-skills`, `orca-cli`, `orchestration`)과 Anthropic이 제공하는 스킬(docx · pptx · xlsx · pdf 등)은 각자 설치한다.
