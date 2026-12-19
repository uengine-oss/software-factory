---
name: manual
description: speckit spec.md를 읽고 Playwright headed 모드로 시나리오를 시연·스크린샷하여 python-docx DOCX 사용자 매뉴얼을 자동 생성합니다. "매뉴얼 만들어", "사용자 가이드 만들어", "docx 매뉴얼", "/manual", "spec 기반 매뉴얼", "스크린샷 매뉴얼" 등의 표현이 있을 때 트리거.
---

# manual — Spec 기반 DOCX 사용자 매뉴얼 자동 생성

`specs/<feature>/spec.md` (speckit 형식)를 읽고,
Playwright **headed 모드**로 앱을 시연하여 스크린샷을 캡처한 뒤,
**python-docx**로 엔드유저 관점의 DOCX 매뉴얼을 자동 생성한다.

---

## ARGUMENTS 해석

```
/manual [spec_path] [options]
```

- `spec_path`: 대상 spec.md 경로 (기본값: `.specify/feature.json` → `feature_directory/spec.md`)
- 앱 URL, 시작 스크립트, 출력 경로는 spec과 프로젝트 구조에서 자동 추론

인수 없이 호출하면 `.specify/feature.json`에서 현재 feature를 읽는다.

---

## 전체 실행 순서

### PHASE 1 — 준비 (환경 점검)

1. **spec.md 로드**: `spec_path` → User Stories, 앱 개요, 기능 목록 파악
2. **앱 실행 중 여부 확인**: `curl -s <backend>/api/health` 또는 `curl -s <frontend>`
   - 미실행 시: `start.sh` 또는 `npm run dev` + 백엔드 실행 안내
3. **샘플 파일 탐색**: `find . -name "sample.pdf" -o -name "sample.docx"` 등
4. **playwright.config.js 위치 탐색**: `find . -name "playwright.config.js" -not -path "*/node_modules/*"`

### PHASE 2 — Playwright 헤디드 데모 작성 및 실행

5. **`headed-demo` 프로젝트 추가**: playwright.config.js에 없으면 삽입
   ```javascript
   {
     name: 'headed-demo',
     use: { browserName: 'chromium', headless: false, slowMo: 600,
            viewport: { width: 1400, height: 900 } }
   }
   ```
6. **데모 스펙 작성**: `tests/manual-demo.spec.js` (아래 규칙 참조)
7. **데모 실행**: `npx playwright test tests/manual-demo.spec.js --project=headed-demo`
8. **스크린샷 확인**: `find . -name "demo-*.png"` → 캡처된 파일 목록 및 경로 확인

### PHASE 3 — DOCX 생성

9. **`generate_user_manual.py` 작성** (아래 패턴 참조)
10. **실행**: `python3 generate_user_manual.py`
11. **결과 보고**: 출력 경로, 파일 크기, 스크린샷 수

---

## Playwright 데모 스펙 작성 규칙

### 파일 위치 및 기본 구조

```javascript
// tests/manual-demo.spec.js
const { test, expect } = require('@playwright/test');
const path = require('path');

const FRONTEND = 'http://localhost:5174';  // 앱에 맞게 조정
const SS = (n, label) =>
  `test-results/demo-${String(n).padStart(2, '0')}-${label}.png`;

test.describe('앱이름 매뉴얼 데모', () => {
  test('전체 사용 흐름 — 스크린샷 캡처', async ({ page }) => {
    // 각 STEP을 순서대로
  });
});
```

### 스크린샷 명명 규칙

```javascript
// 반드시 2자리 순번 포함
await page.screenshot({ path: SS(1, 'initial-screen') });
// → test-results/demo-01-initial-screen.png
```

### Strict Mode 대응 — 복수 요소 로케이터

```javascript
// ❌ 여러 요소 매칭 시 오류
await expect(page.locator('.collection-item')).toBeVisible();

// ✅ .first() 또는 .nth() 사용
await expect(page.locator('.collection-item').first()).toBeVisible();

// 마지막 항목 선택 (방금 추가된 항목)
const items = page.locator('.collection-item');
const count = await items.count();
await items.nth(count - 1).click();
```

