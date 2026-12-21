// change 보드 예시 데이터(지어낸 저장소 · 이름 · 계정 — 실제 고객 · 사람 이름 · 메일 없음). docs/CONTRACT.md 의 스냅숏 JSON 모양 그대로, 그리고 수집기가
// 시트에 쓰는 모양(탭 「변경」 · 「문서」 · 「받은 사건」 · 「정보」 · (v1.3) 「역할」)으로 바꾸는 toSheet. 시험(tools/test.mjs)과 화면 사진이 쓴다.
//   example(now) → { snapshot, docs: { key: [{doc, body}] }, events: [[시각, 누가, key, 종류, 글, 처리 시각, 처리 결과]], roles: [[이메일, 이름, po, uiux, architect]] }
//   now: 기준 시각(ms) — 「N분 전」이 늘 같게. 약속 v1.2(pr.head · hold · action · 받은 사건) · v1.3(계획 검토 · 승인 · 새 요청 · 역할) ·
//   v1.4(저장소 미정 auto · 음성 첨부 kind=audio · change 여럿으로 이음) · v1.5(단계 열 개 — 단계마다 카드 하나 이상 · 순서대로 승인 · 거절)
import { execFileSync } from 'node:child_process' // (v1.21) 처리 현황 예시는 수집기 throughput.py 로 센다(tp-example.py)
const REPO_A = 'example-org/notes-app', REPO_B = 'example-org/handbook'
const KST = 9 * 3600 * 1000
export function kstText(ms) { return new Date(ms + KST).toISOString().slice(0, 19).replace('T', ' ') }
export function kstIso(ms) { return new Date(ms + KST).toISOString().slice(0, 19) + '+09:00' }

const DESIGN_TRASH = `# 설계 — 휴지통

## 배경
지운 노트를 바로 없애지 않고 **30일 동안** 휴지통에 둔다. 되살리기는 한 번 누르기.

## 구조

\`\`\`mermaid
classDiagram
  class Note {
    +id: string
    +title: string
    +deletedAt: Date?
    +restore()
  }
  class TrashBin {
    +list(owner) Note[]
    +purgeOlderThan(days)
  }
  class PurgeJob {
    +runDaily()
  }
  TrashBin "1" --> "*" Note : 담는다
  PurgeJob ..> TrashBin : 30일 지난 것 비우기
\`\`\`

## 되살리기 흐름

\`\`\`mermaid
sequenceDiagram
  actor U as 사용자
  participant W as 웹 화면
  participant A as API
  participant D as DB
  U->>W: 휴지통에서 「되살리기」
  W->>A: POST /notes/{id}/restore
  A->>D: deletedAt = null
  D-->>A: 1행
  A-->>W: 200 · 노트
  W-->>U: 원래 폴더에 다시 보임
\`\`\`

## 결정
| 항목 | 고른 것 | 까닭 |
|---|---|---|
| 보관 기간 | 30일 | 다른 편집기와 같은 기대 |
| 비우기 | 하루 한 번 | 부하가 작다 |

> 바깥 저장소(첨부)는 노트와 함께 30일 뒤 지운다.
`
const SPEC_TRASH = `## ADDED Requirements

### Requirement: 지운 노트는 30일 동안 휴지통에 남는다
사용자가 노트를 지우면 시스템은 그 노트를 휴지통으로 옮기고, 30일이 지나기 전에는 되살릴 수 있게 해야 한다(SHALL).

#### Scenario: 지운 노트 되살리기
- **WHEN** 사용자가 노트를 지운 뒤 휴지통에서 「되살리기」를 누른다
- **THEN** 노트가 원래 폴더에 다시 보인다

#### Scenario: 30일이 지나면 비운다
- **WHEN** 노트를 지운 지 30일이 지났다
- **THEN** 하루 한 번 비우기에서 노트와 첨부가 지워진다
`
const TASKS_TRASH = `## 1. 저장
- [x] 1.1 notes 에 deletedAt 칸
- [x] 1.2 지우기 = deletedAt 채우기

## 2. 화면
- [x] 2.1 휴지통 목록
- [x] 2.2 되살리기 단추

## 3. 비우기
- [x] 3.1 하루 한 번 작업(30일)
`
const RECORD_TRASH = `# 기록 — 휴지통

- 시험: 단위 12 · 브라우저 4 통과
- PR: https://github.com/example-org/notes-app/pull/41 (feat/add-trash-bin)
  - 함께 감: web-shell https://github.com/example-org/web-shell/pull/7

## 영상

| 영상 | 주소 | 길이 |
|---|---|---|
| 데모(실제 화면) | https://youtu.be/demoVideo01 | 1:52 |
| 구현 설명 | https://www.youtube.com/watch?v=explainVd02 | 2:40 |

- 다시 찍기 전 첫 판(남겨 둠). 이전 버전: 데모 https://youtu.be/demoOldV001 (1:30, 검수 전) · 설명 https://youtu.be/explOldV002

## 남은 것
- 첨부가 큰 노트의 비우기 시간 측정
`
// (v1.8) tech-spike 보고서 견본(지어낸 내용)
const RS_REPORT = `# 연구 — 문단 단위 자동 합치기(CRDT)

- 결론: 조건부 가능
- 한 줄: 문단 단위로 합치면 충돌 화면은 열에 하나꼴로 줄지만, 합친 결과를 되돌리는 단추가 있어야 한다.

## 1. 우려 · 질문
두 기기에서 같은 문단을 고치면 사람이 고르는 화면이 너무 자주 뜬다 — 자동으로 합칠 수 있나?

## 2. 판정 기준
| 기준 | 목표 | 결과 |
|---|---|---|
| 충돌 화면 비율 | 20% 아래 | 9% |
| 합치기 지연(1천 문단) | 50ms 아래 | 31ms |

## 7. 설계 반영 제안
- 합치기는 문단 단위 CRDT, 같은 문장을 둘 다 고친 때만 사람이 고른다
- 합친 뒤 「되돌리기」 단추
`
function proposal(title, request, why, what) {
  return `# ${title}\n\n## 요청\n\n${request}\n\n## Why\n\n${why}\n\n## What Changes\n\n${what}\n`
}

