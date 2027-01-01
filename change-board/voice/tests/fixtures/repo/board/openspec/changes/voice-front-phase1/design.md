# 설계 — 공장 실시간 음성 1단계(합성 예시)

## 1. 구조

음성 앞단은 이 맥에서 프로세스 하나로 돈다.

```mermaid
flowchart LR
  PWA["PWA 음성 페이지"] -->|WebRTC| GW["음성 앞단"]
  GW <-->|WebSocket| ENG["OpenAI Realtime"]
  GW --> TOOLS["공장 도구"]
  TOOLS -->|읽기| BOARD["보드 장부"]
  TOOLS -->|맡기기| VIN["voice-inbox.jsonl"]
```

| 부품 | 하는 일 |
|---|---|
| 음성 앞단 | 말 차례 · 끼어들기 · 도구 |
| 공장 도구 | 장부 읽기 · 맡기기 |

## 2. 결정

- 엔진은 OpenAI Realtime(gpt-realtime-2.1)
- 「맡겼어요」는 접수 번호가 있을 때만

## 3. 영상

- 데모 · 설명 두 편(아직 없음)

## 4. 그림

### 4-1. 소리 길(흐름도)

```mermaid
flowchart TB
  MIC["마이크"] --> VAD["말 감지"]
  VAD --> ENG["엔진(marin)"]
  ENG --> SPK["스피커"]
  ENG --> STAGE["그림 무대"]
```

### 4-2. 흐름 — 말 한 차례(순서도)

```mermaid
sequenceDiagram
  participant P as 사람(PWA)
  participant G as 음성 앞단
  participant E as 엔진(marin)
  participant T as 공장 도구
  P->>G: 말(WebRTC)
  G->>E: 소리 조각
  opt 도구가 필요할 때
    E->>T: change_doc · list_changes
    T-->>E: 결과 · 화면 본문
  end
  alt 그림이 든 답
    G-->>P: 무대에 그림 · 설명 계획
  else 글만
    G-->>P: 말풍선
  end
  E-->>G: 답(소리)
  G-->>P: 들리는 말
```
