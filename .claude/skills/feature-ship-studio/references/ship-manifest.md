# ship.json — 한 기능의 칸

계획 폴더(`docs/<feature>/ship.json`)에 둔다. `scripts/ship_check.py` 가 읽어 칸마다 ✅ / ◐ / ✗ 를 낸다.
경로는 절대 경로이거나, `repo` · `site` · `spec_repo` · `demo` 기준 상대 경로다. 아직 정하지 않은 칸은 지우지 말고
비워 둔다. 빈칸도 ✗ 로 보고된다. 일부러 하지 않는 칸은 `"skip": "이유"` 로 적는다(`videos` · `changelog` 도 칸 전체를
`{"skip": "이유"}` 로 둘 수 있다 — 화면 검토 회차처럼 기능 영상 · CHANGELOG 가 없을 때, 견본은 `screen-review-ship/references/ship-review-round.json`).

```json
{
  "feature": "agentic-bpm",
  "repo": "<YOUR_WORKSPACE>/<YOUR_PRODUCT_REPO>-agentic",
  "branch": "feat/agentic-bpm",
  "plan": "docs/agentic-bpm/plan.md",

  "tests": {
    "unit": ["server/test/policy.test.js"],
    "e2e": ["server/test/scenario-mail.e2e.mjs"],
    "run": "cd server && node --test test/policy.test.js test/agentic-regression.test.js"
  },
  "regression": {
    "cases": "server/test/agentic-cases.json",
    "runner": "server/test/agentic-regression.test.js",
    "playwright": "e2e/tests/feature/agentic.spec.js",
    "catalog": "e2e/README.md",
    "catalog_heading": "정책 가드레일"
  },
  "spec": {
    "spec_repo": "<YOUR_WORKSPACE>/<YOUR_PRODUCT_REPO>-add-agentic-guardrails",
    "id": "<service>_agentic-guardrails",
    "change": "openspec/changes/add-agentic-guardrails"
  },
  "videos": [
    {"slug": "agentic-mail-ko", "demo": "<YOUR_WORKSPACE>/<YOUR_PRODUCT_REPO>/demo/product", "youtube": "XXXXXXXXXXX"}
  ],
  "tutorial": {
    "site": "<scratchpad>/site-wt",
    "docs": "<docs>",
    "out": "<out>",
    "chapter": "guardrails",
    "part": "확장과 운영",
    "english": {"skip": "영문판은 다음 영문 동기화 때"}
  },
  "product_page": {
    "file": "contents/<product-page>.html",
    "video_ids": ["XXXXXXXXXXX"],
    "english": true,
    "en_videos_map": "tools/en-videos.json"
  },
  "changelog": "CHANGELOG.md",
  "memory": "<자동 메모리 폴더>/feature-agentic-bpm.md"
}
```

`<…>` 자리는 실제 경로로 바꿔 적는다(`ship_check.py` 는 자리표시자를 풀지 않는다). `<자동 메모리 폴더>` 는 Claude Code 가 이 프로젝트에 쓰는
메모리 폴더(`~/.claude/projects/<프로젝트 경로를 - 로 이은 이름>/memory`)다.

검사 내용 (`ship_check.py`):

| 칸 | 검사 |
|---|---|
| plan | 파일 있음 |
| tests | 파일 있음. `--run` 이면 `tests.run` 을 실행하고 종료 코드와 통과·실패 수를 본다 |
| regression | cases JSON 이 배열이고 비어 있지 않음, runner 가 그 파일 이름을 읽음, playwright 파일 있음, 카탈로그에 `catalog_heading` 절이 있음 |
| spec | change 가 있으면 그 스펙 델타(`<change>/specs/<id>/spec.md`, Accept 뒤면 archive 폴더)에 `## ADDED/MODIFIED Requirements` · `### Requirement:` · `#### Scenario:` · WHEN/THEN, 없으면 `openspec/specs/<id>/spec.md` 에 `## Purpose` 와 같은 것들. 한글 비율이 충분함, 저장소 `e2e/README.md` 있음, `e2e/results/` 비어 있지 않음 |
| videos | `<demo>/<slug>/out/<slug>-ko.mp4` · `NOTES.md` 있음, youtube ID 가 11자 형식이고 `<slug>/youtube.json` 이나 NOTES 에 있음, 카탈로그에 ID 가 있음 |
| tutorial | `tools/<docs>/src/<chapter>.md` 첫 줄 `# `, 둘째 비지 않은 줄 `> `, build.py CHAPTERS 에 slug, 빌드된 `docs/<out>/<chapter>.html` 있음, videos.json 에 slug→ID, sitemap 에 URL |
| product_page | 페이지(`product_page.file`, 꼭 적는다)에 `data-yt="<id>"` 와 `href="#v-<id>"` 가 있음. english 면 `en/<file>` 갤러리에 그 영상(영문 영상 대응표 `en_videos_map` 에 `en_id` 가 있으면 그 영어 ID)이 있음 |
| changelog | `[Unreleased]` 아래에 feature 이름이나 스펙 ID 가 나옴 |
| memory | 파일 있음, `MEMORY.md` 에 그 파일 이름이 있음 |

튜토리얼 사이트가 이 모양(`tools/<docs>/build.py` + `src/` + `videos.json` → `docs/<out>/`)이 아니면 칸은 그대로 두고
`ship_check.py` 의 tutorial 칸 검사만 자기 사이트 모양에 맞게 고친다. `docs` 를 비우면 `tutorial-docs`, `out` 을 비우면 `tutorial` 로 본다.

## 제품 하나를 통째로 내보낼 때 (여러 기능·자체 튜토리얼 사이트)

- `"specs": [{spec_repo, id, change?}, …]` — 스펙 여러 개. 칸 이름은 `spec:<id>`.
- `"regressions": [{cases, runner, playwright, catalog, catalog_heading}, …]` — 시나리오마다 회귀 묶음.
  cases 파일은 배열이거나 `{"about": …, "cases": [...]}`, 또는 묶음별 목록 `{"boundary": [...], "pack": [...]}` 이어도 된다(목록을 모두 센다).
- `"tutorial"`: `"docs": "<제품>-docs"`(tools/<docs>), `"out": "<제품>"`(docs/<out>), `"chapters": [...]`, `"no_video": ["index", "start"]`(영상·따라 하기·확인 문제를 요구하지 않는 장).
