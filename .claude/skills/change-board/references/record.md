# record.md 의 꼴(`openspec/changes/<이름>/record.md`)

한 일의 기록이다. 대시보드 「문서」 탭과 자세히 보기에 그대로 보인다. 수집기가 쓰는 절(「## 승인」 · 「## 피드백」)과
review-request.sh 가 쓰는 절(「## 검수 요청」)은 지우거나 고치지 않는다.

```markdown
# 기록 — add-dark-mode-toggle

## 한 일
- 머리 막대에 토글 · localStorage 에 고른 값 · CSS 변수로 두 테마

## 시험
- `npm test` — 4개 통과(토글 · 유지 · 처음 값 · 접근성 이름)

## 영상
- 데모: https://youtu.be/<ID> (일부 공개)  ← 만들지 않았으면 까닭 한 줄(예: 「요청에 따라 영상 없음」)

## 범위 밖 · 남은 것
- 시스템 설정(prefers-color-scheme) 따르기는 다음 change
```

영상 링크(youtu.be/ID · youtube.com/watch?v=ID)는 수집기가 읽어 보드 「영상」 칸에 건다.
