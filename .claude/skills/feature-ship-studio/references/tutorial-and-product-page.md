# 튜토리얼 장 · 제품 소개 페이지

회사 웹사이트(튜토리얼 · 제품 소개 페이지)가 git 저장소 `<YOUR_SITE_REPO>` 이고 `https://<YOUR_DOMAIN>/` 로 나간다고 본다.
아래 경로(`tools/<docs>/`, `docs/<out>/`, `contents/<product-page>.html`)는 기본 모양이다. 사이트 모양이 다르면 같은 일을 자기 경로에서 한다.

## 사이트 worktree

```bash
S=<scratch>/site-wt
git -C <YOUR_WORKSPACE>/<YOUR_SITE_REPO> worktree add --detach $S origin/main    # 이미 있으면: git -C $S fetch && git -C $S rebase origin/main
```

다른 작업이 걸려 있는 로컬 checkout 은 건드리지 않는다. 웹사이트 푸시 권한은 미리 받아 둔다.

scratchpad(`/private/tmp/...` 같은 임시 폴더)의 오래된 사본은 믿지 않는다. macOS 는 며칠 손대지 않은 `/tmp` 파일을 지운다 —
`site-wt/.git/config`(원격 설정)와 일부 파일이 사라져 있던 적이 있다. 며칠 지난 사본이면 필요한 경로만 새로 받는다:

```bash
git clone -q --filter=blob:none --sparse https://github.com/<YOUR_GITHUB_ORG>/<YOUR_SITE_REPO>.git <scratch>/site2
git -C <scratch>/site2 sparse-checkout set tools/<docs> docs/<out> contents images en/contents
```

sparse 사본에서는 사이트 전체를 훑는 도구(번역 조각 추출 등)가 없는 페이지에서 멈출 수 있다. 영문을 건너뛰는 변경이면 그런 단계는
생략한다. 영문까지 하는 변경이면 전체 사본에서 한다.

## 튜토리얼 장 (`tools/<docs>`)

| 파일 | 역할 |
|---|---|
| `src/<chapter>.md` | 한국어 원문. 첫 줄 `# 제목`, 다음 비지 않은 줄 `> 한 줄 요약`(카드·메타 설명·영상 제목 카드) |
| `build.py` `CHAPTERS` | `(slug, 부)` 순서가 곧 목차와 장 번호다. 부 예: 시작하기 · 나와 AI 비서 · 문서와 도구 · 반복 줄이기 · 팀으로 일하기 · 프로세스로 일하기 · 확장과 운영 · 마무리 · 부록 |
| `videos.json` / `videos-en.json` | `{slug: {"id": "…", "len": "3:42"}}`. 빌드가 장 요약 아래에 iframe 을 넣는다. 처음이면 만든다 |
| `src-en/<chapter>.md` | 영문판(`build.py en` → `en/docs/<out>/`). 새 부라면 영어 부 이름 표에도 넣는다 |
| 산출물 | `docs/<out>/<chapter>.html`, 그림은 `docs/<out>/img/<chapter>-*.webp` |

이 모양의 사이트 빌더가 아직 없으면 `tutorial-video-studio` 의 1절(튜토리얼 사이트)을 따라 먼저 만든다.

장 쓰는 법(이미 잘 쓴 장 하나를 본보기로 정해 둔다):
- **무엇을 · 왜**: 표 하나로 "비서가 하는 일 | 여러분이 보는 것" 처럼 정리한다. 앞 장을 링크한다(`[9장](<앞 장>.html)`).
- **따라 하기**: `<ol class="steps" markdown="1">`. 단계는 녹화 `record.mjs` 의 단계와 같게 하고, 데모 계정과 데모 데이터로 누구나 그대로 따라 할 수 있게 쓴다.
  화면 이름(버튼·메뉴)은 앱에 실제로 보이는 글자 그대로 굵게 쓴다.
- **그림**: 녹화 프레임(`frames/*.png`)을 잘라 1600폭 webp 로 만든다. `cwebp -q 82 -resize 1600 0`, 또는 PIL.
  `![설명](img/<chapter>-<장면>.webp)` 로 넣는다. 개인정보와 키가 보이면 쓰지 않는다.
- **알아 둘 점**: `!!! note` 로 엔진·PoC 의 한계를 적는다(예: "PoC: 승인 알림은 앱 안에서만").
- **확인 문제** 2~3개: `<details class="answer" markdown="1"><summary>정답</summary> … </details>`.
- 장 번호가 바뀌면 다른 장의 "N장" 링크 글자도 바뀐다. `grep -n "[0-9]\+장" src/*.md` 로 확인한다.

