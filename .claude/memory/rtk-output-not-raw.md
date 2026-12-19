---
name: rtk-output-not-raw
description: (rtk 를 쓸 때만) 명령 출력을 줄이는 훅이 git diff·grep 출력을 요약으로 바꾸므로, 패치를 만들거나 파일 내용을 거를 때는 `rtk proxy` 나 python 을 쓴다
metadata:
  type: feedback
---
rtk(명령 출력을 줄여 토큰을 아끼는 선택 도구)를 설치했다면, 훅이 `git diff` · `grep` 같은 명령을 드러나지 않게 바꿔 실행하여 **사람이 읽는 요약**을 낸다. `git diff > x.patch` 는 요약본을 만들어 `git apply` 가 "No valid patches" 로 실패하게 하고, `grep -v 패턴 파일 > 새파일` 은 파일 내용을 한 줄 요약으로 바꿔 망친다. rtk 를 쓰지 않는 회사는 이 메모리를 지워도 된다.

**Why:** 원래 회사에서 빈 패치를 믿고 원본을 되돌려 고친 내용을 날릴 뻔했고, 거른 결과가 한 줄로 줄어든 CHANGELOG 를 커밋한 적도 있다.

**How to apply:**
- 패치 · 원문 diff 가 필요하면 `rtk proxy git diff …` 또는 `git format-patch` / `git stash` / 커밋 후 cherry-pick 을 쓴다.
- 파일 내용을 거를 때는 python 이나 `rtk proxy grep` 을 쓴다.
- 파일을 되돌리기(checkout) 전에 옮긴 쪽에 내용이 실제로 있는지 먼저 확인한다.
- `diff` 결과도 "identical" 로 보일 수 있으니 대조는 `rtk proxy diff` 나 python 으로 한다([[korean-polish-codex]]).
