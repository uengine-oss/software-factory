# assets

- `docx_builder.py` — python-docx 래퍼. 작업 폴더에 복사해 `from docx_builder import Doc` 로 사용.
  - `d.h1/h2/h3/h4` 제목, `d.o/b/b2` 본문 계층, `d.plain/note/caption/tcap`
  - `d.table(rows, widths=[...], size=8.2, align_center_cols=(0,3))`
    - 셀 값 `'<<'` = 왼쪽 셀과 병합, `'^^'` = 위 셀과 병합
    - **`w:tblGrid` 를 명시하므로 열 너비가 실제로 적용된다** (이게 없으면 LibreOffice/Word 가 균등 분할해 버린다)
  - `d.fig("fig1", "캡션", 16.6)` — `dia/fig1.png` 를 삽입
  - 텍스트 안의 `**...**` 는 굵게로 렌더된다
- `diagram_kit/` — 그림 제작 도구
  - `_style.css` : 나눔명조/나눔고딕 + 3계열 팔레트 + 계층/영역/칩 클래스
  - `render.py` : `python3 render.py fig1 fig2` → `.wrap` 영역을 2배 해상도 PNG 로
  - `svg_helpers.py` : 관계도·스윔레인용 SVG 헬퍼

## 최소 사용 예

```python
import sys; sys.path.insert(0, ".")
from docx_builder import Doc
d = Doc()
d.h1("1. 과제의 필요성")
d.o("본 과제는 **X** 를 개발한다.")
d.tcap("표 1-1. 계층 구조")
d.table([["계층","구성요소","개발 범위"],["① 서비스","화면","5개 업무영역"]],
        widths=[2,5,10], size=8.4, align_center_cols=(0,))
d.tcap("[그림 1] 전체 개념도")
d.fig("fig1", None, 16.6)
d.save("제안서.docx")
```

`Doc` 은 `DIA = <이 파일이 있는 폴더>/dia` 에서 그림을 찾는다. 필요하면 `docx_builder.DIA` 를 바꾼다.
