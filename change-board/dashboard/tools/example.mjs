// change 보드 예시 데이터(지어낸 저장소 · 이름 · 계정 — 실제 고객 · 사람 이름 · 메일 없음). docs/CONTRACT.md 의 스냅숏 JSON 모양 그대로, 그리고 수집기가
// 시트에 쓰는 모양(탭 「변경」 · 「문서」 · 「받은 사건」 · 「정보」 · (v1.3) 「역할」)으로 바꾸는 toSheet. 시험(tools/test.mjs)과 화면 사진이 쓴다.
//   example(now) → { snapshot, docs: { key: [{doc, body}] }, events: [[시각, 누가, key, 종류, 글, 처리 시각, 처리 결과]], roles: [[이메일, 이름, po, uiux, architect]] }
//   now: 기준 시각(ms) — 「N분 전」이 늘 같게. 약속 v1.2(pr.head · hold · action · 받은 사건) · v1.3(계획 검토 · 승인 · 새 요청 · 역할) ·
//   v1.4(저장소 미정 auto · 음성 첨부 kind=audio · change 여럿으로 이음) · v1.5(단계 열 개 — 단계마다 카드 하나 이상 · 순서대로 승인 · 거절)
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
  }, [{ doc: 'proposal', body: proposal('노트를 PDF 로 내보내기', '> 회의록을 PDF 로 보내고 싶어요.', '바깥 사람에게 보낼 방법이 없다.', '- PDF 내보내기 메뉴') }])

  push({
    key: 'notes/dark-theme-tokens', repo: REPO_A, repoShort: 'notes', name: 'dark-theme-tokens', title: '어두운 화면 색 정리',
    stage: '종료', createdAt: kstIso(m(60 * 24 * 9)).slice(0, 10), updatedAt: kstIso(m(60 * 24 * 2)), request: '> 어두운 화면에서 글씨가 잘 안 보여요.',
    where: { worktree: null, branch: null, dirty: null, dirtyAll: null, ahead: null }, sources: ['main'],
    pr: { number: 31, url: 'https://github.com/example-org/notes-app/pull/31', state: 'MERGED', draft: false, mergeable: 'UNKNOWN', ci: 'SUCCESS', mergedAt: kstIso(m(60 * 24 * 3)) },
    docs: { proposal: true, design: false, specs: ['theme'], tasks: [3, 3], record: true }, videos: [], archivedAt: kstIso(m(60 * 24 * 2)),
    action: { kind: 'accept', step: 'done', result: ARCHIVED_THEME, at: kstIso(m(60 * 24 * 2)) },
    // (약속 v1.8.1) 끝난 작업 트리는 저장소마다 최근 5개만 — 그 밖이라 정리됨(보관본 14일)
    cleanup: { state: 'pruned', text: '작업 트리 정리됨 · 보관본 14일', at: kstIso(m(60 * 24)), backup: '~/work/.change-board/state/discarded/notes-dark-theme-tokens-20261205-091500', removed: ['작업 트리', '가지'], why: null },
  }, null)

  push({
    key: 'book/old-faq-cleanup', repo: REPO_B, repoShort: 'book', name: 'old-faq-cleanup', title: '옛 자주 묻는 질문 정리',
    stage: '버림', createdAt: kstIso(m(60 * 24 * 6)), updatedAt: kstIso(m(60 * 24 * 4)), request: '> 옛 질문을 지워 주세요.',
    where: { worktree: null, branch: 'docs/old-faq-cleanup', dirty: null, dirtyAll: null, ahead: null }, sources: ['pr'],
    pr: { number: 12, url: 'https://github.com/example-org/handbook/pull/12', state: 'CLOSED', draft: false, mergeable: 'UNKNOWN', ci: null, mergedAt: null, head: '12dead0012dead0012dead0012dead0012dead00' },
    docs: { proposal: true, design: false, specs: [], tasks: null, record: false }, videos: [], archivedAt: null,
    // (약속 v1.8.1) 버려서 작업 트리 · 가지 · 원격 가지를 지움(보관본 14일)
    cleanup: { state: 'removed', text: '지움 · 보관본 14일', at: kstIso(m(60 * 24 * 4)), backup: '~/work/.change-board/state/discarded/book-old-faq-cleanup-20261203-101500', removed: ['작업 트리', '가지', '원격 가지'], why: null },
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
    // (약속 v1.8.1) 버렸지만 그 작업 트리를 쓰는 프로세스가 있어 지우지 못함(작업 트리 · 가지 그대로)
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
      tpl('change 보드 대시보드 v1.7 빌드를 홈페이지에 올림', '누적 승인을 바로 쓰려고', '홈페이지 /change-board/ 만 바뀜', '이전 빌드로 되돌려 다시 올림'),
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
const HEAD_TRASH = 'a1b2c3d4e5f60718293a4b5c6d7e8f9012345678'
const ARCHIVED_THEME = '병합됨 9f8e7d6 · archive openspec/changes/archive/2026-12-03-dark-theme-tokens'
const EMOJI_KEPT = '지우지 못함(쓰는 프로세스: node(4242, cwd))' // (v1.8.1) 수집기 discard.kept_text
const REVIEWER = 'reviewer@example.com'
const PO = 'tester@example.com' // (시험 로그인 계정과 같음)
const ARCHITECT = 'architect@example.com'
const PLAN_LINE = '- 계획 검토: 먼저(스펙 · 설계 승인 뒤 구현)'
export const ROLES_HEAD = ['이메일', '이름(선택)', 'po — 프로덕트 오너', 'uiux — UI/UX 담당', 'architect — 아키텍트']

// 수집기(collector/changeboard/sheet.py)가 쓰는 모양 그대로 — 약속 v1.3 「칸 값 형식」(v1.4 도 같음) · (v1.5) 끝에 「거절」 · (v1.6) 끝에 「반영」
export const HEAD = ['key', '저장소', '이름', '제목', '단계', '만든 때', '바뀐 때', '작업 트리', '브랜치', '미커밋', '안 올린 커밋', 'PR', 'PR 상태', 'CI', '문서', '진행', '영상', '요청',
  '미커밋(작업 트리 전체)', 'archive 된 때', 'PR head', '보류', '사건 진행', 'archive 폴더', '계획 검토', '승인', '거절', '반영', '연구', '정리']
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
export function toSheet({ snapshot, docs, events, roles, asks, qa }, opt = {}) {
  const rows = snapshot.changes.map((c) => {
    const w = c.where || {}, pr = c.pr || {}, d = c.docs || {}
    return [c.key, c.repo || c.repoShort, c.name, c.title || '', c.stage, c.createdAt || '', c.updatedAt || '', shortPath(w.worktree), w.branch || '',
      num(w.dirty), num(w.ahead), pr.url || '', prState(c.pr), pr.ci || '', docsText(d), d.tasks ? d.tasks.join('/') : '',
      (c.videos || []).map((v) => (v.id + ' ' + v.label).trim()).join('\n'), c.request || '', num(w.dirtyAll), c.archivedAt || '',
      pr.head || '', c.hold ? c.hold.at : '', c.action ? c.action.kind + ': ' + c.action.result : '', c.archiveDir || '', c.planReview ? '먼저' : '', approvalsText(c.approvals),
      rejectionsText(c.rejections), deployText(c.deploy), researchText(c.research), cleanupText(c.cleanup)]
  })
  const docRows = []
  for (const key of snapshot.changes.map((c) => c.key).sort()) for (const d of docs[key] || []) docRows.push([key, d.doc, d.body])
  const n = {}
  snapshot.changes.forEach((c) => { n[c.stage] = (n[c.stage] || 0) + 1 })
  const book = {
    '변경': [HEAD, ...rows],
    '문서': [['key', '문서', '본문'], ...docRows],
    '받은 사건': [EVENT_HEAD, ...(events || []).map((r) => r.slice())],
    '정보': [['항목', '값'], ['마지막 수집 시각', opt.collectedAt || snapshot.generatedAt], ['마지막 반영 시각', snapshot.generatedAt], ['수집한 맥', snapshot.host],
      ['수집기 판', '0.1.0'], ['change 수', rows.length], ['단계별 수', STAGE_ORDER.filter((s) => n[s]).map((s) => s + ' ' + n[s]).join(' · ')], ['약속 판', opt.contract || '1.9'],
      ['등록 저장소', 'notes=' + REPO_A + ' · book=' + REPO_B]],
  }
  if (opt.roles !== false) book['역할'] = [ROLES_HEAD, ...(roles || []).map((r) => r.slice())]
  if (opt.queues !== false) {
    book['승인 요청'] = [ASK_HEAD, ...(asks || []).map((r) => r.slice())]
    book['질문'] = [QA_HEAD, ...(qa || []).map((r) => r.slice())]
  }
  return book
}