export function example(now) {
  const m = (min) => now - min * 60000
  const changes = []
  const docs = {}
  const push = (c, d) => { changes.push(c); if (d) docs[c.key] = d }

  const reqTrash = '> 노트를 실수로 지웠을 때 되살릴 방법이 없어요. 휴지통을 만들어 30일 동안은 되살릴 수 있게 해 주세요.\n\n- 받은 때: 2026-12-03 10:20 · 받은 곳: 채팅\n' +
    '- 첨부: [지운 노트 문의 모음.xlsx](https://drive.google.com/file/d/EXAMPLEfileId000000000000000000/view) · 첨부 폴더 https://drive.google.com/drive/folders/EXAMPLEfolderId0000000000000000 (구글 드라이브, 회사 계정만 열람)'
  push({
    key: 'notes/add-trash-bin', repo: REPO_A, repoShort: 'notes', name: 'add-trash-bin', title: '휴지통 — 지운 노트를 30일 동안 되살리기',
    stage: '검수 대기', createdAt: kstIso(m(60 * 30)), updatedAt: kstIso(m(3)), request: reqTrash,
    where: { worktree: '/Users/dev/work/notes-app-add-trash-bin', branch: 'feat/add-trash-bin', dirty: 0, dirtyAll: 0, ahead: 0 }, sources: ['worktree', 'pr'],
    pr: { number: 41, url: 'https://github.com/example-org/notes-app/pull/41', state: 'OPEN', draft: false, mergeable: 'MERGEABLE', ci: 'SUCCESS', mergedAt: null, head: HEAD_TRASH },
    docs: { proposal: true, design: true, specs: ['trash-bin'], tasks: [5, 5], record: true },
    videos: [{ id: 'demoVideo01', label: '데모' }, { id: 'explainVd02', label: '설명' }], archivedAt: null,
  }, [
    { doc: 'proposal', body: proposal('휴지통 — 지운 노트를 30일 동안 되살리기', reqTrash, '지운 노트를 되살릴 수 없어 문의가 잦다.', '- 휴지통 목록과 되살리기 단추\n- 30일 지난 것은 하루 한 번 비움') },
    { doc: 'design', body: DESIGN_TRASH }, { doc: 'spec:trash-bin', body: SPEC_TRASH }, { doc: 'tasks', body: TASKS_TRASH }, { doc: 'record', body: RECORD_TRASH },
  ])

  const reqSync = '> 비행기 안에서도 노트를 쓰고, 내리면 저절로 맞춰지면 좋겠어요.'
  push({
    key: 'notes/offline-sync', repo: REPO_A, repoShort: 'notes', name: 'offline-sync', title: '오프라인에서 쓰고 다시 연결되면 맞추기',
    stage: '구현 중', createdAt: kstIso(m(60 * 6)), updatedAt: kstIso(m(1)), request: reqSync,
    where: { worktree: '/Users/dev/work/notes-app-offline-sync', branch: 'feat/offline-sync', dirty: 3, dirtyAll: 5, ahead: 2 }, sources: ['worktree'],
    pr: null, docs: { proposal: true, design: true, specs: ['sync'], tasks: [2, 7], record: false }, videos: [], archivedAt: null,
    // (약속 v1.8) 추가 연구 — tech-spike 가 끝낸 것(record.md 「## 연구」 · research/ 보고서와 근거)
    research: { state: '조건부 가능', at: '2026-12-05 18:40', name: 'crdt-merge', report: 'research/20261205-crdt-merge.md', requests: 1 },
  }, [
    { doc: 'proposal', body: proposal('오프라인에서 쓰고 다시 연결되면 맞추기', reqSync, '연결이 끊기면 쓰던 글이 사라진다.', '- 기기 안 대기열\n- 다시 연결되면 순서대로 보냄') },
    { doc: 'design', body: '# 설계\n\n```mermaid\nflowchart LR\n  E[편집] --> Q[(기기 대기열)]\n  Q -->|연결됨| S[서버]\n  S -->|충돌| M[합치기 화면]\n```\n\n- 충돌은 **마지막 쓴 사람**이 아니라 사람이 고른다.\n' },
    { doc: 'spec:sync', body: '## ADDED Requirements\n\n### Requirement: 끊긴 동안 쓴 글은 다시 연결되면 보낸다\n\n#### Scenario: 비행기 모드\n- **WHEN** 연결 없이 노트를 고친다\n- **THEN** 다시 연결되면 서버에 같은 글이 있다\n' },
    { doc: 'research:20261205-crdt-merge.md', body: RS_REPORT },
    { doc: 'research:20261205-crdt-merge/brief.md', body: '# 갈래마다 같은 글\n\n- 우려: 두 기기에서 같은 문단을 고치면 사람이 고르는 화면이 너무 자주 뜬다\n- 질문: 문단 단위 자동 합치기(CRDT)로 충돌 화면을 줄일 수 있나\n' },
    { doc: 'research:20261205-crdt-merge/web.md', body: '# 웹 조사\n\n- Yjs · Automerge 문서 — 문단 단위 합치기 사례(2025-11)\n' },
    { doc: 'research:20261205-crdt-merge/codex.md', body: '# 반대 의견\n\n- 기기 대기열이 길면 합친 결과를 사람이 알아보기 어렵다 — 되돌리기 필요\n' },
    { doc: 'tasks', body: '## 1. 대기열\n- [x] 1.1 IndexedDB 대기열\n- [x] 1.2 보내기 재시도\n- [ ] 1.3 순서 보장\n\n## 2. 충돌\n- [ ] 2.1 합치기 화면\n- [ ] 2.2 세 갈래 비교\n- [ ] 2.3 시험\n- [ ] 2.4 영상\n' },
  ])

  push({
    key: 'notes/share-link-expiry', repo: REPO_A, repoShort: 'notes', name: 'share-link-expiry', title: '공유 링크에 만료일 두기',
    stage: '구현 중', createdAt: kstIso(m(60 * 20)), updatedAt: kstIso(m(42)), request: '> 공유 링크가 영원히 열려 있어 불안해요. 7일 · 30일 중 고르게 해 주세요.',
    where: { worktree: '/Users/dev/work/notes-app-share-link-expiry', branch: 'feat/share-link-expiry', dirty: 0, dirtyAll: 0, ahead: 0 }, sources: ['worktree', 'pr'],
    pr: { number: 44, url: 'https://github.com/example-org/notes-app/pull/44', state: 'OPEN', draft: true, mergeable: 'MERGEABLE', ci: 'PENDING', mergedAt: null, head: '44c0ffee44c0ffee44c0ffee44c0ffee44c0ffee' },
    docs: { proposal: true, design: false, specs: ['sharing'], tasks: [1, 4], record: false }, videos: [], archivedAt: null, hold: { at: kstIso(m(30)) },
  }, [{ doc: 'proposal', body: proposal('공유 링크에 만료일 두기', '> 공유 링크가 영원히 열려 있어 불안해요.', '링크가 퍼지면 막을 수 없다.', '- 만료일 고르기(7일 · 30일 · 없음)') },
    { doc: 'tasks', body: '- [x] 만료일 칸\n- [ ] 고르기 화면\n- [ ] 만료된 링크 화면\n- [ ] 시험\n' }])

  push({
    key: 'notes/search-index-rebuild', repo: REPO_A, repoShort: 'notes', name: 'search-index-rebuild', title: '찾기 색인을 밤마다 다시 만들기',
    stage: '병합 실패', createdAt: kstIso(m(60 * 50)), updatedAt: kstIso(m(15)), request: '> 찾기 결과에 지운 노트가 가끔 보여요.',
    where: { worktree: null, branch: 'feat/search-index-rebuild', dirty: null, dirtyAll: null, ahead: null }, sources: ['pr'],
    // 병합 실패 까닭 ① 충돌 — main 이 앞서 나가 PR 과 충돌(CI 는 통과)
    pr: { number: 39, url: 'https://github.com/example-org/notes-app/pull/39', state: 'OPEN', draft: false, mergeable: 'CONFLICTING', ci: 'SUCCESS', mergedAt: null, head: '39badbad39badbad39badbad39badbad39badbad' },
    docs: { proposal: true, design: true, specs: ['search'], tasks: [4, 4], record: true }, videos: [{ id: 'searchDemo3', label: '데모' }], archivedAt: null,
  }, [{ doc: 'proposal', body: proposal('찾기 색인을 밤마다 다시 만들기', '> 찾기 결과에 지운 노트가 가끔 보여요.', '색인이 어긋난다.', '- 밤 3시 다시 만들기') },
    { doc: 'design', body: '# 설계\n\n```mermaid\nsequenceDiagram\n  participant C as 예약 작업\n  participant I as 색인\n  C->>I: 새 색인 만들기\n  I-->>C: 끝\n  C->>I: 이름 바꿔 갈아 끼우기\n```\n' }])

  // 병합 실패 까닭 ② 필수 CI 실패 — 충돌은 없음(어제 바뀜 — 「오늘 바뀐 것」에 안 듦)
  push({
    key: 'notes/attachment-size-limit', repo: REPO_A, repoShort: 'notes', name: 'attachment-size-limit', title: '첨부 파일 크기 제한 알리기',
    stage: '병합 실패', createdAt: kstIso(m(60 * 30)), updatedAt: kstIso(m(60 * 26)), request: '> 큰 파일을 붙이면 아무 말 없이 실패해요.',
    where: { worktree: null, branch: 'feat/attachment-size-limit', dirty: null, dirtyAll: null, ahead: null }, sources: ['pr'],
    pr: { number: 43, url: 'https://github.com/example-org/notes-app/pull/43', state: 'OPEN', draft: false, mergeable: 'MERGEABLE', ci: 'FAILURE', mergedAt: null, head: '43f00d0043f00d0043f00d0043f00d0043f00d00' },
    docs: { proposal: true, design: false, specs: ['attachments'], tasks: [3, 3], record: true }, videos: [], archivedAt: null,
  }, [{ doc: 'proposal', body: proposal('첨부 파일 크기 제한 알리기', '> 큰 파일을 붙이면 아무 말 없이 실패해요.', '실패 까닭을 모른다.', '- 붙이기 전에 크기 확인 · 25MB 넘으면 알림') }])

  const reqGuide = '> 새로 온 사람이 첫 주에 무엇을 읽어야 하는지 한 장으로 정리해 주세요.'
  push({
    key: 'book/onboarding-guide', repo: REPO_B, repoShort: 'book', name: 'onboarding-guide', title: '첫 주 안내서 한 장',
    stage: '검수 대기', createdAt: kstIso(m(60 * 26)), updatedAt: kstIso(m(95)), request: reqGuide,
    where: { worktree: '/Users/dev/work/handbook-onboarding-guide', branch: 'docs/onboarding-guide', dirty: 1, dirtyAll: 1, ahead: 0 }, sources: ['worktree'],
    pr: null, docs: { proposal: true, design: false, specs: [], tasks: null, record: true }, videos: [{ id: 'guideVideo4', label: '설명' }], archivedAt: null,
  }, [{ doc: 'proposal', body: proposal('첫 주 안내서 한 장', reqGuide, '첫 주에 같은 질문이 반복된다.', '- 날짜별 읽을거리 표') },
    { doc: 'record', body: '# 기록\n\n| 날 | 읽을거리 |\n|---|---|\n| 1일 | 개발 환경 |\n| 2일 | 코드 둘러보기 |\n| 3일 | 첫 change |\n\n영상: https://youtu.be/guideVideo4\n' }])

  push({
    key: 'notes/export-pdf', repo: REPO_A, repoShort: 'notes', name: 'export-pdf', title: '노트를 PDF 로 내보내기',
    stage: '스펙 반영 대기', createdAt: kstIso(m(60 * 80)).slice(0, 10), updatedAt: kstIso(m(60 * 5)), request: '> 회의록을 PDF 로 보내고 싶어요.',
    where: { worktree: null, branch: 'feat/export-pdf', dirty: null, dirtyAll: null, ahead: null }, sources: ['main'],
    pr: { number: 35, url: 'https://github.com/example-org/notes-app/pull/35', state: 'MERGED', draft: false, mergeable: 'UNKNOWN', ci: 'SUCCESS', mergedAt: kstIso(m(60 * 5)) },
    docs: { proposal: true, design: true, specs: ['export'], tasks: [6, 6], record: true }, videos: [], archivedAt: null,
    videoReq: { state: '만드는 중', at: '2026-12-08 03:35', note: '' }, // (v1.10) 영상 만들기 — 만드는 중
  }, [{ doc: 'proposal', body: proposal('노트를 PDF 로 내보내기', '> 회의록을 PDF 로 보내고 싶어요.', '바깥 사람에게 보낼 방법이 없다.', '- PDF 내보내기 메뉴') }])

  push({
    key: 'notes/dark-theme-tokens', repo: REPO_A, repoShort: 'notes', name: 'dark-theme-tokens', title: '어두운 화면 색 정리',
    stage: '종료', createdAt: kstIso(m(60 * 24 * 9)).slice(0, 10), updatedAt: kstIso(m(60 * 24 * 2)), request: '> 어두운 화면에서 글씨가 잘 안 보여요.',
    where: { worktree: null, branch: null, dirty: null, dirtyAll: null, ahead: null }, sources: ['main'],
    pr: { number: 31, url: 'https://github.com/example-org/notes-app/pull/31', state: 'MERGED', draft: false, mergeable: 'UNKNOWN', ci: 'SUCCESS', mergedAt: kstIso(m(60 * 24 * 3)) },
    docs: { proposal: true, design: false, specs: ['theme'], tasks: [3, 3], record: true }, videos: [], archivedAt: kstIso(m(60 * 24 * 2)),
    action: { kind: 'accept', step: 'done', result: ARCHIVED_THEME, at: kstIso(m(60 * 24 * 2)) },
    // (약속 v1.8.1) 끝난 작업 트리는 저장소마다 최근 5개만 — 그 밖이라 정리됨(보관본 14일)
    cleanup: { state: 'pruned', text: '작업 트리 정리됨 · 보관본 14일', at: kstIso(m(60 * 24)), backup: '~/.claude/change-board/discarded/notes-dark-theme-tokens-20261205-091500', removed: ['작업 트리', '가지'], why: null },
  }, null)

  push({
    key: 'book/old-faq-cleanup', repo: REPO_B, repoShort: 'book', name: 'old-faq-cleanup', title: '옛 자주 묻는 질문 정리',
    stage: '버림', createdAt: kstIso(m(60 * 24 * 6)), updatedAt: kstIso(m(60 * 24 * 4)), request: '> 옛 질문을 지워 주세요.',
    where: { worktree: null, branch: 'docs/old-faq-cleanup', dirty: null, dirtyAll: null, ahead: null }, sources: ['pr'],
    pr: { number: 12, url: 'https://github.com/example-org/handbook/pull/12', state: 'CLOSED', draft: false, mergeable: 'UNKNOWN', ci: null, mergedAt: null, head: '12dead0012dead0012dead0012dead0012dead00' },
    docs: { proposal: true, design: false, specs: [], tasks: null, record: false }, videos: [], archivedAt: null,
    // (약속 v1.8.1) 버려서 작업 트리 · 가지 · 원격 가지를 지움(보관본 14일)
    cleanup: { state: 'removed', text: '지움 · 보관본 14일', at: kstIso(m(60 * 24 * 4)), backup: '~/.claude/change-board/discarded/book-old-faq-cleanup-20261203-101500', removed: ['작업 트리', '가지', '원격 가지'], why: null },
  }, null)

  push({
    key: 'notes/keyboard-shortcuts', repo: REPO_A, repoShort: 'notes', name: 'keyboard-shortcuts', title: '단축키 모음과 도움말 창',
    stage: '구현 중', createdAt: kstIso(m(60 * 3)), updatedAt: kstIso(m(60 * 2)), request: '> 단축키를 한눈에 보고 싶어요.',
    where: { worktree: null, branch: null, dirty: null, dirtyAll: null, ahead: null }, sources: ['main'],
    pr: null, docs: { proposal: true, design: false, specs: [], tasks: null, record: false }, videos: [], archivedAt: null,
  }, [{ doc: 'proposal', body: proposal('단축키 모음과 도움말 창', '> 단축키를 한눈에 보고 싶어요.', '단축키를 외우기 어렵다.', '- ? 를 누르면 도움말 창') }])

  // (약속 v1.3) 계획 검토 — 「스펙 · 설계를 먼저 검토하고 구현」으로 받은 새 요청. proposal 만 승인됨(spec · design 은 기다림) → (v1.5) 「spec 검토」
  const reqTags = '> 태그마다 색을 골라 목록에서 한눈에 구분하고 싶어요. 색은 여덟 가지면 충분해요.\n\n- 받은 때: 2026-12-05 19:40 · 받은 곳: 대시보드 · 하윤\n' + PLAN_LINE
  push({
    key: 'notes/tag-colors', repo: REPO_A, repoShort: 'notes', name: 'tag-colors', title: '태그에 색 고르기',
    stage: 'spec 검토', createdAt: kstIso(m(80)), updatedAt: kstIso(m(39)), request: reqTags,
    where: { worktree: '/Users/dev/work/notes-app-tag-colors', branch: 'feat/tag-colors', dirty: 4, dirtyAll: 4, ahead: 0 }, sources: ['worktree'],
    pr: null, docs: { proposal: true, design: true, specs: ['tags'], tasks: [0, 5], record: false }, videos: [], archivedAt: null,
    planReview: true, approvals: { proposal: { at: kstIso(m(39)), group: 'PO', by: '하윤' } },
  }, [
    { doc: 'proposal', body: proposal('태그에 색 고르기', reqTags, '태그가 많아지면 목록에서 구분하기 어렵다.', '- 태그마다 여덟 가지 색 중 하나\n- 목록 · 찾기 결과에 색 점') },
    { doc: 'design', body: '# 설계 — 태그 색\n\n```mermaid\nclassDiagram\n  class Tag {\n    +name: string\n    +color: TagColor\n  }\n  class TagColor {\n    <<enumeration>>\n    gray\n    red\n    orange\n    yellow\n    green\n    blue\n    purple\n    pink\n  }\n  Tag --> TagColor\n```\n\n- 색은 이름으로 저장하고 화면이 밝기에 맞는 실제 색을 고른다.\n' },
    { doc: 'spec:tags', body: '## ADDED Requirements\n\n### Requirement: 태그마다 색을 고를 수 있다\n\n#### Scenario: 색 고르기\n- **WHEN** 사용자가 태그 메뉴에서 「파랑」을 고른다\n- **THEN** 목록의 그 태그 앞에 파란 점이 보인다\n' },
    { doc: 'tasks', body: '- [ ] 태그 색 칸\n- [ ] 색 고르기 메뉴\n- [ ] 목록 색 점\n- [ ] 시험\n- [ ] 영상\n' },
    { doc: 'record', body: '## 승인\n\n- ' + kstIso(m(39)) + ' · proposal · PO · 하윤\n' },
  ])
  // (약속 v1.5) 접수 — proposal 이 아직 요청뿐(new-change.sh 의 자리 글). 계획 검토가 아님
  const reqGlossary = '> 핸드북에 나오는 낱말을 한 쪽에 모아 주세요. 처음 온 사람이 같은 걸 자꾸 물어봐요.\n\n- 받은 때: 2026-12-05 20:50 · 받은 곳: 대시보드 · 하윤'
  push({
    key: 'book/glossary', repo: REPO_B, repoShort: 'book', name: 'glossary', title: '핸드북 용어집 한 쪽',
    stage: '접수', createdAt: kstIso(m(10)), updatedAt: kstIso(m(8)), request: reqGlossary,
    where: { worktree: '/Users/dev/work/handbook-glossary', branch: 'docs/glossary', dirty: 0, dirtyAll: 0, ahead: 0 }, sources: ['worktree'],
    pr: null, docs: { proposal: true, design: false, specs: [], tasks: null, record: false }, videos: [], archivedAt: null,
  }, [{ doc: 'proposal', body: '# 핸드북 용어집 한 쪽\n\n## 요청\n\n' + reqGlossary + '\n\n## 해석한 의도\n\n(오케스트레이터가 원문을 읽고 채운다 — 원문만 둔 proposal 은 PO 가 승인할 수 없다)\n\n## Why\n\n(오케스트레이터가 채운다 — 지금 무엇이 불편하고 왜 필요한가 · 관련 기존 기능)\n\n## What Changes\n\n(오케스트레이터가 채운다 — 바꿀 것 목록 · 범위 밖 · 확인할 것)\n' }])
  // (v1.5) proposal 검토 — proposal 을 썼고 PO 의 승인 · 거절을 기다림(계획 검토가 아님 → 승인하면 곧바로 구현 중)
  const reqPrint = '> 노트를 인쇄하면 여백이 너무 넓어요. 여백을 고를 수 있으면 좋겠어요.'
  push({
    key: 'notes/print-margins', repo: REPO_A, repoShort: 'notes', name: 'print-margins', title: '인쇄 여백 고르기',
    stage: 'proposal 검토', createdAt: kstIso(m(60)), updatedAt: kstIso(m(25)), request: reqPrint,
    where: { worktree: '/Users/dev/work/notes-app-print-margins', branch: 'feat/print-margins', dirty: 0, dirtyAll: 0, ahead: 0 }, sources: ['worktree'],
    pr: null, docs: { proposal: true, design: false, specs: [], tasks: null, record: false }, videos: [], archivedAt: null,
  }, [{ doc: 'proposal', body: proposal('인쇄 여백 고르기', reqPrint, '인쇄하면 한 쪽에 들어갈 글이 두 쪽으로 넘어간다.', '- 인쇄 창에 여백 고르기(좁게 · 보통 · 넓게)\n- 고른 것은 다음 인쇄에도 그대로') }])
  // (v1.5) spec 검토 + spec 거절 — 계획 검토 change. proposal 승인 뒤 spec 을 비즈니스 그룹이 까닭을 적어 거절 → 작업자가 고치는 중
  const reqRelease = '> 판이 나올 때마다 바뀐 점을 한 쪽으로 정리해 주세요. 사용자에게 그대로 보낼 수 있게요.\n\n- 받은 때: 2026-12-05 19:10 · 받은 곳: 대시보드 · 하윤\n' + PLAN_LINE
  push({
    key: 'book/release-notes', repo: REPO_B, repoShort: 'book', name: 'release-notes', title: '판마다 바뀐 점 한 쪽',
    stage: 'spec 검토', createdAt: kstIso(m(110)), updatedAt: kstIso(m(14)), request: reqRelease,
    where: { worktree: '/Users/dev/work/handbook-release-notes', branch: 'docs/release-notes', dirty: 0, dirtyAll: 0, ahead: 0 }, sources: ['worktree'],
    pr: null, docs: { proposal: true, design: true, specs: ['release-notes'], tasks: [0, 3], record: true }, videos: [], archivedAt: null,
    planReview: true, approvals: { proposal: { at: kstIso(m(70)), group: 'PO', by: '하윤' } },
    rejections: { spec: { at: kstIso(m(15)), group: '비즈니스', by: '민서', reason: '고칠 점과 새 기능을 나눠 적는 시나리오가 빠졌어요. 사용자에게 보낼 글이라 말투도 정해 주세요.', fixedAt: null } },
  }, [
    { doc: 'proposal', body: proposal('판마다 바뀐 점 한 쪽', reqRelease, '판이 나와도 무엇이 바뀌었는지 사용자가 모른다.', '- 판마다 한 쪽: 새 기능 · 고친 점 · 알려진 문제') },
    { doc: 'design', body: '# 설계 — 바뀐 점 한 쪽\n\n- PR 제목에서 초안을 만들고 사람이 다듬는다.\n' },
    { doc: 'spec:release-notes', body: '## ADDED Requirements\n\n### Requirement: 판마다 바뀐 점 한 쪽\n\n#### Scenario: 새 판\n- **WHEN** 새 판을 낸다\n- **THEN** 바뀐 점 한 쪽이 생긴다\n' },
    { doc: 'record', body: '## 승인\n\n- ' + kstIso(m(70)) + ' · proposal · PO · 하윤\n- ' + kstIso(m(15)) + ' · spec · 거절 · 비즈니스 · 민서 · 까닭: 고칠 점과 새 기능을 나눠 적는 시나리오가 빠졌어요. 사용자에게 보낼 글이라 말투도 정해 주세요.\n' },
  ])
  // (v1.5) design 검토 — 계획 검토 change. proposal · spec 승인 뒤 아키텍트의 design 차례
  const reqTables = '> 노트 안에 표를 넣고 칸을 끌어서 넓히고 싶어요.\n\n- 받은 때: 2026-12-05 17:30 · 받은 곳: 대시보드 · 하윤\n' + PLAN_LINE
  push({
    key: 'notes/note-tables', repo: REPO_A, repoShort: 'notes', name: 'note-tables', title: '노트 안의 표',
    stage: 'design 검토', createdAt: kstIso(m(210)), updatedAt: kstIso(m(55)), request: reqTables,
    where: { worktree: '/Users/dev/work/notes-app-note-tables', branch: 'feat/note-tables', dirty: 0, dirtyAll: 0, ahead: 0 }, sources: ['worktree'],
    pr: null, docs: { proposal: true, design: true, specs: ['editor-tables'], tasks: [0, 6], record: true }, videos: [], archivedAt: null,
    planReview: true, approvals: { proposal: { at: kstIso(m(180)), group: 'PO', by: '하윤' }, spec: { at: kstIso(m(56)), group: '비즈니스', by: '민서' } },
    research: { state: '요청됨', at: '2026-12-05 20:30', name: '', report: '', requests: 1 }, // (v1.8) 막 요청함
  }, [
    { doc: 'proposal', body: proposal('노트 안의 표', reqTables, '표를 넣으려면 바깥 편집기를 써야 한다.', '- 표 넣기 · 칸 넓히기 · 줄 더하기') },
    { doc: 'design', body: '# 설계 — 노트 표\n\n```mermaid\nclassDiagram\n  class Table {\n    +rows: Row[]\n    +widths: number[]\n  }\n  class Row {\n    +cells: string[]\n  }\n  Table "1" --> "*" Row\n```\n' },
    { doc: 'spec:editor-tables', body: '## ADDED Requirements\n\n### Requirement: 노트에 표를 넣는다\n\n#### Scenario: 칸 넓히기\n- **WHEN** 칸 경계를 끈다\n- **THEN** 그 칸이 넓어진다\n' },
    { doc: 'record', body: '## 승인\n\n- ' + kstIso(m(180)) + ' · proposal · PO · 하윤\n- ' + kstIso(m(56)) + ' · spec · 비즈니스 · 민서\n' },
  ])
  // (v1.5) 버림 — proposal 거절(까닭과 함께). PR 이 없어 닫을 것은 없고 거절 줄로 버림
  push({
    key: 'notes/emoji-reactions', repo: REPO_A, repoShort: 'notes', name: 'emoji-reactions', title: '노트에 이모지 반응 달기',
    stage: '버림', createdAt: kstIso(m(60 * 5)), updatedAt: kstIso(m(60 * 3)), request: '> 노트에 좋아요 같은 이모지를 달고 싶어요.',
    where: { worktree: '/Users/dev/work/notes-app-emoji-reactions', branch: 'feat/emoji-reactions', dirty: 0, dirtyAll: 0, ahead: 0 }, sources: ['worktree'],
    pr: null, docs: { proposal: true, design: false, specs: [], tasks: null, record: true }, videos: [], archivedAt: null,
    rejections: { proposal: { at: kstIso(m(60 * 3)), group: 'PO', by: '하윤', reason: '이번 분기는 혼자 쓰는 노트에 집중해요 — 함께 쓰기 기능이 나온 뒤에 다시 봐요.', fixedAt: null } },
    // (약속 v1.8.1) 버렸지만 그 작업 트리를 쓰는 프로세스가 있어 아직 지우지 못함(작업 트리 · 가지 그대로) — (2026-12-19) 단계는 버림 · 「정리 남음」
    cleanup: { state: 'kept', text: EMOJI_KEPT, at: kstIso(m(60 * 3)), backup: null, removed: [], why: '쓰는 프로세스: node(4242, cwd)' },
  }, [{ doc: 'proposal', body: proposal('노트에 이모지 반응 달기', '> 노트에 좋아요 같은 이모지를 달고 싶어요.', '공유한 노트에 짧게 답할 길이 없다.', '- 이모지 반응 다섯 가지') }])
  // 계획 검토가 아닌 검수 대기 change 에도 승인은 적힌다(막지 않음) — 휴지통은 proposal 만 승인됨
  changes.find((c) => c.key === 'notes/add-trash-bin').approvals = { proposal: { at: kstIso(m(60 * 20)), group: 'PO', by: '하윤' } }

  // (약속 v1.2) 보류 · 사건 진행이 없는 change 는 null
  changes.forEach((c) => { if (!('hold' in c)) c.hold = null; if (!('action' in c)) c.action = null; if (!('planReview' in c)) c.planReview = false; if (!('approvals' in c)) c.approvals = {}; if (!('rejections' in c)) c.rejections = {}; if (!('deploy' in c)) c.deploy = null })
  // (약속 v1.1) changes 순서 = 단계 순 뒤 바뀐 때 늦은 것부터 — (v1.5) 주의 순서(수집기 core.ATTENTION)
  const ORDER = ['병합 실패', '검수 대기', '접수', 'proposal 검토', 'spec 검토', 'design 검토', '구현 중', '스펙 반영 대기', '종료', '버림']
  changes.sort((a, b) => ORDER.indexOf(a.stage) - ORDER.indexOf(b.stage) || Date.parse(b.updatedAt) - Date.parse(a.updatedAt))
  const snapshot = { version: 1, generatedAt: kstIso(m(1)), host: 'test-mac', changes }
  // 「받은 사건」(시각 순): 지난 Accept · 새 요청(change 만듦 → 보드에 있어 접수 대기에서 빠짐 · 모르는 저장소 · 접수 · 아직 처리 전) · 승인 · 보류 · 피드백
  const events = [
    [kstIso(m(60 * 24 * 2 + 20)), REVIEWER, 'notes/dark-theme-tokens', 'accept', 'head=9f8e7d6c5b4a39281706f5e4d3c2b1a098765432', kstIso(m(60 * 24 * 2)), ARCHIVED_THEME],
    [kstIso(m(60 * 3 + 1)), PO, 'notes/emoji-reactions', 'reject', 'doc=proposal\n이번 분기는 혼자 쓰는 노트에 집중해요 — 함께 쓰기 기능이 나온 뒤에 다시 봐요.', kstIso(m(60 * 3)), '거절 — proposal(PO) · 버림 — 닫을 PR 없음 · ' + EMOJI_KEPT],
    [kstIso(m(82)), PO, 'notes', 'propose', 'review=plan\n\n태그마다 색을 골라 목록에서 한눈에 구분하고 싶어요. 색은 여덟 가지면 충분해요.', kstIso(m(81)), 'change 만듦 — notes/tag-colors'],
    [kstIso(m(50)), PO, 'wiki', 'propose', 'review=none\n\n위키 첫 화면에 최근 바뀐 글 다섯 개를 보여 주세요.', kstIso(m(49)), '모르는 저장소'],
    [kstIso(m(40)), PO, 'notes/tag-colors', 'approve', 'doc=proposal', kstIso(m(39)), '승인 — proposal(PO)'],
    // (약속 v1.5) 순서대로 승인 · 거절(까닭) — 거절 사건은 처리 결과 「거절 — …」
    [kstIso(m(57)), REVIEWER, 'notes/note-tables', 'approve', 'doc=spec', kstIso(m(56)), '승인 — spec(비즈니스)'],
    [kstIso(m(16)), REVIEWER, 'book/release-notes', 'reject', 'doc=spec\n고칠 점과 새 기능을 나눠 적는 시나리오가 빠졌어요.\n사용자에게 보낼 글이라 말투도 정해 주세요.', kstIso(m(15)), '거절 — spec(비즈니스) · 작업자에게 되돌림'],
    [kstIso(m(31)), REVIEWER, 'notes/share-link-expiry', 'hold', '만료 정책을 법무와 먼저 맞춰요', kstIso(m(30)), '보류함'],
    [kstIso(m(21)), REVIEWER, 'notes/offline-sync', 'feedback', '충돌 화면은 세 갈래 비교 대신 두 칸이면 충분해요.\n나머지는 좋아요.', kstIso(m(20)), '피드백 받음 — record.md 에 덧붙임'],
    // (약속 v1.4) 저장소를 고르지 않은 요청(key auto) — 작업자가 change 둘로 나눠 이음(하나는 이미 보드에) · 글 없이 음성만(배분 대기)
    [kstIso(m(12)), PO, 'auto', 'propose', 'review=none\n\n공유 링크의 기한을 휴대폰에서도 고를 수 있게 해 주세요. 핸드북에도 쓰는 법을 한 쪽으로 적어 주세요.', kstIso(m(11)), 'change 만듦 — notes/share-link-expiry · book/share-link-guide'],
    [kstIso(m(6)), ARCHITECT, 'book', 'propose', 'review=plan\n\n장애가 났을 때 할 일을 한 장으로 정리해 주세요. 새벽에 연락받은 사람이 그대로 따라 할 수 있게요.\n\n첨부:\n- 지난 장애 기록.pdf https://drive.google.com/file/d/EXAMPLEupload00000000000000000/view\n- 연락망 https://example.com/oncall', kstIso(m(5)), '접수 — change 로 만드는 중'],
    [kstIso(m(3)), REVIEWER, 'auto', 'propose', 'review=none\n\n첨부:\n- kind=audio mime=audio/webm dur=47 음성 요청 2026-12-05 20-57.webm https://drive.google.com/file/d/EXAMPLEvoice000000000000000000/view', kstIso(m(2.5)), '접수 — 저장소 배분 대기'],
    [kstIso(m(0.5)), REVIEWER, 'notes', 'propose', 'review=none\n\n노트 여러 개를 골라 한 번에 다른 폴더로 옮기고 싶어요.', '', ''],
  ]
  // (약속 v1.3) 「역할」 탭 — 시트 주인이 고친다. 지어낸 계정: 하윤(PO · UI/UX) · 민서(UI/UX) · 도현(아키텍트)
  const roles = [[PO, '하윤', true, true, false], [REVIEWER, '민서', false, true, false], [ARCHITECT, '도현', false, false, true]]
  // (약속 v1.8) 「승인 요청」 · 「질문」 — 수집기 queues.ask_row · qa_row 와 같은 칸(시트 줄 순서도 같음: 답 기다림 새것 먼저 → 나머지 새것 먼저)
  const tpl = (what, why, impact, undo) => ['- 무엇을: ' + what, '- 왜: ' + why, '- 영향(어디가 바뀌나): ' + impact, '- 되돌리는 법: ' + undo].join('\n')
  const asks = [
    ['A-1205-03', kstIso(m(4)), '오케스트레이터', 'notes/add-trash-bin', '운영 SQL', '운영 DB 에 휴지통 테이블 만들기(SQL 012)',
      tpl('migrations/012_trash.sql 을 운영 DB 에 적용', 'Accept 하면 휴지통이 운영에 나가는데 테이블이 먼저 있어야 함', 'notes_trash 테이블 하나 추가(기존 테이블은 그대로)', 'DROP TABLE notes_trash'),
      '아니오', '기다림', '', '', '', '대기', '', '', 'PO'],
    ['A-1205-02', kstIso(m(25)), '오케스트레이터', '', 'push', 'handbook 저장소 main 에 push(장애 대응 한 장)',
      tpl('book 저장소 main 의 커밋 2개를 원격에 push', '장애 대응 문서를 새벽 당번이 바로 봐야 함', 'handbook 사이트가 다시 빌드됨', 'git revert 두 커밋 → push'),
      '아니오', '기다림', '', '', '', '대기', '', '', '아키텍트'],
    ['A-1205-01', kstIso(m(130)), '오케스트레이터', 'notes/offline-sync', 'push', 'offline-sync 가지를 원격에 올리기',
      tpl('feat/offline-sync 를 origin 에 push', '다른 맥에서 이어서 시험', '원격 가지 하나 추가', '원격 가지 지우기'),
      '예', '승인', kstIso(m(110)), 'PO · 하윤', '', '처리함', 'push 함 — 커밋 3개', kstIso(m(100)), 'PO'],
    ['A-1204-02', kstIso(m(60 * 20)), '오케스트레이터', '', '배포', '대시보드 새 판을 홈페이지에 배포',
      tpl('change 보드 대시보드 v1.7 빌드를 홈페이지에 올림', '누적 승인을 바로 쓰려고', '홈페이지 /factory/ 만 바뀜', '이전 빌드로 되돌려 다시 올림'),
      '예', '거절', kstIso(m(60 * 19)), '채팅', '이번 주는 배포를 멈춰요 — 월요일에 다시 물어 주세요.', '처리함', '하지 않음 — 월요일에 다시 묻기로', kstIso(m(60 * 19 - 5)), 'PO'],
    ['A-1204-01', kstIso(m(60 * 22)), '오케스트레이터', '', '지우기', '쓰지 않는 작업 트리 3개 지우기',
      tpl('병합이 끝난 작업 트리 3개를 지움', '디스크 정리', '로컬 폴더만', '가지에서 다시 만들기'),
      '아니오', '취소', '', '', '', '—', '취소: 정리 도구가 이미 지움', kstIso(m(60 * 21)), 'PO'],
  ]
  const ANSWER_SYNC = '두 기기에서 같은 노트를 고치면 **문단 단위로** 맞춰요.\n\n- 같은 문단을 둘 다 고쳤을 때만 두 칸 비교 화면을 띄워요.\n- 나머지는 저절로 합쳐요(마지막에 고친 쪽이 이기지 않아요).\n\n설계의 「충돌」 절에 그림이 있어요.'
  const qa = [
    ['Q-1205-04', kstIso(m(2)), '대시보드', '질문', '검수 대기에 있는 휴지통 change 는 Accept 하면 운영 DB 도 바꾸나요?', '휴지통 change 의 운영 반영 범위 확인', '접수', '아니오', '', '', '', '', '', '', ''],
    ['Q-1205-03', kstIso(m(15)), '채팅', '단순 작업', '보드의 「종료」 열에서 지난달 것은 정리해 주세요.', '종료 열의 11월 change 작업 트리 정리(archive 확인 뒤)', '답하는 중', '아니오', '', '', '', '', '', '', ''],
    ['Q-1205-02', kstIso(m(40)), '대시보드', '질문', '오프라인에서 쓰고 다시 연결되면 충돌은 어떻게 푸나요?', '오프라인 맞추기의 충돌 처리 방식 설명', '답함', '예', ANSWER_SYNC, kstIso(m(5)),
      '설계 https://github.com/example-org/notes-app/blob/feat/offline-sync/openspec/changes/offline-sync/design.md', '', '', '', ''],
    ['Q-1205-01', kstIso(m(60 * 3)), '대시보드', '질문', '태그 색은 몇 가지까지 고를 수 있나요?', '', '확인함', '예', '여덟 가지예요 — proposal 에 적힌 대로요.', kstIso(m(60 * 2.5)), 'proposal https://github.com/example-org/notes-app/blob/main/openspec/changes/tag-colors/proposal.md', '', kstIso(m(60 * 2)), '', ''],
    ['Q-1204-01', kstIso(m(60 * 20)), '채팅', '질문', '노트를 표로 볼 수 있나요?', '', 'change 로 옮김', '아니오', '', '', 'change notes/note-tables', '', '', 'notes/note-tables', ''],
  ]
  snapshot.asks = queueDicts(ASK_HEAD, asks)
  snapshot.qa = queueDicts(QA_HEAD, qa)
  return { snapshot, docs, events, roles, asks, qa }
}
// (v1.9) 마케팅 · 홍보 — 「종료」 change 를 상태마다 하나씩 더한 예시(기본 예시는 그대로: 어두운 화면 색 정리 = 아직 정하지 않음)
//   요청됨 · 만드는 중 · 미리 보기(걸린 승인 요청이 답 기다림) · 홈페이지 반영됨 · 안 함 · 못 함 · 반영이 멈춘 종료(줄 없음)
export function marketingExample(now) {
  const ex = example(now)
  const m = (min) => now - min * 60000
  const done = (k, mins, extra) => Object.assign({
    key: k[0], repo: k[0].startsWith('book/') ? REPO_B : REPO_A, repoShort: k[0].split('/')[0], name: k[0].split('/')[1], title: k[1], stage: '종료',
    createdAt: kstIso(m(60 * 24 * 6)).slice(0, 10), updatedAt: kstIso(m(mins)), request: '> ' + k[1],
    where: { worktree: null, branch: null, dirty: null, dirtyAll: null, ahead: null }, sources: ['main'],
    pr: { number: k[2], url: 'https://github.com/example-org/' + (k[0].startsWith('book/') ? 'handbook' : 'notes-app') + '/pull/' + k[2], state: 'MERGED', draft: false, mergeable: 'UNKNOWN', ci: 'SUCCESS', mergedAt: kstIso(m(mins + 30)) },
    docs: { proposal: true, design: false, specs: [], tasks: [2, 2], record: true }, videos: [], archivedAt: kstIso(m(mins)),
    action: { kind: 'accept', step: 'done', result: '병합됨 ' + k[3] + ' · archive openspec/changes/archive/2026-12-05-' + k[0].split('/')[1], at: kstIso(m(mins)) },
  }, extra || {})
  const add = [
    done(['notes/share-links', '노트 공유 링크 만들기', 51, '5a1b2c3'], 60 * 3),
    done(['notes/quick-search', '빠른 찾기(⌘K)', 52, '6b2c3d4'], 60 * 5, {
      deploy: { items: [{ kind: 'homepage', target: 'notes-tutorial', phase: 'post', state: 'done', note: '튜토리얼 7장' }], error: null },
      action: { kind: 'accept', step: 'done', result: '병합됨 6b2c3d4 · archive openspec/changes/archive/2026-12-05-quick-search · 반영됨 — 홈페이지 notes-tutorial', at: kstIso(m(60 * 5)) } }),
    done(['notes/image-paste', '그림 붙여 넣기', 53, '7c3d4e5'], 60 * 7),
    done(['notes/word-count', '글자 수 세기', 54, '8d4e5f6'], 60 * 26),
    done(['book/welcome-kit', '새 직원 환영 꾸러미', 21, '9e5f607'], 60 * 30),
    done(['book/search-index', '안내서 찾기 색인', 22, 'af60718'], 60 * 32),
    done(['notes/sync-retry', '동기화 다시 시도', 55, 'b071829'], 60 * 4, {
      deploy: { items: [{ kind: 'sql', target: 'migrations/013_retry.sql', phase: 'pre', state: 'done', note: '적용 · 확인 끝' }, { kind: 'homepage', target: 'notes-tutorial', phase: 'post', state: 'fail', note: '홈페이지 충돌' }], error: null },
      action: { kind: 'accept', step: 'stopped', result: '병합 실패 — 홈페이지 충돌(notes-tutorial) · 코드는 병합됨 b071829', at: kstIso(m(60 * 4)) } }),
  ]
  ex.snapshot.changes.push(...add)
  const mk = (id, mins, key, title, items, auto, status, answer, ansMins, related, ask) => [id, kstIso(m(mins)), '대시보드', '마케팅',
    status === '안 함' ? '홍보 안 함 · ' + key + ' — ' + title + (answer ? '\n- 까닭: ' + answer : '')
      : ['홍보 · ' + key + ' — ' + title, '- 할 것: ' + items, '- 홈페이지: ' + (auto ? '다 되면 홈페이지에 바로 올림' : '올리기 전에 미리 보기로 승인 요청')].join('\n'),
    '', status, status === '답함' || status === '확인함' ? '예' : '아니오', answer || '', ansMins == null ? '' : kstIso(m(ansMins)), related || ('change ' + key), '', '', key, ask || '']
  ex.qa.unshift(
    mk('Q-1205-09', 60 * 2.5, 'notes/share-links', '노트 공유 링크 만들기', '블로그 글(한 · 영) · 메인 페이지 최근 소식 카드', true, '접수'),
    mk('Q-1205-08', 60 * 4.5, 'notes/quick-search', '빠른 찾기(⌘K)', '블로그 글(한 · 영) · 쇼츠 영상(세로)', true, '답하는 중'),
    mk('Q-1205-07', 60 * 6.5, 'notes/image-paste', '그림 붙여 넣기', '블로그 글(한 · 영) · 메인 페이지 최근 소식 카드', false, '답하는 중', '', null, '', 'A-1205-09'),
  )
  ex.qa.push(
    mk('Q-1205-06', 60 * 25, 'notes/word-count', '글자 수 세기', '블로그 글(한 · 영) · 메인 페이지 최근 소식 카드', true, '답함',
      '블로그 글(한 · 영)과 메인 페이지 카드를 올렸어요.\n\n- 블로그: 「글자 수를 세어 드려요」\n- 메인 카드: 최근 소식 첫 칸', 60 * 20,
      'change notes/word-count · 블로그 https://www.example.com/blog/word-count · 메인 https://www.example.com/'),
    mk('Q-1205-05', 60 * 29, 'book/welcome-kit', '새 직원 환영 꾸러미', '', true, '안 함', '사내 문서라 밖에 알릴 것이 없어요', 60 * 29),
    mk('Q-1204-09', 60 * 31, 'book/search-index', '안내서 찾기 색인', '쇼츠 영상(세로)', true, '못 함', '쇼츠 녹화 도구가 멈췄어요 — 다시 요청해 주세요.', 60 * 28),
  )
  ex.asks.unshift(['A-1205-09', kstIso(m(60 * 6)), '오케스트레이터', 'notes/image-paste', 'push', '홍보 미리 보기 — 「그림 붙여 넣기」 블로그 · 메인 카드를 올릴까요',
    ['- 무엇을: 블로그 글(한 · 영) · 메인 페이지 카드', '- 왜: 홍보 요청(Q-1205-07)', '- 영향(어디가 바뀌나): 홈페이지 블로그 · 메인', '- 되돌리는 법: 홈페이지 커밋 되돌리기',
      '', '미리 보기: https://preview.example.com/blog/image-paste'].join('\n'),
    '아니오', '기다림', '', '', '', '대기', '', '', 'PO'])
  ex.snapshot.asks = queueDicts(ASK_HEAD, ex.asks)
  ex.snapshot.qa = queueDicts(QA_HEAD, ex.qa)
  return ex
}
// (v1.14) 조사 — 조사 에이전트가 찾은 것(지어낸 제품 · 지어낸 주소). 수집기 scout 행과 같은 칸 · 같은 줄 순서:
//   보고 있음 → 새로 → 추가 조사 중 → 채택 → change 만듦 → 버림(각각 새것 먼저)
export const SCOUT_HEAD = ['번호', '찾은 때', '갈래', '제목', '요약', '쓸모', '관련 기능', '출처', '상태', '보고', '보고한 때', 'change', '처리', '같은 이슈'] // (v1.15 끝 칸)
export function scoutExample(now) {
  const ex = example(now)
  const m = (min) => now - min * 60000
  const t16 = (min) => kstIso(m(min)).slice(0, 16).replace('T', ' ')
  const REPORT = ['## 무엇인가', '', '두 기기에서 같은 문단을 고쳤을 때 **문단 단위로 합치고**, 겹친 문단만 두 칸으로 보여 주는 방식이에요.', '',
    '## 다른 제품은 어떻게 하나', '', '| 제품 | 방식 | 충돌 화면 |', '|---|---|---|', '| 메모나무 | 문단 단위 합치기 | 두 칸 |', '| 흐름노트 | 마지막에 쓴 쪽이 이김 | 없음 |', '',
    '## 우리 제품에 넣는다면', '', '- **결함 해결**: 오프라인 맞추기에서 세 갈래 비교 화면이 헷갈린다는 피드백(재작업 3회)을 줄여요.', '- 크기: 화면 하나 · 서버 규칙 하나(작음)', '',
    '## 위험', '', '- 표 · 그림이 든 문단은 합치기가 어려워요.', '', '## 출처', '', '- 메모나무 도움말 https://example.com/memonamu/sync', '- 흐름노트 블로그 https://example.com/flownote/blog/conflicts'].join('\n')
  const REQ_REPORT = ['## 무엇을 받았나', '', '회의 녹음 한 개(23분)와 링크 하나 — 「녹음만 넣으면 할 일과 담당자가 정리되는 흐름을 고객에게 보여 줄 수 있나」.', '',
    '## 우리 제품 라인업과의 관계', '', '- **노트 앱**: 회의 노트(meeting-notes)가 받아쓰기 · 요약을 이미 해요.', '- **안내서**: 할 일 보드는 없어요 — 노트 앱의 할 일 목록으로 대신해요.', '',
    '## 추가 개발 없이 데모로 보일 수 있는가', '', '**네 — 대부분.** 녹음 올리기 → 받아쓰기 → 요약 → 할 일 목록까지 지금 기능으로 이어져요. 담당자 자동 배정만 손으로 해요.', '',
    '## 개발이 필요하면 무엇을', '', '| 할 일 | 크기 |', '|---|---|', '| 요약에서 담당자 · 기한 뽑기 | 작음 |', '| 팀 보드로 보내기 | 중간 |', '',
    '## 출처', '', '- 입력 파일 · meeting.m4a', '- 보낸 링크 https://example.com/demo/meeting-flow'].join('\n')
  const scout = [
    ['R-1205-04', kstIso(m(60)), '요청', '회의 녹음으로 바로 데모 만들기 — 보낸 녹음 조사', '보낸 회의 녹음 하나로 「녹음 → 할 일」 흐름을 보여 줄 수 있는지 봤어요.\n받아쓰기 · 요약 · 할 일 목록은 지금 기능으로 이어져요.\n담당자 배정만 손으로 해요.',
      '새 기능 — 회의 녹음에서 할 일 · 담당자를 뽑는 흐름', 'meeting-notes · chat-artifacts', '입력 파일 · meeting.m4a\n보낸 링크 https://example.com/demo/meeting-flow',
      '보고 있음', REQ_REPORT, kstIso(m(10)), '', '조사 요청 · ' + t16(60) + ' · 민서\n보고 씀 · ' + t16(10)],
    ['R-1205-03', kstIso(m(60 * 5)), '재작업 해법', '다른 노트 앱은 충돌 화면을 어떻게 줄이나', '오프라인에서 고친 노트를 맞출 때 다른 앱들은 문단 단위로 합치고 겹친 문단만 보여 줘요.\n세 갈래 비교 화면을 쓰는 곳은 거의 없어요.\n두 칸 비교가 흔한 방식이에요.',
      '결함 해결 — 충돌 화면 피드백이 세 번 되돌아온 오프라인 맞추기의 근거', 'offline-sync · note-editor', '메모나무 도움말 — 동기화 https://example.com/memonamu/sync\n흐름노트 블로그 · 충돌 줄이기 https://example.com/flownote/blog/conflicts',
      '보고 있음', REPORT, kstIso(m(30)), '', '추가 조사 요청 · ' + t16(60 * 4) + ' · 하윤 · 다른 앱의 두 칸 화면도\n보고 씀 · ' + t16(30)],
    ['R-1205-02', kstIso(m(60 * 2)), '신제품', '회의록을 바로 할 일로 바꿔 주는 에이전트 「모아봇」', '회의 녹음을 받아 할 일 · 담당자 · 기한을 뽑아 팀 보드에 올려요.\n출시 일주일 만에 커뮤니티에서 많이 언급됐어요.\n무료판은 한 달 10회까지예요.',
      '새 기능 — 회의 기록에서 change 요청 초안을 만드는 흐름의 참고', 'meeting-notes', '모아봇 소개 https://example.com/moabot\n커뮤니티 글 https://example.com/forum/moabot-launch', '새로', '', '', '', ''],
    ['R-1205-01', kstIso(m(60 * 2 + 5)), '기술', '에이전트 도구 규약 새 판 — 도구 결과를 조각으로 흘려 보내기', '도구가 긴 결과를 끝날 때까지 기다리지 않고 조각으로 보낼 수 있게 됐어요.\n클라이언트 두 곳이 이미 따랐어요.',
      '개선 — 긴 내보내기 작업의 진행 표시', 'export · agent-tools', '규약 변경 기록 https://example.com/spec/changelog', '새로', '', '', '', ''],
    ['R-1204-04', kstIso(m(60 * 20)), 'UI/UX', '휴대폰 아래쪽 탭 막대로 칸 바꾸기', '한 손으로 칸을 바꾸기 쉬운 아래쪽 탭 막대가 다시 늘고 있어요.\n위쪽 알약 메뉴보다 누르는 거리가 짧아요.',
      '개선 — 휴대폰에서 노트 · 폴더 · 찾기 사이를 오가기', 'mobile-nav', '디자인 글 https://example.com/design/bottom-tabs', '추가 조사 중', '', '', '', '추가 조사 요청 · ' + t16(60) + ' · 민서'],
    ['R-1204-03', kstIso(m(60 * 22)), 'UI/UX', '빈 화면에 첫 할 일 세 가지 보여 주기', '새로 가입한 사람에게 빈 목록 대신 바로 해 볼 일 세 가지를 보여 주는 앱이 많아요.',
      '개선 — 첫 노트를 만들기까지 걸리는 시간 줄이기', 'onboarding', '사례 모음 https://example.com/patterns/empty-states', '채택', '', '', '', '채택 · ' + t16(60 * 3) + ' · 하윤 · 데모 · 예제 · 휴대폰 화면으로'],
    ['R-1203-02', kstIso(m(60 * 48)), '재작업 해법', '오프라인 맞추기 — 문단 단위 합치기', '여러 앱이 문단 단위로 합쳐요.',
      '결함 해결 — 충돌 화면 재작업', 'offline-sync', '정리 글 https://example.com/sync/paragraph-merge', 'change 만듦', '', '', 'notes/offline-sync',
      '채택 · ' + t16(60 * 40) + ' · 하윤 · 새 기능\nchange 만듦 · ' + t16(60 * 39) + ' · notes/offline-sync'],
    ['R-1203-01', kstIso(m(60 * 50)), '뉴스', '노트 앱 시장 정리 기사', '큰 노트 앱 두 곳이 합쳐진다는 소식이에요.',
      '새 기능 — (없음)', '', '기사 https://example.com/news/merger', '버림', '', '', '', '버림 · ' + t16(60 * 45) + ' · 하윤 · 까닭: 가치가 낮음 — 이미 지난 소식'],
  ]
  ex.scout = scout
  ex.snapshot.scout = queueDicts(SCOUT_HEAD, scout)
  return ex
}

