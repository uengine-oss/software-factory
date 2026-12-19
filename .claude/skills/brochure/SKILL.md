---
name: brochure
description: 제품 소개서·도입 제안서를 A4 인쇄 품질의 HTML → PDF로 생성합니다. 실제 구동 화면을 캡처해 넣고, 페이지 넘침을 자동 검사하며, 한국어 문장을 고객용 문체로 교정합니다. "제품 소개서 만들어", "브로셔 만들어", "도입 제안서", "제안서 PDF", "/brochure", "회사 소개서", "product brochure" 등의 표현이 있을 때 트리거.
---

# brochure — 제품 소개서 생성

제품을 조사해 사실을 모으고, 실제 구동 화면을 캡처하고, A4 인쇄용 HTML을 작성한 뒤
Playwright로 PDF를 뽑는다. **넘침 검사와 한국어 교정을 반드시 거친다.**

산출물: `docs/product-brochure/`(기본)
- `<제품명>-제품소개서-<YYYY.MM>.pdf` — 최종본
- `<slug>-brochure.html` — 원본(재생성용)
- `assets/*.png` — 캡처 화면
- `README.md` — 재생성 방법과 사실관계 근거

---

## ARGUMENTS

```
/brochure [제품명] [--pages 20] [--out docs/product-brochure] [--no-capture]
```

인수가 없으면 저장소의 README·CLAUDE.md·specs에서 제품을 추론하고 사용자에게 확인받는다.

---

## PHASE 1 — 사실 수집 (지어내지 않는다)

브로셔의 신뢰는 **검증 가능한 숫자**에서 나온다. 다음을 실제 파일에서 세어 온다.

| 항목 | 확인처 |
|---|---|
| 제품 정의 · 대상 사용자 | `README.md`, `CLAUDE.md`, 헌장 |
| 화면 · 기능 구성 | 프런트엔드 라우팅/탭 정의, `features/` 디렉터리 |
| 데이터 모델 규모 | 스키마 파일(노드/테이블/관계 수) |
| 처리 단계 수 | enum·상태 머신 정의 |
| 기술 스택 + 버전 | `package.json`, `pyproject.toml` 등 의존성 파일 |
| 테스트 규모 | 테스트 파일 수 (`find`로 실제 집계) |
| 축적된 기능 범위 | `specs/` 디렉터리 수 |
| 도입 실적 | **사용자에게 확인**. 웹 검색으로 보강하되 근거 없는 수치는 쓰지 않는다 |

조사량이 많으면 Explore 에이전트에 위임한다. 규모가 큰 항목은
"22종 · 21단계 · 47개"처럼 **표지와 본문 stat-card 에 숫자로 박는다.**

> 확인되지 않은 도입 실적은 절대 만들어 쓰지 않는다. 사용자가 준 내용은 그대로 쓰고,
> 공개 자료로 보강할 수 있는 것만 보강한 뒤 출처를 README에 남긴다.

---

## PHASE 2 — 페이지 구성

A4 23쪽 내외가 표준이다. 아래 골격을 제품에 맞게 조정한다.

```
1     표지
2     목차 + 한 장 요약 + 핵심 차이
3     배경 — 왜 지금인가 (문제 카드 4개)
4     제품 소개 (입력/처리/출력 3열 + 기존 방식 비교표)
5-6   주요 산출물 ①② 
7     제품 화면 한눈에 보기 (2×2 그리드)
8-13  특장점 ①~⑥ (한 쪽에 하나씩)
14    시스템 구성과 실행 환경 (토폴로지)
15    기술 스택 (표 + 설계 원칙 3열)
16-17 사용 절차 (실제 화면 캡처)
18-19 보안 · 거버넌스 / 배포 · 납품
20    검증 체계
21    도입 실적 (레퍼런스)
22    도입 절차 및 일정 (간트)
23    배표지 (문의)
```

**특장점은 "기능"이 아니라 "고객이 겪던 문제의 해소"로 쓴다.**
각 특장점 쪽은 `lead → 근거(표·리스트·그림) → callout` 순서를 지킨다.

---

## PHASE 3 — 화면 캡처

목업을 그리지 않는다. **실제로 구동 중인 인스턴스**에서 캡처한다.

1. 앱과 백엔드를 띄우고, 화면이 비어 있으면 **데모 데이터를 먼저 심는다.**
   빈 상태(empty state) 스크린샷은 제품을 약해 보이게 한다.
2. Playwright로 캡처한다.
   ```js
   const ctx = await b.newContext({ viewport: { width: 1600, height: 1000 },
     locale: 'ko-KR', deviceScaleFactor: 2 })   // 인쇄용이므로 2배 밀도
   ```
3. 캔버스형 화면은 **항목을 캔버스에 올린 뒤** 찍는다(더블클릭 또는 드래그).
   모달이 떠 있으면 먼저 닫는다.
4. 찍은 이미지는 반드시 **눈으로 확인**한다. 잘림·빈 화면·오류 배너가 있으면 다시 찍는다.
5. 캡션에 데모 데이터임을 밝힌다 — `<i>데모 데이터 기준입니다.</i>`

---

## PHASE 4 — HTML 작성

`assets/template.html`을 복사해 시작한다. 스타일 체계는
[references/style.md](references/style.md)를 따른다 — **CSS를 새로 만들지 않는다.**

