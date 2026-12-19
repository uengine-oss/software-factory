---
name: upload-media-to-drive-by-issue
description: 사람이 보낸 그림 · 녹화는 늘 구글 드라이브 「작업 요청 첨부/<change 이름> · 제목」 폴더에 올리고 proposal 「첨부」 줄 · 대시보드에서 주소로 연다 — new-change.sh --attach 또는 attach.py
metadata:
  type: feedback
---
요청 번호는 change 이름이다. 사람이 그림 · 녹화를 보내면(붙여 넣기 · 경로) change 를 만들 때 `--attach <파일>` 로 넘긴다. 그러면 `attach.py` 가
드라이브 「작업 요청 첨부/<change 이름> · <제목>」에 올리고 proposal 「첨부」 줄에 주소를 적는다. 나중에 받은 파일은 `python3 .claude/tools/change/attach.py --change <이름> <파일>…`.

**사람이 정한 규칙:** 「내가올린 이미지 및 영상을 구글 드라이브에 항상 이슈 넘버에 맞춰서 폴더 만들어서 올려놔. 나중에도 열어서 볼 수 있게. 대시보드나 엑셀에서 url 로 연결해서 보게.」

**Why:** 채팅에 붙인 스크린숏 · 녹화는 한 사람의 컴퓨터에만 남아 나중에 찾기 어렵고 동료는 볼 수 없다. 데스크톱 파일 이름만 proposal 에 남기면 아무도 못 연다.

**How to apply:**
- 자격 증명은 소프트웨어 공장 수집기와 같은 토큰(범위 drive.file — 이 도구가 만든 폴더 · 파일만). 공유 범위는 `.env` 의 `CHANGEBOARD_DOMAIN`(회사 도메인 보기, 찾기 안 됨)이고, 비어 있으면 공유하지 않는다. 범위를 넓힐 때는 사람에게 먼저 묻는다.
- 같은 내용(MD5)은 다시 올리지 않는다. 마지막 줄 JSON 의 주소를 proposal 「첨부」 줄이나 record.md 에 적는다.
- 대시보드 「새 요청」에 끌어 놓은 파일은 이미 드라이브에 있다 — 감시 줄(propose)의 첨부 주소를 `--attach "[<이름>](<주소>)"` 로 넘긴다. 관련 [[change-first-requests]] [[screen-recording-review-loop]]