// (v1.13) 통계 보기 — 수집기 people 이 만드는 모양 그대로(스냅숏 stats · reviewers, 시트 「통계」 · 「검수자 평가」 · 「변경」 끝의 유형 · 요청자 · 재작업).
// marketingExample 의 change 에 유형 · 요청자 · 재작업을 붙이고, 보드에서 빠진 지난 change 여섯 개를 더한다(주별 재작업률에 여러 주가 보이게).
export const STATS_HEAD = ['key', '저장소', '제목', '단계', '유형', '유형 출처', '요청자', '받은 곳', '만든 때', '처음 결과', '끝난 때', '재작업', '사람', '영상', '고치는 change',
  '같은 이슈'] // (v1.15 끝 칸)
export const REVIEWER_HEAD = ['검수자', '역할', '승인', '놓침', '잡아냄', '지켜보는 중', '유지율', '잡아낸 비율', '점수(하한)', '마지막 검수']
export function statsExample(now) {
  const ex = marketingExample(now)
  const d = (days, h = 0) => kstIso(now - days * 86400000 + h * 3600000)
  const T = { '결함 수정': 1, '기능 추가': 1, '개선': 1, '운영': 1, '문서 · 영상': 1, '조사': 1 }
  // key → [유형, 요청자, 재작업 회차들[[며칠 전, 갈래, 누가, 후속 key]], 영상[지금, 이전, 요청, 마케팅, 제작 파일]]
  const plan = {
    'notes/add-trash-bin': ['기능 추가', '채팅', [[1, '검수 중', ['하윤']]], [2, 1, '', '', '모름']],
    'notes/offline-sync': ['기능 추가', '하윤', [], [0, 0, '', '', '모름']],
    'notes/share-link-expiry': ['개선', '하윤', [], [0, 0, '', '', '모름']],
    'notes/search-index-rebuild': ['운영', '채팅', [], [0, 0, '', '', '모름']],
    'notes/attachment-size-limit': ['결함 수정', '민서', [[0.5, '검수 중', ['민서']], [0.2, '검수 중', []]], [1, 0, '', '', '지움']],
    'book/onboarding-guide': ['문서 · 영상', '하윤', [], [0, 0, '', '', '모름']],
    'notes/export-pdf': ['기능 추가', '채팅', [], [0, 0, '못 만듦', '', '모름']],
    'notes/dark-theme-tokens': ['개선', '하윤', [], [2, 0, '', '', '남김']],
    'book/old-faq-cleanup': ['문서 · 영상', '채팅', [], [0, 0, '', '', '모름']],
    'notes/keyboard-shortcuts': ['기능 추가', '하윤', [], [0, 0, '', '', '모름']],
    'notes/tag-colors': ['기능 추가', '하윤', [], [0, 0, '', '', '모름']],
    'book/glossary': ['문서 · 영상', '하윤', [], [0, 0, '', '', '모름']],
    'notes/print-margins': ['개선', '채팅', [], [0, 0, '', '', '모름']],
    'book/release-notes': ['문서 · 영상', '하윤', [], [0, 0, '', '', '모름']],
    'notes/note-tables': ['기능 추가', '하윤', [], [0, 0, '', '', '모름']],
    'notes/emoji-reactions': ['기능 추가', '민서', [], [0, 0, '', '', '모름']],
    'notes/share-links': ['기능 추가', '하윤', [], [2, 0, '', '요청됨', '남김']],
    'notes/quick-search': ['기능 추가', '채팅', [[3, 'Accept 뒤', ['민서']]], [2, 2, '', '만드는 중', '남김']],
    'notes/image-paste': ['개선', '하윤', [], [2, 0, '', '만드는 중', '남김']],
    'notes/word-count': ['개선', '채팅', [], [2, 0, '', '홈페이지 반영됨', '남김']],
    'book/welcome-kit': ['문서 · 영상', '하윤', [], [0, 0, '', '안 함', '모름']],
    'book/search-index': ['결함 수정', '민서', [[2, '후속 change', ['민서'], 'book/search-typo']], [2, 0, '', '못 함', '지움']],
    'notes/sync-retry': ['결함 수정', '채팅', [], [2, 0, '', '', '지움']],
  }
  const past = [ // 보드에서 빠진 지난 change(30일 넘게 끝난 것 — ledger 에만)
    ['notes/login-timeout', '로그인이 자꾸 풀림', '결함 수정', '민서', 40, [[38, '검수 중', ['하윤']]], [2, 0, '', '', '지움']],
    ['notes/csv-import', 'CSV 로 노트 가져오기', '기능 추가', '하윤', 36, [], [2, 1, '', '홈페이지 반영됨', '남김']],
    ['notes/font-size', '글자 크기 고르기', '개선', '채팅', 33, [[29, 'Accept 뒤', ['민서']]], [2, 0, '', '', '지움']],
    ['book/vacation-policy', '휴가 규정 한 쪽', '문서 · 영상', '하윤', 26, [], [0, 0, '', '', '모름']],
    ['notes/crash-on-paste', '붙여 넣으면 멈춤', '결함 수정', '채팅', 19, [[17, '검수 중', ['하윤', '민서']], [16, '검수 중', []]], [2, 0, '', '', '지움']],
    ['notes/backup-check', '밤마다 백업 확인', '운영', '하윤', 12, [], [0, 0, '', '', '모름']],
  ]
  const stats = []
  const acts = (c, req, created, rounds, ended) => {
    const a = [['등록', req, '요청', created]]
    if (c.approvals && c.approvals.proposal) a.push(['PO', c.approvals.proposal.by, 'proposal 승인', c.approvals.proposal.at])
    if (c.approvals && c.approvals.spec) a.push(['비즈니스', c.approvals.spec.by, 'spec 승인', c.approvals.spec.at])
    if (c.approvals && c.approvals.design) a.push(['아키텍트', c.approvals.design.by, 'design 승인', c.approvals.design.at])
    if (ended) a.push(['PO', '하윤', 'Accept', ended])
    for (const r of rounds) for (const by of r[2]) a.push(['피드백', by, '이슈', d(r[0])])
    return a.map((x) => x.join(' · ')).join('\n')
  }
  const rtext = (rounds) => rounds.map((r) => [d(r[0]), r[1], r[2].join(' / ') || '기록 없음'].concat(r[3] ? [r[3]] : []).join(' · ')).join('\n')
  const vtext = (v) => [v[0] + '편', '이전 ' + v[1], '요청 ' + (v[2] || '없음'), '마케팅 ' + (v[3] || '안 정함'), '제작 파일 ' + v[4]].join(' · ')
  for (const c of ex.snapshot.changes) {
    const p = plan[c.key]
    if (!p || !T[p[0]]) continue
    c.type = p[0]; c.requester = p[1]; c.rework = p[2].length
    const result = ['검수 대기', '병합 실패', '스펙 반영 대기', '종료'].includes(c.stage) ? (c.archivedAt || c.updatedAt) : ''
    const ended = c.stage === '종료' ? (c.archivedAt || c.updatedAt) : ''
    const v = p[3]
    stats.push({ key: c.key, repo: c.repo, repoShort: c.repoShort, title: c.title, stage: c.stage, type: p[0], typeFrom: 'proposal', requester: p[1], via: p[1] === '채팅' ? '채팅' : '대시보드',
      createdAt: c.createdAt, firstResultAt: result && p[2].length ? d(Math.max(...p[2].map((r) => r[0])) + 0.5) : result, endedAt: ended,
      rounds: rtext(p[2]), acts: acts(c, p[1], c.createdAt, p[2], ended), video: vtext(v), follows: '' })
  }
  for (const [key, title, type, req, age, rounds, v] of past) {
    const res = d(age - 2), end = d(age - 1.5)
    stats.push({ key, repo: key.startsWith('book/') ? REPO_B : REPO_A, repoShort: key.split('/')[0], title, stage: '종료', type, typeFrom: 'types.json', requester: req, via: req === '채팅' ? '채팅' : '대시보드',
      createdAt: d(age), firstResultAt: res, endedAt: end, rounds: rtext(rounds), acts: acts({}, req, d(age), rounds, end), video: vtext(v), follows: '' })
  }
  ex.stats = stats
  ex.reviewers = [
    ['하윤', 'PO', 14, 2, 3, 6, 0.8571, 0.6, 0.6006, d(0.1)],
    ['민서', '비즈니스', 6, 1, 2, 3, 0.8333, 0.6667, 0.4365, d(0.6)],
    ['도현', '아키텍트', 3, 0, 1, 2, 1, 1, 0.4385, d(1)],
    ['하윤', '비즈니스', 2, 0, 0, 2, 1, '', 0.3424, d(2)],
    ['채팅', 'PO', 5, 1, 0, 1, 0.8, 0, 0.3755, d(3)],
    ['알 수 없음', 'PO', 4, 1, 0, 0, '', '', '', d(20)],
  ]
  ex.snapshot.stats = stats.map((e) => Object.assign({}, e, { rounds: e.rounds ? e.rounds.split('\n').map((l) => { const q = l.split(' · '); return { at: q[0], kind: q[1], by: q[2] === '기록 없음' ? [] : q[2].split(' / '), ref: q[3] || null } }) : [],
    acts: e.acts.split('\n').map((l) => { const q = l.split(' · '); return { role: q[0], name: q[1], act: q[2], at: q[3] } }) }))
  ex.snapshot.reviewers = ex.reviewers.map((r) => ({ name: r[0], role: r[1], approvals: r[2], escaped: r[3], caught: r[4], watching: r[5], held: r[6] === '' ? null : r[6],
    catchRate: r[7] === '' ? null : r[7], score: r[8] === '' ? null : r[8], last: r[9], unknown: r[0] === '알 수 없음' }))
  return ex
}
// (v1.21) 처리 현황 — statsExample 에 최근 6주 change 스물두 개(두 저장소 · 여섯 유형 + 유형 없음 · 재검수 · 버림 · 홍보 게시 / 안 함 · 보드 전 기간)를 더하고,
//   그 장부(ledger 항목 · 단계 기록 · 질문 큐 마케팅 · 받은 사건 시작)를 수집기 throughput.py 로 센 것을 그대로 싣는다(스냅숏 throughput · 시트 「처리 현황」).
//   보드 시작 = 기준일 11일 전 09:30 · 단계 기록 시작 = 8일 전 12:00(그 전 기간은 「일부」 · 「기록 없음」 · 재검수 「—」).
export const TP_HEAD_EX = ['구분', '기간', '시작', '끝', '기록', '구현 끝', '재검수', '검수', '버림', '홍보 게시', '홍보 안 함', '기능 추가', '개선', '결함 수정', '운영', '문서 · 영상',
  '조사', '유형 없음', '사건']
