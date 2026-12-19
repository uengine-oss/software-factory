# 브로셔 스타일 체계

`assets/template.html`에 이 CSS가 전부 들어 있다. **새로 짜지 말고 클래스를 조합한다.**

---

## 1. 색과 글꼴

```css
--navy:#0c1a2e  --navy2:#173458        /* 표지 배경 그라디언트 */
--ink:#12203a                          /* 제목 */
--body:#2b3648                         /* 본문 */
--accent:#1f5fd8  --accent-dark:#17408f  --accent-soft:#eaf1fe
--amber-bg:#fdf8ec  --amber-line:#cf9c34   /* 콜아웃 */
--muted:#6b7688  --line:#e4e8ef  --soft:#f7f9fc
```

제품 브랜드 색이 있으면 `--accent` 계열 세 개만 바꾼다. 나머지는 건드리지 않는다.

```css
font-family: "Pretendard","Apple SD Gothic Neo","Noto Sans KR",-apple-system,sans-serif;
font-size: 10.2pt; line-height: 1.72; word-break: keep-all;
```

`word-break: keep-all`이 한국어 줄바꿈 품질을 좌우한다. 빼지 않는다.

---

## 2. 페이지

```html
<section class="page"> … <div class="foot"><span>제품명 제품 소개서</span><span>7</span></div></section>
<section class="page cover"> … </section>   <!-- 표지·배표지 -->
```

- `210mm × 297mm`, 패딩 `20mm 18mm 16mm`, `overflow:hidden`
- `.foot`은 absolute — **넘친 내용은 푸터 위로 겹쳐 보인다.** 그래서 자동 검사가 필요하다
- `@page{size:A4;margin:0}` + PDF 출력 시 `preferCSSPageSize:true`

---

## 3. 페이지 머리

```html
<div class="badge">03 · 산출물</div>       <!-- 파란 알약, 대문자 트래킹 -->
<h1 class="sec">주요 산출물 ① — 도메인 그래프</h1>
<div class="rule"></div>                    <!-- 34px 짧은 밑줄 -->
<p class="lead">도입 문단. <b>핵심어</b>만 굵게.</p>
```

번호 강조가 필요하면 `<span class="num">①</span>`.
목차 페이지는 `.eyebrow` + `h1.plain`을 쓴다.

---

## 4. 본문 블록

| 클래스 | 용도 | 주의 |
|---|---|---|
| `.grid.g2` `.g3` `.g4` | 카드 배치 | 4열은 문장을 8.8pt로 줄여 쓴다 |
| `.card` | 일반 카드 (`.kicker` `.t` `p`) | `.tinted`로 회색 배경 |
| `.stat-card` | 숫자 강조 (`b` `.l` `.d`) | 표지·요약·실적에 |
| `.callout` | 앰버 좌측선 — 단서·조건 | 페이지당 1개 |
| `.note` | 회색 박스 — 부연 설명 | `.t`로 제목 |
| `.quote` | 파란 좌측선 — 한 문장 선언 | 요약 페이지에 |
| `table` | 비교·명세 | 첫 열은 굵게·줄바꿈 없음. `.free`로 해제 |
| `ul.dot` `ol.num` | 나열 · 순서 | 순서는 파란 원 번호 |
| `.flow` `.pipe` | 단계 흐름 | 마지막 단계에 `.on` |
| `.topo` `.tb` `.trow` `.dashed` | 토폴로지 | `.tb.solid` 강조, `.tb.soft` 연한 강조 |
| `.gantt` | 도입 일정 | `.bar` 위치·너비를 %로 |

---

## 5. 그림

```html
<figure class="crop" style="--h:60mm">
  <img src="assets/화면.png" alt="">
  <figcaption><b>그림 3.</b> 무엇을 보는 화면인지. <i>데모 데이터 기준입니다.</i></figcaption>
</figure>
```

- 16:10 화면을 전폭(174mm)에 넣으면 **109mm**가 되어 한 쪽을 거의 먹는다.
  그래서 `figure.crop`으로 높이를 고정하고 `object-fit:cover; object-position:top center`로 자른다.
- 2×2 갤러리는 `.gallery` 클래스를 붙이면 `62mm`로 통일된다.
- **그림 번호는 문서 전체에서 이어진다.** 페이지를 추가·삭제하면 다시 매긴다.

---

## 6. 표지 · 배표지

```html
<section class="page cover">
  <div class="brand"><div class="brand-mark">RA</div>
    <div><div class="brand-name">제품명</div><div class="brand-sub">ENGLISH CATEGORY</div></div></div>
  <div class="cover-eyebrow">제품 소개 및 도입 제안서</div>
  <h1 class="cover-title">두 줄<br>슬로건.</h1>
  <p class="cover-lead">한 문단.</p>
  <div class="cover-shot"><img src="assets/대표화면.png"></div>
  <div class="cover-stats"><div><b>수치</b><span>설명</span></div>…</div>
  <div class="cover-foot">…</div>
</section>
```

- 배경은 남색 그라디언트 + 점 패턴(`::after`)
- `.cover-shot`은 오른쪽으로 흘려보내 잘리게 둔다(`margin-right:-18mm`) — 의도된 연출
- `.cover-stats`는 3개가 적당하다. 제품을 요약하는 **숫자**여야 한다

---

## 7. 목차

```html
<div class="toc">
  <a><span class="tn">01</span><span class="tt">제목</span><span class="tp">3</span></a>
  …
</div>
```

2열 그리드다. **배열 순서가 좌→우로 채워지므로**, 항목을
`01, 09, 02, 10, 03, 11 …` 순으로 적어야 왼쪽 열에 01~08, 오른쪽 열에 09~16이 온다.

---

## 8. 쪽수·그림번호 재부여

페이지를 넣거나 빼면 스크립트로 다시 매긴다.

```python
import re
s = open('brochure.html').read()
n = [1]                       # 표지는 푸터 없음 → 목차가 2
s = re.sub(r'(<div class="foot"><span>[^<]+</span><span>)\d+(</span></div>)',
           lambda m: (n.__setitem__(0, n[0]+1), f'{m.group(1)}{n[0]}{m.group(2)}')[1], s)
c = [0]
s = re.sub(r'<b>그림 \d+\.</b>', lambda m: (c.__setitem__(0, c[0]+1), f'<b>그림 {c[0]}.</b>')[1], s)
open('brochure.html','w').write(s)
```

목차의 쪽수는 자동으로 맞지 않는다. **손으로 맞춘 뒤 PDF에서 대조한다.**