```bash
cd $S && python3 tools/<docs>/build.py && python3 tools/<docs>/build.py en     # 영문 원문이 있을 때만 en
python3 -m http.server 8777 &   # 열어서 장·목차·검색·영상 iframe 확인 (끝나면 끈다)
```

- `sitemap.xml` 에 `<url><loc>https://<YOUR_DOMAIN>/docs/<out>/<chapter>.html</loc>…` 를 기존 항목과 같은 모양(hreflang 쌍 포함)으로 넣는다.
- 튜토리얼 장 영상을 따로 만들 때(장 설명 영상, 슬라이드+화면)는 `tutorial-video-studio` 절차를 쓴다.
  기능 영상을 그대로 장 영상으로 넣어도 된다. 장 영상을 따로 원하는 요청이 있을 때만 따로 만든다.

## 제품 소개 페이지 (`contents/<product-page>.html`)

세 군데를 고친다. 형식은 이웃 항목을 그대로 복사한다. `ship_check.py` 는 `data-yt="<ID>"` 와 `href="#v-<ID>"` 두 표시만 본다 —
클래스 이름은 사이트에 맞춘다.

1. **기능 카드**(`#features`): 맞는 카드에 기능 항목 한 줄을 넣고, 카드 아래 영상 링크 줄에 링크를 넣는다.
   ```html
   <a href="#v-<ID>" class="video-link">▶ <영상 짧은 제목></a>
   ```
   맞는 카드가 없으면 카드 하나를 새로 만든다. 기존 카드를 복사해 아이콘, 제목, 세 줄을 바꾼다.
2. **영상 갤러리**(`section#videos`, 묶음 제목 아래): 맞는 묶음에 카드를 넣는다.
   ```html
   <div class="video-card" id="v-<ID>">
       <button type="button" class="yt-play" data-yt="<ID>" aria-label="<제목> 영상 재생">
           <img src="https://i.ytimg.com/vi/<ID>/hqdefault.jpg" alt="<제목> 영상 미리보기" loading="lazy" decoding="async">
       </button>
       <h4><제목></h4>
       <p><한 문장></p>
   </div>
   ```
   일부 공개 영상도 썸네일과 재생은 된다. 공개 범위는 사람이 정한다.
3. **튜토리얼 버튼과 링크**: 새 장이면 페이지의 튜토리얼 목록이나 버튼에 장 링크를 넣는다(있을 때만).

## 영문 제품 페이지

사이트에 영문판 생성 도구가 있다고 본다(한국어 페이지에서 번역할 조각을 뽑고 → 번역하고 → 합치고 → 페이지를 다시 만드는 방식).

- 한국어 페이지를 고친 뒤에는 조각 추출을 다시 돌린다. 위치(오프셋) 기반 도구라면, 돌리지 않으면 다음 영문 빌드가 어긋난다.
- **이번 페이지 조각만** 번역하고, 회사 용어집(GLOSSARY)을 따른다. 번역 결과는 검증 스크립트가 있으면 돌린다.
- **한 페이지만 빌드한다(전체 일괄 적용 금지).** 전체를 적용하면 다른 페이지의 번역 안 된 조각이 한국어로 남는다. 처음 만드는 페이지는 두 번 빌드한다(자기 링크).
- 영어로 다시 찍은 영상이 있으면 영문 영상 대응표(예: `tools/en-videos.json`)에 `"<한국어 ID>": {"title_en": "…", "en_id": "<영어 ID>"}` 를 넣는다. 없으면 영문 페이지에 한국어 영상이 그대로 나온다. 보고에 적는다.
- 새 장을 영문 원고 없이 넣을 때: `build.py en` 은 `src-en/<slug>.md` 가 없는 장을 건너뛴다. 영문판의 장 번호는 그대로다.
- SEO 도구가 `sitemap.xml` 을 다시 쓰면 `/en/` 항목이 빠질 수 있다. 돌렸다면 다시 넣는다.

## 커밋·푸시·확인

```bash
cd $S && git add -A docs/<out> tools/<docs> contents/<product-page>.html en/ sitemap.xml
git commit -m "<YOUR_PRODUCT>: <기능> — 튜토리얼 <N>장 · 제품 소개 영상" && git push origin HEAD:main || (git fetch && git rebase origin/main && git push origin HEAD:main)
curl -s https://<YOUR_DOMAIN>/contents/<product-page>.html | grep -c 'data-yt="<ID>"'     # 정적 호스팅 반영은 1~2분 뒤
```
