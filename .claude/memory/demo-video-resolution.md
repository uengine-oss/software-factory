---
name: demo-video-resolution
description: 데모 영상 화면은 논리 해상도를 낮춰(1280×720 에 배율 1.5 → 1920×1080 출력) 글씨를 키운다
metadata:
  type: feedback
---
화면 녹화 · 캡처는 1920×1080 논리 해상도 그대로 찍지 않는다. 1280×720(또는 1440×810) 뷰포트에 deviceScaleFactor 를 적용해 1920×1080 으로 출력한다.

**Why:** 원래 회사의 피드백 — 해상도가 너무 높으면 영상에서 글씨를 읽기 힘들다. 영상은 대부분 노트북이나 휴대폰 화면에서 작게 본다.

**How to apply:**
- Playwright 녹화 · 스크린숏을 쓰는 모든 영상 작업에 적용한다.
- 표가 많은 패널은 해당 요소의 영역을 확대한 장면을 따로 넣는다.
- 쇼츠는 [[shorts-mobile-capture]] 를 따른다. 관련: [[explain-demo-videos-always]]