export function throughputExample(now) {
  const ex = statsExample(now)
  const day0 = Date.UTC(...(() => { const k = new Date(now + KST); return [k.getUTCFullYear(), k.getUTCMonth(), k.getUTCDate()] })()) - KST // 기준일 0시(한국 시각)
  const t = (dago, hh, mm = 0) => day0 - dago * 86400000 + (hh * 60 + mm) * 60000
  // [key, 제목, 유형, 단계, 처음 결과, Accept(또는 버림), 다시 한 검수 요청들]
  const plan = [
    ['notes/tp-folder-colors', '폴더 색 고르기', '기능 추가', '종료', t(0, 9, 10), t(0, 15, 20), [t(0, 11, 5)]],
    ['notes/tp-share-expiry-fix', '공유 링크 만료 오류', '결함 수정', '종료', t(0, 10), t(0, 13), []],
    ['notes/tp-print-preview', '인쇄 미리 보기', '개선', '검수 대기', t(0, 16, 30), null, []],
    ['book/tp-faq-refresh', '자주 묻는 질문 고침', '문서 · 영상', '종료', t(1, 10), t(1, 18), []],
    ['notes/tp-sync-crash', '동기화 중 멈춤', '결함 수정', '종료', t(1, 9), t(1, 17), [t(1, 13)]],
    ['notes/tp-tag-search', '태그로 찾기', '기능 추가', '종료', t(2, 11), t(1, 10), []],
    ['notes/tp-backup-alert', '백업 실패 알림', '운영', '종료', t(2, 14), t(2, 16), []],
    ['notes/tp-untyped', '유형을 아직 안 정한 정리', '', '종료', t(2, 9), t(2, 10), []],
    ['notes/tp-emoji-picker', '이모지 고르기', '기능 추가', '버림', t(3, 10), t(3, 15), []],
    ['notes/tp-scroll-jump', '스크롤 튐', '결함 수정', '종료', t(3, 9, 30), t(3, 12), []],
    ['book/tp-onboarding-video', '첫 사용 영상', '문서 · 영상', '종료', t(4, 10), t(4, 11), []],
    ['notes/tp-dark-contrast', '어두운 화면 대비', '개선', '종료', t(4, 13), t(4, 18), [t(4, 15), t(4, 16, 30)]],
    ['notes/tp-sort-options', '정렬 고르기', '기능 추가', '종료', t(5, 10), t(5, 14), []],
    ['notes/tp-offline-banner', '오프라인 알림 띠', '개선', '종료', t(6, 9), t(6, 11), []],
    ['notes/tp-research-crdt', 'CRDT 병합 조사', '조사', '종료', t(6, 14), t(6, 20), []],
    ['notes/tp-login-loop', '로그인 반복', '결함 수정', '종료', t(8, 13), t(8, 17), [t(8, 15)]],
    ['notes/tp-attach-preview', '첨부 미리 보기', '기능 추가', '종료', t(9, 11), t(9, 16), []],
    ['book/tp-glossary-terms', '용어집 더하기', '문서 · 영상', '종료', t(10, 10), t(10, 12), []],
    ['notes/tp-keyboard-nav', '키보드로 옮기기', '개선', '종료', t(11, 10), t(11, 17), []],
    ['notes/tp-old-import', 'CSV 가져오기 고침', '결함 수정', '종료', t(13, 10), t(13, 11), []],
    ['notes/tp-old-theme', '테마 정리', '개선', '종료', t(25, 10), t(24, 10), []],
    ['notes/tp-old-export', '내보내기 고침', '결함 수정', '종료', t(40, 10), t(39, 10), []],
  ]
  const board = t(11, 9, 30), hist0 = t(8, 12)
  const hist = { version: 1, changes: { 'notes/tp-hist-start': { log: [[kstIso(hist0), '구현 중', '']] } } }
  for (const [key, title, type, stage, first, end, rr] of plan) {
    const before = end && end < board
    const acts = [{ role: '등록', name: '하윤', act: '요청', at: kstIso(first - 86400000) }]
    if (end && stage === '종료') acts.push({ role: 'PO', name: before ? '알 수 없음' : '하윤', act: 'Accept', at: kstIso(end) })
    if (end && stage === '버림') acts.push({ role: 'PO', name: '하윤', act: '버림', at: kstIso(end) })
    const e = { key, repo: key.startsWith('book/') ? REPO_B : REPO_A, repoShort: key.split('/')[0], title, stage, type: type || null, typeFrom: type ? 'proposal' : '',
      requester: key.startsWith('book/') ? '민서' : '하윤', via: '대시보드', createdAt: kstIso(first - 86400000), firstResultAt: kstIso(first), endedAt: end ? kstIso(end) : '',
      rounds: [], acts, video: { now: 0, old: 0, req: null, marketing: null, files: null }, follows: null }
    ex.snapshot.stats.push(e)
    ex.stats.push(Object.assign({}, e, { rounds: '', acts: acts.map((a) => [a.role, a.name, a.act, a.at].join(' · ')).join('\n'), video: '0편 · 이전 0 · 요청 없음 · 마케팅 안 정함 · 제작 파일 모름', follows: '' }))
    if (rr.length) hist.changes[key] = { log: [[kstIso(first + 60000), '검수 대기', kstIso(first)]].concat(rr.map((x) => [kstIso(x + 60000), '검수 대기', kstIso(x)])) }
  }
  const mk = (key, status, at, ans) => ({ class: '마케팅', change: key, status, at: kstIso(at), answeredAt: ans ? kstIso(ans) : null })
  const qa = { items: {
    Q1: mk('notes/tp-folder-colors', '답함', t(0, 16), t(0, 19)), Q2: mk('notes/tp-share-expiry-fix', '안 함', t(0, 13, 30), t(0, 13, 30)),
    Q3: mk('book/tp-faq-refresh', '확인함', t(1, 18, 30), t(1, 20)), Q4: mk('notes/tp-sync-crash', '안 함', t(1, 17, 30), t(1, 17, 30)),
    Q5: mk('notes/tp-tag-search', '접수', t(1, 11), null), Q6: mk('notes/tp-dark-contrast', '답함', t(4, 19), t(3, 10)) } }
  const out = JSON.parse(execFileSync('python3', [new URL('./tp-example.py', import.meta.url).pathname], {
    input: JSON.stringify({ entries: ex.snapshot.stats, hist, qa, evs: [{ kind: 'accept', sentAt: kstIso(board) }], now: now / 1000 }), maxBuffer: 1 << 24 }).toString())
  ex.throughput = out
  ex.snapshot.throughput = out.throughput
  return ex
}
// (v1.15) 같은 이슈 — statsExample 에 묶음 하나(사슬 crash-on-paste ← attachment-size-limit ← sync-retry) · 관련 하나 · 난제 조사 항목 하나를 더한다.
//   수집기 issues.issue_text · people.rounds_text 가 쓰는 꼴 그대로(뿌리에 후속 change 둘, 가운데 change 에 「→ 뿌리」 줄 하나).
export const ISSUE_ROOT = 'notes/crash-on-paste'
export function issuesExample(now) {
  const ex = statsExample(now)
  const d = (days) => kstIso(now - days * 86400000)
  const by = Object.fromEntries(ex.stats.map((e) => [e.key, e]))
  const R = ISSUE_ROOT, M1 = 'notes/attachment-size-limit', M2 = 'notes/sync-retry'
  const W1 = '큰 첨부를 붙여 넣으면 또 멈춤 — 고친 것이 안 됨', W2 = '맞추기 다시 시도 요청을 고쳐 다시 냄'
  const add = (k, line) => { by[k].rounds = [by[k].rounds, line].filter(Boolean).join('\n') }
  add(R, [d(5), '후속 change', '민서', M1, '같은 문제 다시', '까닭: ' + W1].join(' · '))
  add(R, [d(2), '후속 change', '채팅', M2, '같은 요청 다시', '거쳐 ' + M1, '까닭: ' + W2].join(' · '))
  add(M1, [d(2), '후속 change', '채팅', M2, '같은 요청 다시', '→ 뿌리 ' + R, '까닭: ' + W2].join(' · '))
  by[R].same = '뿌리 · 뒤에 온 change 2 · 묶음 재작업 6 · 난제: 끝나지 않은 change 있음 / 묶음 재작업 6회'
  by[M1].follows = R
  by[M1].createdAt = d(5) // (뒤에 온 change 는 뿌리보다 늦게 — 후속 change 회차의 때와 같게)
  by[M2].createdAt = d(2)
  by[M1].same = [R, '같은 문제 다시', '까닭: ' + W1].join(' · ')
  by[M2].follows = M1
  by[M2].same = [R, '같은 요청 다시', '거쳐 ' + M1, '까닭: ' + W2].join(' · ')
  by['notes/print-margins'].same = '관련 · notes/export-pdf · 까닭: 같은 인쇄 화면의 새 요구'
  // 둘째 묶음 — 뿌리도 보드에 있는 것(자세히 보기 「같은 이슈로 다시 온 요청 N」)
  const R2 = 'notes/quick-search', M3 = 'notes/word-count', W3 = '찾기 결과에 글자 수를 다시 요청'
  add(R2, [d(1), '후속 change', '채팅', M3, '같은 요청 다시', '까닭: ' + W3].join(' · '))
  by[R2].same = '뿌리 · 뒤에 온 change 1 · 묶음 재작업 2 · 난제: 묶음 재작업 2회'
  by[M3].follows = R2
  by[M3].createdAt = d(1)
  by[M3].same = [R2, '같은 요청 다시', '까닭: ' + W3].join(' · ')
  ex.snapshot.stats = ex.stats.map((e) => Object.assign({}, e)) // (미리 보기 — 칸 글 그대로도 읽는다)
  const sc = scoutExample(now)
  const m = (min) => now - min * 60000
  const t16 = (min) => kstIso(m(min)).slice(0, 16).replace('T', ' ')
  ex.scout = [['R-1205-05', kstIso(m(40)), '재작업 해법', '난제 해법 — 큰 첨부 붙여 넣기 멈춤', '같은 이슈가 두 번 다시 온 묶음의 해법을 찾았어요.\n다른 편집기는 큰 첨부를 나눠 올리고 미리 보기만 먼저 그려요.',
    '결함 해결 — 붙여 넣기 멈춤이 되풀이됨', 'note-editor', '편집기 도움말 https://example.com/editor/paste\nGemini 보고 출처 https://example.com/research/chunked-upload', '보고 있음',
    '## 다른 제품은 어떻게 하나\n\n| 제품 | 방식 |\n|---|---|\n| 메모나무 | 나눠 올리기 |', kstIso(m(35)), '',
    '찾음 · ' + t16(40) + ' · 조사 에이전트(난제 · 같은 이슈 ' + R + ')\n보고 · ' + t16(35) + ' · Gemini Deep Research(난제)', R]].concat(sc.scout)
  ex.snapshot.scout = queueDicts(SCOUT_HEAD, ex.scout)
  return ex
}
// (v1.16) 아키텍처 점검 — 조사 에이전트가 규칙 파일 대비로 찾은 위반(지어낸 저장소 notes · 지어낸 주소). 「조사」 탭 끝에 「심각도」 · 「위반」 칸.
// 같은 이슈 예(issuesExample — 통계 · 약속 1.15)에 아키텍처 줄 다섯(주간 요약 · 높음 · 중간 · 낮음 · change 만듦)을 수집기 줄 순서대로 끼운다.
export const SCOUT_HEAD_V16 = SCOUT_HEAD.concat(['심각도', '위반'])
export const ARCH_REPORT_PATH = '~/workspace/reports/arch-weekly/notes-2026-12-05.md'
export function archExample(now) {
  const ex = issuesExample(now)
  const m = (min) => now - min * 60000
  const t16 = (min) => kstIso(m(min)).slice(0, 16).replace('T', ' ')
  const C = 'https://example.com/notes/commit/', P = 'https://example.com/notes/pull/'
  const WEEKLY = ['# 아키텍처 주간 점검 — notes · 2026-12-05', '', '- 저장소: notes · 기본 가지 `origin/main` @ `a1b2c3d`', '', '## 한눈에', '',
    '| 심각도 | 이번 주 | 지난주 | 늘고 줄음 |', '|---|---:|---:|---:|', '| 높음 | 2 | 1 | +1 |', '| 중간 | 1 | 2 | -1 |', '| 낮음 | 1 | 1 | 0 |', '',
    '- 새로 나옴 2 · 그대로 2 · 사라짐 1 · 다시 확인 못 함 0', '', '## 전체 소견', '', '공유 링크 · 첨부 상한 판정이 화면에 몰려 있어요. 서버로 옮기는 것이 먼저예요.', '',
    '## 새로 나온 위반', '', '| 번호 | 심각도 | 규칙 | 위치 | 내용 | 고칠 방향 | 커밋 · PR | 조사 |', '|---|---|---|---|---|---|---|---|',
    '| V-41 | 높음 | C1 | `src/views/ShareDialog.vue:88` · saveExpiry | 화면이 공유 링크 만료를 정해 그대로 저장 | 서버 공유 API 가 만료를 정함 | 9f8e7d6 · PR #41 | R-1205-07 |'].join('\n')
  const arch = [
    ['R-1205-08', kstIso(m(20)), '아키텍처', '주간 아키텍처 점검 — notes 2026-12-05', 'notes 저장소 전체를 규칙 13개로 봤어요 — 위반 4(높음 2 · 중간 1 · 낮음 1) · 지난주 대비 높음 +1 · 중간 -1 · 낮음 +0 · 새로 2 · 사라짐 1.',
      '개선 — 주간 점검 — 높음 2 · 중간 1 · 낮음 1', '', '주간 점검 보고 · ' + ARCH_REPORT_PATH + '\n점검한 커밋 a1b2c3d ' + C + 'a1b2c3d', '보고 있음', WEEKLY, kstIso(m(20)), '',
      '찾음 · ' + t16(20) + ' · 아키텍처 점검(주간 · notes)\n보고 · ' + t16(20) + ' · 주간 점검 보고서 ' + ARCH_REPORT_PATH, '', '', '주간 점검 · notes · 높음 2 · 중간 1 · 낮음 1'],
    ['R-1205-07', kstIso(m(25)), '아키텍처', '화면이 공유 링크 만료를 정해 그대로 저장', '공유 창이 만료 날짜를 계산해 그 값을 그대로 저장해요. 서버는 다시 확인하지 않아요.\n고칠 방향: 서버 공유 API 가 만료를 정함',
      '개선 — 규칙 C1 진실의 원천은 서버 — 위반(높음)', '', '커밋 9f8e7d6 — 공유 창 만료 고르기 ' + C + '9f8e7d6\nPR #41 ' + P + '41', '새로', '', '', '',
      '찾음 · ' + t16(25) + ' · 아키텍처 점검(하루 · notes)', '', '높음', 'V-41 · 규칙 C1 · 위반 · src/views/ShareDialog.vue:88 · 커밋 9f8e7d6 · PR #41'],
    ['R-1205-06', kstIso(m(26)), '아키텍처', '첨부 크기 상한이 화면과 서버에 따로', '같은 25MB 상한이 화면 상수와 서버 설정에 따로 적혀 있어요.\n고칠 방향: 서버가 상한을 내려 주고 화면은 그 값을 씀',
      '개선 — 규칙 C7 한 규칙은 한 곳에 — 의심(중간)', '', '커밋 4c3b2a1 — 첨부 상한 안내 ' + C + '4c3b2a1', '새로', '', '', '', '찾음 · ' + t16(26) + ' · 아키텍처 점검(하루 · notes)', '',
      '중간', 'V-42 · 규칙 C7 · 의심 · src/components/AttachBox.vue:12 · 커밋 4c3b2a1'],
  ]
  const low = ['R-1204-05', kstIso(m(60 * 21)), '아키텍처', '새 설정 값 NOTES_SYNC_RETRY 의 기본값 설명 없음', '서버가 새 환경 변수를 읽는데 설명서에 기본값이 없어요.\n고칠 방향: 설치 문서에 기본값을 적음',
    '개선 — 규칙 U3 설정 값과 설계 기록은 문서에 — 의심(낮음)', '', '', '새로', '', '', '', '찾음 · ' + t16(60 * 21) + ' · 아키텍처 점검(하루 · notes)', '', '낮음', 'V-43 · 규칙 U3 · 의심 · server/sync.js:7']
  const made = ['R-1203-03', kstIso(m(60 * 52)), '아키텍처', '검색 순위 판정이 데스크톱 앱 안에', '데스크톱 앱이 검색 순위 규칙을 직접 계산해요.', '개선 — 규칙 C9 설치된 클라이언트는 얇게, 버전은 계약으로 — 위반(높음)',
    '', '', 'change 만듦', '', '', 'notes/search-rank-on-server', '채택 · ' + t16(60 * 44) + ' · 하윤 · 개선\nchange 만듦 · ' + t16(60 * 43) + ' · notes/search-rank-on-server', '', '높음',
    'V-40 · 규칙 C9 · 위반 · desktop/search.mjs:40']
  const pad = (r) => r.length < SCOUT_HEAD_V16.length ? r.concat(Array(SCOUT_HEAD_V16.length - r.length).fill('')) : r
  const rows = ex.scout.map(pad)
  const at = (st) => rows.findIndex((r) => r[8] === st)
  rows.splice(at('보고 있음'), 0, arch[0])                                   // 보고 있음 맨 앞(가장 새것)
  rows.splice(at('새로'), 0, arch[1], arch[2])                              // 새로 맨 앞
  rows.splice(at('추가 조사 중'), 0, low)                                   // 새로 끝(오래된 것)
  rows.splice(rows.findIndex((r) => r[8] === '버림'), 0, made)              // change 만듦 끝
  ex.scout = rows
  ex.scoutHead = SCOUT_HEAD_V16
  ex.snapshot.scout = queueDicts(SCOUT_HEAD_V16, rows)
  return ex
}
const HEAD_TRASH = 'a1b2c3d4e5f60718293a4b5c6d7e8f9012345678'
const ARCHIVED_THEME = '병합됨 9f8e7d6 · archive openspec/changes/archive/2026-12-03-dark-theme-tokens'
const EMOJI_KEPT = '정리 남음(쓰는 프로세스: node(4242, cwd))' // (v1.8.1) 수집기 discard.kept_text — (2026-12-19) 「지우지 못함(…)」 → 「정리 남음(…)」
const REVIEWER = 'reviewer@example.invalid'
const PO = 'tester@example.invalid' // (시험 로그인 계정과 같음)
const ARCHITECT = 'architect@example.invalid'
const PLAN_LINE = '- 계획 검토: 먼저(스펙 · 설계 승인 뒤 구현)'
export const ROLES_HEAD = ['이메일', '이름(선택)', 'po — 프로덕트 오너', 'uiux — UI/UX 담당', 'architect — 아키텍트']