### SSE 스트리밍 완료 대기

```javascript
async function waitForStreamingDone(page, timeout = 120000) {
  // 스트리밍 배지(.streaming-badge)가 사라질 때까지 대기
  await page.waitForFunction(
    () => document.querySelector('.streaming-badge') === null,
    { timeout }
  );
  await page.waitForTimeout(800);  // 렌더링 안정화
}
```

스트리밍 배지 클래스가 다른 앱이라면:

```javascript
// 텍스트 안정화 감지 방식 (범용)
async function waitForStableText(page, selector, timeout = 120000) {
  let last = '', stableCount = 0;
  const deadline = Date.now() + timeout;
  while (Date.now() < deadline) {
    await page.waitForTimeout(2000);
    const cur = await page.locator(selector).last().innerText().catch(() => '');
    if (cur.length > 30 && cur === last && ++stableCount >= 2) return;
    else { stableCount = 0; last = cur; }
  }
}
```

### contenteditable 입력 (TipTap 등)

```javascript
// fill()은 contenteditable에서 동작 안 함
const ed = page.locator('.ProseMirror[contenteditable="true"]').first();
await ed.pressSequentially('질문 내용', { delay: 30 });
```

### confirm 다이얼로그 자동 수락

```javascript
page.on('dialog', dialog => dialog.accept());
await page.locator('.btn-delete').first().click();
```

### 권장 시나리오 순서 (spec.md User Stories 기준)

```
01. 서비스 초기 화면 (접속 직후)
02. 주요 입력 영역 hover / 시각화
03. 핵심 데이터 입력 또는 파일 업로드 시작
04. 처리 중 상태 (스피너, 로딩)
05. 입력/업로드 완료
06. 목록 또는 결과 화면
07. 항목 선택 → 다음 단계 활성화
08. 핵심 기능 입력 (질문, 검색어 등)
09. 처리 중 (스트리밍, 로딩 배지)
10. 결과 완료 (답변, 출력)
11. 부가 정보 표시 (출처, 메타, 상세)
12. 접기/펼치기 인터랙션
13. 확장 정보 (태그, 메타데이터)
14. 후속 입력 (다중 턴, 연속 사용)
15. 후속 처리 중
16. 후속 결과
17. 복수 상태 화면 (다중 항목)
18. 초기화 / 리셋
19. 삭제 hover
20. 삭제 완료
```

---

## DOCX 생성기 (`generate_user_manual.py`) 패턴

### 경로 설정

```python
from pathlib import Path
from datetime import date
from docx import Document
from docx.shared import Inches, Pt, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH

BASE  = Path(__file__).parent           # 스크립트 위치 기준
SHOTS = BASE / "test-results"           # 스크린샷 디렉터리
OUT   = BASE / "../../specs/001-xxx/manual.docx"  # 출력 경로
OUT.parent.mkdir(parents=True, exist_ok=True)
```

### 스크린샷 목록 정의

```python
# (순번, 파일명, 캡션) 형식
SCREENSHOTS = [
    (1,  "demo-01-initial-screen.png",   "초기 화면 — 서비스 접속 시 표시되는 메인 화면"),
    (2,  "demo-02-upload-zone.png",      "파일 업로드 영역"),
    # ... 순서대로 나열
]
```

### 핵심 헬퍼 함수

```python
def add_screenshot(doc, filename, caption, width=5.8):
    path = SHOTS / filename
    if path.exists():
        doc.add_picture(str(path), width=Inches(width))
        doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    else:
        p = doc.add_paragraph(f"[이미지 없음: {filename}]")
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.runs[0].font.color.rgb = RGBColor(0xCC, 0x00, 0x00)
    cap = doc.add_paragraph(f"▲ {caption}")
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for run in cap.runs:
        run.font.size = Pt(9)
        run.font.italic = True
        run.font.color.rgb = RGBColor(0x71, 0x80, 0x96)

def add_note(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.8)
    run = p.add_run(f"💡 {text}")
    run.font.size = Pt(9.5)
    run.font.color.rgb = RGBColor(0x2B, 0x6C, 0xB0)

def add_warning(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.8)
    run = p.add_run(f"⚠️  {text}")
    run.font.size = Pt(9.5)
    run.font.color.rgb = RGBColor(0xC0, 0x53, 0x21)
```

