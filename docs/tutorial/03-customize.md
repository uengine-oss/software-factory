# 3장. 우리 회사에 맞추기

> 회사 값을 하나의 메시지로 알려 주면 Claude가 `values.txt`에 적고, `fill-placeholders.py`로 바꿀 곳을 먼저 보여 준 뒤 바꿉니다. CLAUDE.md와 팀 프로필도 말로 다듬고, 한국어 글을 다듬는 데 쓸 윤문 모델을 정합니다.

템플릿에는 회사마다 다른 값이 `<YOUR_ORG>` · `<YOUR_GITHUB_ORG>`처럼 꺾쇠 자리표시자로 들어 있습니다. 전체 목록과 의미 · 예시 · 사용 위치는 `install/checklist.md`에 있습니다.
이 장은 「초기 설정」의 2단계입니다.

## ① 말로 시키기

### 회사 값

Claude는 지금 필요한 값만 한 번에 묻습니다. 회사 이름 · GitHub 조직 · 회사 도메인(Google Workspace) · 작업 폴더 · 제품 저장소 이름 · 결정 기록 저장소입니다.
영상 · 운영 · 모델 값은 그 기능을 쓸 때 채워도 됩니다. 그때까지는 doctor가 [경고]로 남겨 둡니다.

```text
회사 값 알려 줄게. 회사 이름 가나소프트, GitHub 조직 ganasoft, 회사 사이트 도메인 ganasoft.example,
회사 메일 도메인 example.com, 작업 폴더 ~/work, 제품 저장소 notes-app, 결정 기록도 notes-app 에 둬.
```

Claude가 이렇게 부릅니다.

```bash
cp -n install/values.example.txt install/values.txt                  # 이미 있으면 그대로
# 받은 값을 install/values.txt 에 적는다(비밀값은 적지 않는다)
git add -A && git commit -m "자리표시자 바꾸기 전"                     # 되돌릴 자리(이미 깨끗하면 건너뜀)
python3 install/fill-placeholders.py install/values.txt               # 바꿀 곳만 보기
python3 install/fill-placeholders.py install/values.txt --write       # 바꾸기
```

바꾸기 전에 Claude는 「바꿀 곳」 목록을 보여 줍니다. 사람은 그 목록을 읽고 「바꿔」라고 답합니다.

### CLAUDE.md 다듬기

`CLAUDE.md`는 Claude가 회차마다 읽는 규칙입니다. 우리 팀에 맞게 말로 고칩니다.

```text
CLAUDE.md 를 우리 팀에 맞게 다듬어 줘. 운영 DB · 릴리스 태그 · 실제 메일 발송은 꼭 내 승인을 받고,
영상은 고객 화면이 바뀌는 기능에만 만들어. 바꾼 곳을 보여 줘.
```

Claude가 바꾼 곳을 보여 주면, 아래 기준으로 읽고 「좋아, 커밋해」 또는 「이 줄은 빼」라고 답합니다.

| 구분 | 무엇 |
|---|---|
| 그대로 두기를 권함 | 요청 1건 = change 1건 · 일의 끝은 검수 요청(병합은 사람의 Accept) · 승인과 Accept는 사람이 대시보드에서 · 비밀값 출력 금지 · 지어낸 이름 · 되돌리기 어려운 일은 명시적 승인 · 뜻은 모델이 판단(정규식 · 키워드 규칙 금지) |
| 우리 회사에 맞출 것 | 승인이 필요한 일의 목록, 영상을 꼭 만들 기능의 범위, 공개 범위 기본값, 공용 서버 · 포트 목록 |
| 넣지 말 것 | 긴 절차(스킬로), 한 번 있었던 사실(메모리로), 비밀값 |

### 팀 프로필

팀 · 결정 자리표시자(`<DECISION_MAKER_ROLE>` · `<YOUR_AUTONOMY_LEVEL>` · `<YOUR_REVIEW_STYLE>` · `<HUMAN_LOGINS>` 등)도 회사 값과 같은 방식으로 채웁니다.

```text
팀 프로필 채워 줘. 결정은 제품 책임자가 하고, 묻지 않고 끝까지 하되 승인 목록은 지켜.
검토는 화면을 녹화하며 말로 해. 사람이 직접 하는 로그인은 업로드 전용 Chrome 프로필과 구글 계정이야.
```

이 값은 메모리 씨앗 `team-profile.md` · `where-things-live.md`에 들어갑니다. 씨앗은 1단계에서 이미 자동 메모리로 복사되었으므로, 씨앗을 바꾼 뒤에는 「메모리 씨앗 다시 넣어 줘」라고 말합니다.
그러면 Claude가 `bash install/install.sh --force`를 부릅니다. `--force`는 같은 이름의 파일만 덮어쓰고, Claude가 자동 메모리에 따로 쓴 파일은 그대로 둡니다.

### 윤문 모델

한국어 글(스펙 · 카탈로그 · 튜토리얼 · 나레이션 · 보고)은 늘 윤문 모델로 다듬습니다. 어떤 모델을 쓸지 정해 말합니다.

```text
한국어 윤문은 codex 로 하고 모델은 <YOUR_POLISH_MODEL> 로 해.
```

