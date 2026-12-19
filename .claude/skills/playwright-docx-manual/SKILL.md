---
name: playwright-docx-manual
description: Playwright 헤디드 모드 데모를 실행하고 캡처된 스크린샷을 DOCX 사용자 매뉴얼로 자동 생성합니다. "매뉴얼 만들어", "사용자 가이드 docx", "스크린샷으로 매뉴얼", "playwright 데모 후 문서화", "/playwright-docx-manual", "UI 테스트 결과를 문서로", "헤디드 데모 후 매뉴얼" 등의 표현이 있을 때 트리거. Playwright headed 모드로 UI 시나리오를 시연하고, 캡처된 PNG 스크린샷들을 python-docx로 엔드유저 관점 매뉴얼 DOCX에 배치합니다.
---

# Playwright DOCX Manual Skill

Playwright **headed 모드** 데모를 실행하고 캡처된 스크린샷을 기반으로
**엔드유저 관점의 DOCX 사용 매뉴얼**을 자동으로 생성하는 skill입니다.

---

## 이 skill이 하는 일

1. **시나리오 파악**: 사용자가 설명하거나 기존 `.spec.js` 파일에서 시나리오 흐름을 파악한다.
2. **Playwright 테스트 작성**: `tests/` 디렉터리에 헤디드 모드 `.spec.js` 파일을 작성하되, 각 단계마다 `page.screenshot()`으로 `test-results/` 에 순번 있는 PNG를 저장한다.
3. **데모 실행**: `npx playwright test --project=headed-demo` 로 실제 브라우저에서 시연한다.
4. **DOCX 생성기 작성**: `generate_user_manual.py` 를 작성하고 `python-docx` 로 매뉴얼을 빌드한다.
5. **DOCX 빌드**: Python 스크립트를 실행하여 최종 `.docx` 파일을 출력한다.

---

## Playwright 테스트 작성 규칙

### 스크린샷 명명 규칙
```javascript
// 반드시 순번을 포함: demo-01-xxx.png, demo-02-xxx.png, ...
await page.screenshot({ path: `test-results/demo-${String(n).padStart(2,'0')}-${label}.png` });
```

### TipTap 에디터 입력 (Open WebUI 채팅 등)
```javascript
// fill()은 contenteditable에서 동작하지 않으므로 pressSequentially 사용
const ed = page.locator('#chat-input .ProseMirror, .ProseMirror[contenteditable="true"]').first();
await ed.pressSequentially(text, { delay: 30 });
```

### AI 응답 완료 대기 (스트리밍 응답)
```javascript
// 텍스트 안정화 감지 — 6초간 변화 없으면 완료로 판단
async function waitForStableResponse(page) {
  let lastLen = 0, stableCount = 0;
  while (true) {
    await page.waitForTimeout(3000);
    const len = await page.evaluate(() =>
      document.querySelectorAll('.prose p, .markdown p, .message-content p')
        .length > 0 ? Array.from(
          document.querySelectorAll('.prose p, .markdown p')
        ).map(e => e.innerText).join('').length : 0
    );
    if (len > 50) {
      if (len === lastLen && ++stableCount >= 2) return;
      else stableCount = 0;
      lastLen = len;
    }
  }
}
```

### playwright.config.js 필수 설정
```javascript
projects: [
  { name: 'headed-demo', use: {
      browserName: 'chromium', headless: false,
      slowMo: 500, viewport: { width: 1400, height: 900 }
  }}
],
workers: 1,   // 순차 실행 필수 (상태 공유 때문에)
```

---

## DOCX 생성기 (`generate_user_manual.py`) 패턴

```python
from docx import Document
from docx.shared import Inches, Pt, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH

RESULTS = Path("test-results")
OUT     = Path("사용자매뉴얼.docx")

# 스크린샷 목록 (파일명, 캡션)
SCREENSHOTS = [
    ("demo-01-login.png",    "1. 로그인 화면"),
    ("demo-02-main.png",     "2. 메인 화면"),
    # ...
]

def screenshot(doc, filename, caption, width=5.5):
    path = RESULTS / filename
    if path.exists():
        doc.add_picture(str(path), width=Inches(width))
        doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
        cap = doc.add_paragraph(f"▲ {caption}")
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cap.runs[0].font.size = Pt(9)
        cap.runs[0].font.italic = True
```

### 매뉴얼 구조 (엔드유저 관점)
```
표지 (서비스명, 버전, 발행일, 대상, 문의처)
목차
1. 서비스 소개 (3~4줄 개요 + 흐름 단계)
2. 시작하기 전에 (접속 주소, 계정 안내 표)
STEP 1 ~ N (각 단계: 설명 + 스크린샷)
FAQ (6~8개 Q&A)
보안 주의사항 (Do / Don't 체크리스트)
```

---

## python-docx 실행 방법

```bash
# venv가 있는 경우
PYTHONPATH=/path/to/venv/lib/python3.x/site-packages \
  /path/to/venv/bin/python generate_user_manual.py

# 시스템 Python
pip install python-docx && python generate_user_manual.py
```

---

## 전체 실행 순서

```bash
# 1. Playwright 헤디드 데모 실행
cd playwright-tests
npx playwright test tests/end-user-demo.spec.js --project=headed-demo

# 2. 스크린샷 확인
ls test-results/demo-*.png

# 3. DOCX 생성
python generate_user_manual.py
# → 사용자매뉴얼.docx 생성

# 4. 파일 확인
ls -lh *.docx
```

---

## 주의사항

- `python-docx`가 없으면 venv의 pip으로 설치 후 `PYTHONPATH` 지정해서 실행
- 스크린샷이 없는 항목은 `[이미지 없음: filename]` 텍스트로 자동 대체됨
- headed 모드는 `slowMo: 500` 이상으로 설정해야 시각적으로 자연스러움
- AI 응답 대기 시 stop 버튼 감지보다 텍스트 안정화 감지가 더 신뢰도 높음