### 문서 구조 (엔드유저 관점)

```
표지          서비스명, 버전, 발행일, 대상 독자, 서비스 주소
목차          수동 목차 (섹션 목록)
1. 서비스 소개  3~4줄 개요 + 주요 기능 흐름 (불릿)
2. 시작하기 전에 접속 정보, 지원 브라우저, 파일 형식 표
STEP 1~N     spec.md User Story 순서대로
             각 STEP: 설명 문단 + 스크린샷 + 💡 팁 / ⚠️ 경고
FAQ          6~8개 Q&A (이슈·제약사항 → FAQ 변환)
보안 주의사항  ✅ Do / ❌ Don't 체크리스트
```

### 여백 설정

```python
for section in doc.sections:
    section.top_margin    = Cm(2.5)
    section.bottom_margin = Cm(2.5)
    section.left_margin   = Cm(3.0)
    section.right_margin  = Cm(2.5)
```

### python-docx 설치 확인

```bash
python3 -c "from docx import Document; print('OK')" 2>/dev/null \
  || pip3 install python-docx
```

---

## spec.md → 매뉴얼 매핑 규칙

| spec.md 섹션            | DOCX 매핑                              |
|-------------------------|----------------------------------------|
| Overview                | 서비스 소개 본문                        |
| User Story (P1, P2...)  | STEP 1, STEP 2... (우선순위 순)        |
| Acceptance Scenarios    | 각 STEP의 설명 문단                    |
| Edge Cases              | FAQ의 예외 상황 Q&A                    |
| Assumptions             | 시작하기 전에 표 + FAQ                 |
| 제약사항/알려진 이슈     | FAQ + ⚠️ 경고 박스                    |

---

## 출력 파일 경로 규칙

```
specs/<feature-dir>/
├── spec.md                  ← 입력 (speckit 스펙)
├── manual.docx              ← 출력 (이 skill의 결과물)
└── checklists/
    └── requirements.md
```

DOCX 생성기(`generate_user_manual.py`)와 데모 스펙(`tests/manual-demo.spec.js`)은
앱 디렉터리(playwright.config.js와 같은 위치)에 저장한다.

---

## 실행 시 주의사항

- **앱이 실행 중이어야 한다**: 헤디드 테스트 전 반드시 백엔드+프론트엔드 기동 확인
- **workers: 1 필수**: playwright.config.js에 `workers: 1` 설정 (상태 공유 때문)
- **slowMo 600 이상**: 시각적 시연에 적합한 속도, 너무 낮으면 UI 반응 전에 진행됨
- **스크린샷 경로는 실행 디렉터리 기준**: `page.screenshot({ path: ... })`의 상대 경로는 `npx playwright test`를 실행한 디렉터리 기준
- **기존 컬렉션/데이터**: 앱에 기존 데이터가 있으면 locator strict mode 오류 발생 → `.first()` 또는 `.nth()` 사용
- **DOCX 생성기 경로**: `Path(__file__).parent` 기준으로 모든 경로를 설정하면 실행 위치 무관하게 동작

---

## Done When

- [ ] spec.md를 읽고 User Stories 파악 완료
- [ ] 앱 실행 중 확인 (또는 시작 안내)
- [ ] `tests/manual-demo.spec.js` 작성 및 실행 완료
- [ ] `test-results/demo-*.png` 스크린샷 캡처 확인
- [ ] `generate_user_manual.py` 작성 및 실행 완료
- [ ] `specs/<feature>/manual.docx` 생성 확인 (파일 크기 보고)