`<YOUR_POLISH_MODEL>` 값이 들어가면 메모리 씨앗 `korean-polish-codex.md`의 명령이 그 모델을 씁니다. codex를 쓰지 않는 회사라면 「윤문은 ○○ 로 해」라고 말합니다. 그러면 Claude가 해당 부분을 그 모델 · 도구에 맞게 바꾸고, 씨앗을 다시 넣습니다.

## ② 화면 — fill-placeholders 출력

미리 보기는 파일마다 바꿀 개수를 보여 줍니다.

```
  12  CLAUDE.md
   9  .claude/skills/service-deploy/SKILL.md
   …
바꿀 곳: 214개  (--write 를 붙이면 실제로 바꿔요)
아직 값이 없는 자리표시자: <YOUR_VOICE_ID>(7), <YOUR_YOUTUBE_CHANNEL>(9), …
```

「아직 값이 없는 자리표시자」는 아직 정하지 않은 값입니다. 그 기능을 쓸 때 「유튜브 채널은 ○○ 야, 자리표시자 마저 바꿔 줘」라고 말하면 됩니다.
`docs/tutorial/`과 `install/checklist.md`의 자리표시자는 설명용이라 바꾸지 않습니다.

doctor의 「3. 자리표시자 · 메모리 · 훅」 절에서 남은 개수를 확인합니다.

```
[경고] 자리표시자 — 23개 남음(파일 6개 — …)
[통과] 메모리 — 씨앗 N개 → ~/.claude/projects/…/memory
[통과] 훅 — SessionStart load-env.sh(.env 설정값 → Bash)
```

## ③ 만들어진 것 읽기

### values.txt

`install/values.txt`는 커밋하지 않습니다(.gitignore). 한 줄에 한 값씩 `<자리표시자>=값` 형식으로 적고, 값이 빈 줄은 건너뜁니다.

```
<YOUR_ORG>=가나소프트
<YOUR_GITHUB_ORG>=ganasoft
<YOUR_DOMAIN>=ganasoft.example
<YOUR_WORKSPACE_DOMAIN>=example.com
<YOUR_WORKSPACE>=~/work
<YOUR_PRODUCT_REPO>=notes-app
<YOUR_DECISIONS_REPO>=notes-app
<YOUR_VOICE_ID>=
```

읽을 때 확인할 점은 세 가지입니다. 비밀값이 들어가지 않았는지, `<YOUR_WORKSPACE_DOMAIN>`이 실제 회사 메일 도메인과 같은지(대시보드 로그인과 시트 · 첨부 공유 범위가 됩니다), 저장소 이름에 조직 이름이 섞이지 않았는지 봅니다.

### 윤문 결과 대조

윤문 모델은 인용이나 코드까지 바꿀 수 있습니다. 그래서 Claude는 다듬은 글을 그대로 쓰지 않고 원고와 기계로 대조합니다. Claude가 이렇게 대조합니다.

```bash
python3 - 원고.md 다듬은.md <<'PY'
import re, sys
a, b = (open(p, encoding="utf-8").read() for p in sys.argv[1:3])
for name, pat in [("인용", r"「[^」]*」"), ("백틱", r"`[^`]*`"), ("ID", r"\b[A-Z]{1,3}-\d{2,4}-\d{2,3}\b")]:
    x, y = re.findall(pat, a), re.findall(pat, b)
    print(name, "같음" if x == y else f"다름: {set(x) ^ set(y)}")
print("표 줄", sum(l.startswith("|") for l in a.splitlines()), "→", sum(l.startswith("|") for l in b.splitlines()))
print("한자", re.findall(r"[一-鿿]", b) or "없음")
PY
```

원고와 다른 곳이 있으면 해당 부분을 원문으로 되돌립니다. 기계 대조가 끝나도 바뀐 문장은 사람이 직접 읽습니다. 「~세요」가 「~합니다」로 바뀌며 권유가 약해지거나 「끝까지」 같은 뜻이 빠지는 변화는 기계가 찾아내지 못하기 때문입니다.

## 확인 문제

1. 긴 절차는 CLAUDE.md 대신 어디에 두나요? 한 번 있었던 사실은요?
2. 팀 프로필 값을 바꿨는데 Claude가 예전 값을 기억합니다. 무엇이라고 말하면 되나요?
3. 윤문 결과를 기계로 대조한 뒤에도 사람이 읽어야 하는 까닭은 무엇인가요?

<details><summary>정답</summary>

1. 긴 절차는 스킬(`.claude/skills/<스킬>/SKILL.md`)에, 한 번 있었던 사실은 메모리에 둡니다.
2. 「메모리 씨앗 다시 넣어 줘」라고 말합니다. Claude가 `bash install/install.sh --force`로 바뀐 씨앗을 자동 메모리에 다시 복사합니다.
3. 기계 대조는 인용 · 백틱 · ID · 표 줄만 봅니다. 권유가 약해지거나 뜻이 빠지는 변화는 사람이 읽어야 알 수 있습니다.

</details>

이전: [2장. 설치](02-install.md) · 다음: [4장. 소프트웨어 공장](04-change-board.md)