핵심 규칙만 옮기면:
- 한 `<section class="page">` = A4 한 쪽. 넘치면 잘린다.
- 페이지 번호는 `.foot`에, 표지·배표지에는 넣지 않는다.
- 전폭 그림은 `<figure class="crop" style="--h:60mm">`로 높이를 고정한다.
- 색·간격·글자 크기는 CSS 변수와 기존 클래스만 쓴다.

---

## PHASE 5 — 검증 루프 (건너뛰지 않는다)

렌더 전에 **넘침을 자동 검사**한다. 눈으로 PDF를 넘겨보는 것으로 대신하지 않는다.

```js
// scripts 폴더에 render.mjs 로 저장해 두고 재사용
import { chromium } from '@playwright/test'
import { pathToFileURL } from 'node:url'; import { resolve } from 'node:path'
const SRC = resolve(process.argv[2]), OUT = resolve(process.argv[3])
const b = await chromium.launch(); const page = await b.newPage()
await page.goto(pathToFileURL(SRC).href, { waitUntil: 'networkidle' })
await page.waitForTimeout(2500)

const report = await page.evaluate(() => [...document.querySelectorAll('.page')].map((el, i) => {
  const foot = el.querySelector('.foot')
  const kids = [...el.children].filter(c => !c.classList.contains('foot'))
  const bottom = kids.length ? Math.max(...kids.map(c => c.getBoundingClientRect().bottom)) : 0
  const limit = foot ? foot.getBoundingClientRect().top : el.getBoundingClientRect().bottom
  const mm = Math.round((bottom - limit) / 3.7795)
  return { page: i + 1, over: mm > 2 ? mm : 0, slack: mm < 0 ? -mm : 0 }
}))
console.log('넘침:', JSON.stringify(report.filter(r => r.over)))
console.log('여유:', JSON.stringify(report.filter(r => r.slack > 15)))

await page.pdf({ path: OUT, format: 'A4', printBackground: true,
  margin: { top: 0, right: 0, bottom: 0, left: 0 }, preferCSSPageSize: true })
await b.close()
```

**넘침이 0이 될 때까지 반복한다.** 줄이는 순서:
1. 중복 내용 제거 (같은 그림이 두 쪽에 있으면 한쪽에서 뺀다)
2. `figure.crop`의 `--h` 축소
3. 문장 압축 (수식어부터)
4. 2×2 카드 → 4열 압축 카드
5. 표 행 병합 또는 산문으로 흡수

**여유(slack)가 15mm 이상인 쪽은 그림을 키운다.** 아래가 휑한 페이지는 성의 없어 보인다.

렌더 후 최소한 **표지 · 목차 · 그림이 있는 쪽 · 마지막 본문 쪽**은 이미지로 열어 확인한다.
자주 나오는 문제:
- 첫 `h2.sub`가 위 요소에 붙는다 → `.lead + h2.sub{margin-top:0}` 규칙 확인
- 그림이 목적 없이 잘린다 → `--h` 를 키우거나 `object-position` 조정
- 표지 히어로 이미지가 어중간하게 잘린다 → `.cover-shot` 높이 조정

---

## PHASE 6 — 한국어 교정 (필수)

작성 직후 반드시 [references/proofreading.md](references/proofreading.md)의 기준으로
전문을 훑는다. 기술 문서를 쓰던 관성이 그대로 남아 있으면 고객용 문서가 되지 않는다.

가장 자주 걸리는 세 가지만 먼저 확인한다.

1. **비유가 본문에 번져 있다** — "그래프를 세우다 · 흔들리다 · 번지다 · 살아 있다".
   비유는 표지 슬로건에만 두고, 본문은 기능을 직접 쓴다.
   → "변경에 따른 영향 범위를 분석합니다"
2. **개발팀 내부 용어가 그대로 나와 있다** — 인제스트 · 레포 · 피처 · 파이프라인이 돈다 ·
   Import · 스텝 · 승격 저장 · 세션이 붙는다.
   → 문서 수집·분석 · 저장소 · 기능별 모듈 · 처리 과정을 거쳐 · 가져오기 · 단계 ·
     공통 원칙으로 저장 · 세션에 다시 연결
3. **기능 범위가 과장돼 읽힌다** — "승인 없이는 아무것도 바뀌지 않습니다"는 초안 편집까지
   막는 것처럼 읽힌다. → "최종 변경 사항은 승인 후 반영됩니다"

교정은 스크립트로 일괄 치환하고, 마지막에 금지 표현이 0인지 센다.

```bash
for w in 세우고 흔드 번집 늙 "진실 소스" 승격 완주 "살아 있는" 인제스트 "레포 " 파이프라인 파고들; do
  c=$(grep -c "$w" brochure.html); [ "$c" != "0" ] && echo "$w: $c"
done
```

---

## PHASE 7 — 산출과 인계

1. `README.md`에 **재생성 방법**과 **사실관계 근거**를 남긴다.
   수치마다 어느 파일·어느 공개 자료에서 왔는지 적는다.
2. PDF 쪽수가 의도한 수와 같은지 확인한다.
3. 사용자에게 PDF를 전달하고, 레퍼런스처럼 **확인이 필요한 항목**을 짚어 준다.

---

## 하지 말 것

- 목업·일러스트로 화면을 대신하기 (실제 캡처가 아니면 첫 장에서 티가 난다)
- 근거 없는 수치·고객사명
- 넘침 검사 없이 "다 됐습니다" 보고
- 페이지마다 다른 문체(의문형 제목과 명사형 제목 혼용)
- CSS를 새로 짜서 스타일이 페이지마다 달라지게 두기