// 수집기(collector/changeboard/sheet.py)가 쓰는 모양 그대로 — 약속 v1.3 「칸 값 형식」(v1.4 도 같음) · (v1.5) 끝에 「거절」 · (v1.6) 끝에 「반영」
export const HEAD = ['key', '저장소', '이름', '제목', '단계', '만든 때', '바뀐 때', '작업 트리', '브랜치', '미커밋', '안 올린 커밋', 'PR', 'PR 상태', 'CI', '문서', '진행', '영상', '요청',
  '미커밋(작업 트리 전체)', 'archive 된 때', 'PR head', '보류', '사건 진행', 'archive 폴더', '계획 검토', '승인', '거절', '반영', '연구', '정리', '영상 만들기']
export const EVENT_HEAD = ['시각', '누가', 'key', '종류', '글', '처리 시각', '처리 결과']
// (v1.8) 「승인 요청」 · 「질문」 — collector/changeboard/queues.py ASK_HEADER · QA_HEADER
export const ASK_HEAD = ['번호', '올린 때', '올린 쪽', 'change', '종류', '제목', '내용', '답함', '답', '답한 때', '답한 사람', '답 글', '처리', '처리 결과', '처리한 때', '답할 역할']
export const QA_HEAD = ['번호', '받은 때', '받은 곳', '분류', '요청', '해석', '상태', '답함', '답', '답한 때', '관련', '이어진 번호', '확인한 때', 'change', '승인 요청'] // (v1.9 뒤 두 칸)
// 스냅숏(미리 보기)의 asks · qa — 수집기 queues.public 과 같은 꼴(머리 이름 → 값)
export const queueDicts = (head, rows) => rows.map((r) => Object.fromEntries(head.map((h, i) => [h, r[i]])))
// (v1.5) 「정보」 단계별 수 — 흐름 순서(수집기 core.STAGES)
const STAGE_ORDER = ['접수', 'proposal 검토', 'spec 검토', 'design 검토', '구현 중', '검수 대기', '병합 실패', '스펙 반영 대기', '종료', '버림']
function approvalsText(a) { return ['proposal', 'spec', 'design'].filter((d) => a && a[d]).map((d) => [d, a[d].at, a[d].group, a[d].by].join(' · ')).join('\n') }
// (v1.5) 「거절」 칸 — 수집기 sheet.rejections_text 와 같은 꼴
function rejectionsText(r) { return ['proposal', 'spec', 'design'].filter((d) => r && r[d]).map((d) => [d, r[d].at, r[d].group, r[d].by].concat(r[d].fixedAt ? ['고침 ' + r[d].fixedAt] : [], ['까닭: ' + r[d].reason]).join(' · ')).join('\n') }
// (v1.6) 「반영」 칸 — 수집기 deployplan.deploy_text 와 같은 꼴: 항목마다 `<종류> · <대상> · <병합 전|병합 뒤> · <상태>[ · <메모>]`, 꼴이 틀리면 `꼴 틀림 · <까닭>`
const DEPLOY_KIND_KO = { sql: '운영 SQL', homepage: '홈페이지', dashboard: '대시보드', k8s: 'k8s PR', check: '배포 확인' }
const DEPLOY_STATE_KO = { todo: '할 일', run: '하는 중', done: '끝', skip: '건너뜀', fail: '실패' }
const oneLine = (s) => String(s == null ? '' : s).split(/\s+/).filter(Boolean).join(' ')
export function deployText(d) {
  if (!d) return ''
  if (d.error) return '꼴 틀림 · ' + oneLine(d.error)
  return (d.items || []).map((x) => {
    const target = ((x.target || '') + (x.kind === 'sql' && x.verify ? '(확인 ' + x.verify + ')' : '')).split(' · ').join(' ')
    const note = oneLine(x.note)
    return [DEPLOY_KIND_KO[x.kind] || x.kind || '?', target, x.phase === 'pre' ? '병합 전' : x.phase === 'post' ? '병합 뒤' : '?',
      DEPLOY_STATE_KO[x.state || 'todo'] || x.state || '?'].concat(note ? [note.slice(0, 200)] : []).join(' · ')
  }).join('\n')
}
// (v1.8) 「연구」 칸 — 수집기 textutil.research_text 와 같은 꼴: `<상태> · <시각>[ · <이름>]`
export function researchText(r) { return r ? [r.state, r.at || ''].concat(r.name ? [r.name] : []).join(' · ') : '' }
// (v1.8.1) 「정리」 칸 — 수집기 sheet.cleanup_text 와 같은 꼴: cleanup.text 그대로
export function cleanupText(x) { return (x && x.text) || '' }
// (v1.10) 「영상 만들기」 칸 — 수집기 textutil.video_state_text 와 같은 꼴
export function videoStateText(videos, r) {
  if (videos && videos.length) return '있음 · ' + videos.length + '편'
  return r ? [r.state, r.at || ''].concat(r.note ? [r.note] : []).join(' · ') : '없음'
}
const num = (v) => (v == null ? '' : v)
const shortPath = (p) => (p ? p.replace(/^\/Users\/dev(?=\/|$)/, '~') : '')
function prState(pr) {
  if (!pr) return ''
  let s = pr.state || ''
  if (pr.draft && s === 'OPEN') s += ' · 초안'
  if (pr.mergeable === 'CONFLICTING' && s === 'OPEN') s += ' · 충돌'
  return s
}
function docsText(d) {
  return [d.proposal && 'proposal', d.design && 'design', d.specs && d.specs.length && 'specs(' + d.specs.join(', ') + ')', d.tasks && 'tasks', d.record && 'record'].filter(Boolean).join(' · ')
}
// 스냅숏 → 시트 탭(「변경」 · 「문서」 · 「받은 사건」 · 「정보」 · 「역할」 — 1행 머리글, 값은 RAW 글 · 「역할」 체크박스는 참 · 거짓)
//   opt.roles === false 면 「역할」 탭 없음(v1.2 시트 · 탭이 없을 때의 대체 동작 시험) · (v1.8) opt.queues === false 면 「승인 요청」 · 「질문」 탭 없음(옛 수집기)
//   (v1.14) scout 가 있으면 「조사」 탭(opt.scout === false 면 없음)
export function toSheet({ snapshot, docs, events, roles, asks, qa, stats, reviewers, scout, scoutHead, requests, throughput }, opt = {}) {
  const rows = snapshot.changes.map((c) => {
    const w = c.where || {}, pr = c.pr || {}, d = c.docs || {}
    return [c.key, c.repo || c.repoShort, c.name, c.title || '', c.stage, c.createdAt || '', c.updatedAt || '', shortPath(w.worktree), w.branch || '',
      num(w.dirty), num(w.ahead), pr.url || '', prState(c.pr), pr.ci || '', docsText(d), d.tasks ? d.tasks.join('/') : '',
      (c.videos || []).map((v) => (v.id + ' ' + v.label).trim()).join('\n'), c.request || '', num(w.dirtyAll), c.archivedAt || '',
      pr.head || '', c.hold ? c.hold.at : '', c.action ? c.action.kind + ': ' + c.action.result : '', c.archiveDir || '', c.planReview ? '먼저' : '', approvalsText(c.approvals),
      rejectionsText(c.rejections), deployText(c.deploy), researchText(c.research), cleanupText(c.cleanup), videoStateText(c.videos, c.videoReq)]
      .concat(stats ? [c.type || '', c.requester || '', c.rework == null ? '' : c.rework] : []) // (v1.13) 유형 · 요청자 · 재작업
  })
  const docRows = []
  for (const key of snapshot.changes.map((c) => c.key).sort()) for (const d of docs[key] || []) docRows.push([key, d.doc, d.body])
  const n = {}
  snapshot.changes.forEach((c) => { n[c.stage] = (n[c.stage] || 0) + 1 })
  const book = {
    '변경': [stats ? HEAD.concat(['유형', '요청자', '재작업']) : HEAD, ...rows],
    '문서': [['key', '문서', '본문'], ...docRows],
    '받은 사건': [EVENT_HEAD, ...(events || []).map((r) => r.slice())],
    '정보': [['항목', '값'], ['마지막 수집 시각', opt.collectedAt || snapshot.generatedAt], ['마지막 반영 시각', snapshot.generatedAt], ['수집한 맥', snapshot.host],
      ['수집기 판', '0.1.0'], ['change 수', rows.length], ['단계별 수', STAGE_ORDER.filter((s) => n[s]).map((s) => s + ' ' + n[s]).join(' · ')], ['약속 판', opt.contract || '1.12'],
      ['등록 저장소', 'notes=' + REPO_A + ' · book=' + REPO_B]],
  }
  if (opt.roles !== false) book['역할'] = [ROLES_HEAD, ...(roles || []).map((r) => r.slice())]
  if (stats && opt.stats !== false) { // (v1.13) 「통계」 · 「검수자 평가」(빈 줄 뒤 읽는 법 — 화면은 첫 빈 「검수자」에서 멈춤)
    book['통계'] = [STATS_HEAD, ...stats.map((e) => STATS_HEAD.map((h) => ({ key: e.key, 저장소: e.repo, 제목: e.title, 단계: e.stage, 유형: e.type, '유형 출처': e.typeFrom, 요청자: e.requester,
      '받은 곳': e.via, '만든 때': e.createdAt, '처음 결과': e.firstResultAt, '끝난 때': e.endedAt, 재작업: e.rounds, 사람: e.acts, 영상: e.video, '고치는 change': e.follows,
      '같은 이슈': e.same })[h] || ''))]
    book['검수자 평가'] = [REVIEWER_HEAD, ...(reviewers || []).map((r) => r.map((x) => (typeof x === 'number' ? String(x) : x))), REVIEWER_HEAD.map(() => ''),
      ['읽는 법(역할마다 한 줄)', '', '', '', '', '', '', '', '', ''], ['· 승인: 그 역할로 승인한 change 회차 수입니다.', '', '', '', '', '', '', '', '', '']]
  }
  if (opt.queues !== false) {
    book['승인 요청'] = [ASK_HEAD, ...(asks || []).map((r) => r.slice())]
    book['질문'] = [QA_HEAD, ...(qa || []).map((r) => r.slice())]
  }
  if (scout && opt.scout !== false) book['조사'] = [scoutHead || SCOUT_HEAD, ...scout.map((r) => r.slice())] // (v1.14) · (v1.16 심각도 · 위반 칸은 archExample)
  if (requests && opt.requests !== false) book['요청'] = [REQ_HEAD, ...requests.map((r) => r.slice())] // (v1.20) 요청 장부
  if (throughput && opt.throughput !== false) book['처리 현황'] = [throughput.header, ...throughput.rows.map((r) => r.map((x) => (typeof x === 'number' ? String(x) : x)))] // (v1.21)
  return book
}

