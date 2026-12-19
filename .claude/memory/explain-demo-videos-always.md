---
name: explain-demo-videos-always
description: 스펙·구현을 마칠 때마다 묻지 않고 「구현 설명 영상(아키텍처 그림)」과 「데모 영상」 두 편을 만들어 올리고, 해당 요청 행에 링크를 붙인다
metadata:
  type: feedback
---
스펙이나 구현을 하나 마치면 **묻지 않고** 영상 두 편을 만든다. (1) 구현 설명 영상: 문제 · 원인 · 구성도 · 흐름 · 「설계와 달라진 점」 표 · 시험을 그림으로 보여 준다. (2) 데모 영상: 시험 시나리오를 실제 앱에서 Playwright 로 돌리며 녹화하고 나레이션을 입힌다. 둘 다 일부 공개로 올리고([[video-upload-unlisted-silent]]) 그 change 의 record.md 「## 영상」 절에 링크를 적는다(보드 「영상」 칸에 보인다 — [[change-first-requests]]).

**Why:** 원래 회사에서 "앞으로 우리는 이런 식으로 일을 할 거야"라며 정한 방식이다. 코드·스펙·PR 에는 결과만 남아, 임원·현업·새로 온 사람이 읽고 왜 그렇게 만들었는지 이해하기 어렵다. 영상은 이들을 위한 기록이다. 영상을 만들며 문서의 수치를 측정 원본과 대조하다가 틀린 주장이 드러난 적도 있다.

**How to apply:**
- 영상 칸은 [[feature-ship-bundle]] · [[screen-recording-review-loop]] 의 고정 칸이다. 「나중에」로 넘기지 않는다. 단, 내부 도구 · 정리 같은 단순 작업은 영상을 만들지 않고([[simple-work-no-ceremony]]), 요청에서 「영상은 빼」라고 하면 record.md 에 까닭을 적는다.
- 나레이션 글은 [[korean-polish-codex]] 로 다듬고, 목소리는 [[narration-voice-fixed]], 화면 크기는 [[demo-video-resolution]] 을 따른다.
- 영상 속 숫자는 반드시 측정 원본 파일에서 가져온다.
- 그림 원본과 대본은 제품 저장소 `docs/architecture/<기능>/` 에 함께 커밋한다(원래 회사는 git 밖에 두었다가 보완할 점으로 남겼다).
- 영상 한 쌍에도 에이전트 토큰이 수십만 단위로 든다(원래 회사 실측). 보고서에 사용량을 적는다.
