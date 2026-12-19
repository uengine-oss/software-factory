# 에이전트 브리프 견본

에이전트는 이 대화를 모른다. 브리프에 목표·읽을 파일·규칙·하지 말 것·보고할 것을 다 적는다. `<…>` 는 제품에 맞게 채운다.
공통 금지: 유료 TTS 실행, 커밋·푸시·게시, 사용자 실제 데이터 폴더, 다른 작업이 쓰는 디버깅 포트. 앱을 띄우는 에이전트는
각자 새 데이터 폴더(스크래치 아래).

## 장별 영상 대본 (장 5~6개씩, 3~4개 병렬)

> Write video scripts (Korean narration + which picture to show) for chapter videos of the <product> tutorial. Working dir
> <app>/demo/chapters; the engine is $CLAUDE_PROJECT_DIR/.claude/tools/video/build.py (call that folder V). Read V/README.md,
> the docstring at the top of V/build.py, and scripts/<본보기 slug>.json (accepted example —
> match tone, scene size, structure). Your chapters: <slug → number …>. For each: read <src>/<slug>.md and say only what it
> says; pick real screens first (list what exists: q/index.json, tutorial img/, concept images, demo recordings' narration.json
> to see each scene — open images with Read before choosing); slides for concept tables/code; 2–4 minutes (~8.5 chars/s);
> run `python3 $V/build.py --frames <slug>` and look at the PNGs; fix overflow. Don't run the paid build, don't edit build.py or
> others' scripts. Report: scenes, characters, est. length, what couldn't be shown, doubts about the source.

영문 대본이면: 기준은 영문 본문(src-en), 영어 약 18자/초(2,500~3,500자), 자막 = 나레이션, 한국어 홈페이지 그림은 영문 캡처나
슬라이드로 바꿀 것, 아직 없는 그림은 자리표시로 나오는 게 정상.

## 튜토리얼 번역 (장 8개씩, 3개 병렬)

> Translate part of the <product> tutorial from Korean into English (published at <en URL>, readers: students). Sources
> <src>/<slug>.md → write <src-en>/<slug>.md only. Read the glossary first and use its terms exactly, including the English sample
> data. Keep the markdown structure exactly (headings, tables, admonitions + translated titles, steps/details blocks, code
> fences, image refs; first line `# Title`, then `> summary`). Keep code valid; translate Korean data literals/labels/aliases
> to match the English sample and update result tables. Anchors → English heading slugs; product page links → the /en/ page;
> "N장" → "Chapter N". Plain friendly technical English, not longer than the Korean. UI labels not in the glossary: bold, and
> list them. Report: files, English titles, the label list.

## UI 이름 대조 (하나)

> Make the English tutorial use exactly the UI labels the English app shows. For every label the Korean chapter quotes (「…」
> and bold buttons/tabs/fields/statuses), look up the dictionary's English (<ko-en.json>: exact / patterns / context) and use
> exactly that in the English chapter (bold). The app wins. Keep sentences natural; update anchors if a heading changes.
> Also fix result tables whose order changed with the English data (ORDER BY name). Edit only src-en. Report per chapter.

## 사전 만들기 (하나)

> Build the Korean→English UI dictionary for the app's English mode. Deliverables: scripts/i18n-extract.py (rerunnable; scans
> <sources>, writes i18n/strings.json and i18n/missing.txt) and <ko-en.json> in translate.js's shape (exact / patterns with {0}…
> / context). Sources: the built SPA, backend messages returned for display, the shell, main-process menus/errors, other
> origins' add-ons, the SDK. Skip logs and LLM prompts. Glossary terms exactly; buttons short, messages as sentences; Korean
> counters usually vanish. Report counts per source, skips, coined terms.

## 영어 모드 시연 녹화 (폴더 2개씩)

> Record <folder A> and <folder B> again in English mode. Add a DEMO_LANG=en switch to each record.js (launch with
> <LANG env>=en, write to capture-en/, English for everything typed or checked — the English of a Korean label is in the
> dictionary), keep the Korean path unchanged, keep scene numbers identical. Run on NEW data folders; open frames from every
> scene; nothing may be Korean. Missing strings → `python3 scripts/i18n-add.py …` (it has a lock), then record again. Don't
> edit app code — report app bugs instead. Report: finished?, scene counts vs Korean, entries added, what's still wrong.

## 영문 튜토리얼 그림 (하나)

> Retake the tutorial's screenshots in English mode: for every Korean image in <img dir> except the ones the demo recordings
> provide, reproduce the same screen and state in the English app (per the English chapter text), same pixel size and theme,
> WebP ~85, into <en img dir>. Write the walk as a script (demo/tutorial-shots/capture.js) on a NEW data folder. Check each
> next to the Korean original. Report: images, ones not reproducible, entries added, chapter text that doesn't match the app.

## 개념도 영어판 (하나)

> Make English versions of these figures (raster images with Korean text) with the same structure, layout, colours and size:
> rebuild each as HTML/SVG, render with Playwright, save WebP under images/<product>/en/. Cut icons from the originals. Shorten
> wording rather than shrinking text; compare each result with the original. Report outputs and any content changes.