// (v1.20) 요청 장부 — 수집기 reqledger 가 시트 「요청」 탭에 쓰는 모양 그대로(받은 때 늦은 것부터). 지어낸 이름 · 지어낸 요청만.
// 대시보드 새 요청(번호 없음 · 이은 change · 접수 중 · 질문으로 접수 · 실패) · 채팅(C-) · 음성(V-) · 조사 채택 · 그 밖(E-)
export const REQ_HEAD = ['번호', '받은 때', '받은 곳', '요청자', '요청', 'change', '결과']
export function requestsExample(now) {
  const ex = example(now)
  const m = (min) => kstIso(now - min * 60000)
  const requests = [
    ['V-1205-03', m(12), '음성 · V-1205-03', 'PO', '채팅 · 음성으로 한 요청도 시트 「요청」 탭에 남게 해 주세요.\n(음성 받아쓰기 — whisper 로 자동, 틀린 낱말이 있을 수 있음)\n요청한 것들이 시트에 안 들어오네', 'notes/keyboard-shortcuts', 'change 만듦 — notes/keyboard-shortcuts'],
    ['', m(25), '대시보드', '민서', '노트를 인쇄할 때 머리글에 날짜를 넣고 싶어요.', '', '접수 — 저장소 배분 대기'],
    ['C-1205-02', m(40), '채팅', 'PO', '공유 링크가 영원히 열려 있어 불안해요. 7일 · 30일 중 고르게 해 주세요.', 'notes/share-link-expiry', 'change 만듦 — notes/share-link-expiry'],
    ['', m(55), '대시보드', '하윤', '(글 없음 — 첨부 음성 1)', 'notes/offline-sync\nbook/onboarding-guide', 'change 만듦 — notes/offline-sync · book/onboarding-guide'],
    ['C-1205-01', m(90), '채팅', 'PO', '노트 안에 표를 넣고 칸을 끌어서 넓히고 싶어요.\n표 머리는 고정해 주세요.\n' + '정렬은 머리를 눌러서 바꾸고, 다시 누르면 거꾸로. '.repeat(14).trim(), 'notes/note-tables', 'change 만듦 — notes/note-tables'],
    ['', m(130), '조사 · R-1203-02', '하윤', '오프라인 맞추기 — 문단 단위 합치기(조사에서 채택)', 'notes/add-trash-bin', 'change 만듦 — notes/add-trash-bin'],
    ['', m(180), '대시보드', '민서', '이번 달 바뀐 점을 정리해 주실 수 있나요?', '', '질문 Q-1205-02 으로 접수'],
    ['E-1205-01', m(240), '화면 녹화(채팅 방)', '', '어두운 화면에서 글씨가 잘 안 보여요.', 'notes/dark-theme-tokens', 'change 만듦 — notes/dark-theme-tokens'],
    ['V-1204-02', m(60 * 26), '음성 · V-1204-02', 'PO', '옛 질문을 지워 주세요.', 'book/old-faq-cleanup', 'change 만듦 — book/old-faq-cleanup'],
    ['', m(60 * 30), '대시보드', '도현', '', '', '실패: 요청 내용이 없음'],
    ['C-1201-01', m(60 * 24 * 4), '채팅', 'PO', '지난주에 만든 change(지금은 보드에서 빠짐)', 'notes/old-gone', 'change 만듦 — notes/old-gone'],
  ]
  ex.requests = requests
  ex.snapshot.requests = queueDicts(REQ_HEAD, requests)
  return ex
}
