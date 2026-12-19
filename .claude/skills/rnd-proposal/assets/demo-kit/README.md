# demo-kit — 사전 시연 재사용 조각

`references/live-demo.md` 의 절차에서 매번 다시 쓰게 되는 것들.

| 파일 | 용도 |
|---|---|
| `ontology_mcp_client.py` | 온톨로지 제품의 build / search MCP 를 SSE 로 호출하는 최소 클라이언트(원본 회사에서는 온톨로지 스튜디오). 주소는 환경 변수 `ONTOLOGY_BUILD_MCP_URL` · `ONTOLOGY_SEARCH_MCP_URL` 로 준다. `MCP(url).call("tool_name", arg=...)` — 첫 인자가 `_tool` 이라 `name` 같은 인자명과 충돌하지 않는다. |
| `run_scenarios_template.py` | 에이전트 단독 시나리오 실행 + **골든 팩트 정규식 채점** 하네스. `SCENARIOS` 와 `PREAMBLE` 만 도메인에 맞게 바꾼다. 소요·참조노드·조회 테이블·인용 조문을 함께 기록한다. |
| `record_full_demo_template.mjs` | **전 과정 통합 영상** 녹화 템플릿(Playwright). 캡처해 둔 PNG 를 `video-full/assets/sNN.png` 로 모아 두고 장면 헤더(구간 칩+제목)만 얹어 재생한다. `pan:true` 세로 스크롤 / `pan:'x'` **세로 꽉 채우고 좌→우 훑기**(가로로 긴 BPMN 도면 필수) 지원. |
| `export_run.py` | 프로세스 실행 인스턴스의 활동별 산출물·도구 호출·소요를 DB 에서 그대로 뽑아 `runs/process-run.json` 으로 남긴다. SQL 은 원본 회사 업무 플랫폼의 `todolist`·`events` 테이블 기준 예시이므로 `<YOUR_PRODUCT>` 의 실행 기록 테이블에 맞게 고친다. DB 컨테이너는 `DEMO_DB_CONTAINER`. |

## 매번 걸리는 것 (미리 알아 둘 것)

- `class_bind_datasource` 에 **`column_map` 없으면 SQL 허용목록이 빈다** → 조회 전부 실패
- 스키마를 **`POST /api/schema/{id}/publish`** 해야 런타임이 바인딩을 본다
- `batch_ingest` 는 노드 **`id`** 로 MERGE — 없으면 전부 한 노드로 합쳐진다
- 에이전트 규칙에 **"가상 클래스에 graph_cypher/resolve_entity 금지, SQL 만"** 을 금지형 + SQL 예시로
- 딥에이전트 루트는 도구를 갖지 않는다 → 활동 지시문에 **`task()` 위임 강제**
- (원본 회사 업무 플랫폼 예) 에이전트 워크아이템은 `status='IN_PROGRESS' AND agent_orch=... AND draft IS NULL`
  조건으로 **에이전트 서버가 폴링**한다. 폴링이 멈춰 있으면 프로세스가 IN_PROGRESS 에서 영원히 대기한다
  → 에이전트 서버 로그부터 확인
- 통합 영상 내레이션 합성은 **장면 시작 시각 정렬**로 — 장면별 `adelay=250,apad -t <길이>` 로 잘라
  `concat` 한다. `amix` 로 18트랙을 한 번에 섞으면 실패한다. TTS 파일명 규약(`scene-01.wav`)을 먼저 확인
