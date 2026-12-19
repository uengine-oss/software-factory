# hello — 영상 도구 예제

키 · 서버 · 로그인 없이 도는 예제. 새 회사가 도구를 설치한 뒤 처음 한 번 돌려 본다.

## 다시 만들기

```bash
cd "$CLAUDE_PROJECT_DIR/.claude/tools/video"
npm i                                   # 처음 한 번(playwright · pg)
node examples/hello/record.mjs          # → examples/hello/rec/main.webm + rec/marks.json (약 15초)
python3 edit.py hello --estimate --ko   # → examples/hello/out/hello-ko.mp4 (무음 초안) · .srt · .jpg · timeline.json
python3 edit.py hello --frames --ko     # → examples/hello/frames/<절>.png — 직접 열어 본다
```

## 무엇을 보나

- `cut.json` 의 세 가지 조각: 실제 속도(`intro`, `done`), 줄인 조각(`add` 의 둘째 — 2초로 줄였다가 나레이션이 길면 실제 속도까지 늘어남),
  모자란 시간은 마지막 프레임을 멈춰 채움(`timeline.json` 의 `hold`).
- `say`: 나레이션은 「한 개 · 영 개」로 읽고 자막은 「1개 · 0개」로 쓴다.
- 업로드(`upload.py hello`)는 무음 초안이라 거절된다 — 실제 영상에서만 `--narrate`(유료) 뒤에 올린다.
