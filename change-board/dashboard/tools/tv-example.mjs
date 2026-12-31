// 저널 TV 모드의 예시 자료 — 지어낸 노트 앱의 소식과 화면 그림. tv.test.mjs 와 영상 녹화가 함께 쓴다. 실제 change · 사람 · 고객 이름은 없다.
import { journalExample } from './journal.test.mjs'

const LINK = 'notes/share-by-link', TODO = 'notes/meeting-todos', LOGIN = 'notes/quick-login', PHOTO = 'notes/photo-text-search', CAL = 'notes/calendar-open', PRINT = 'notes/print-two-up'
const SYNC = 'notes/offline-sync', TRASH = 'notes/add-trash-bin', KEYS = 'notes/keyboard-shortcuts', DARK = 'notes/dark-theme-tokens', GUIDE = 'book/onboarding-guide'
export const TV = { LINK, TODO, LOGIN, PHOTO, CAL, PRINT, SYNC, TRASH, KEYS, DARK, GUIDE }
const BV = { [TODO]: [13, 13, 8], [LINK]: [13, 8, 8], [SYNC]: [13, 8, 5], [LOGIN]: [8, 8, 8], [CAL]: [13, 8, 1], [PHOTO]: [8, 8, 5], [TRASH]: [5, 3, 3], [GUIDE]: [3, 2, 1], [KEYS]: [3, 2, 1], [DARK]: [2, 2, 1], [PRINT]: [2, 1, 1] } // 사용자 · 시간 · 리스크
export const LATER = [CAL, PRINT] // 틀어 둔 사이에 들어오는 소식
export function tvExample(now) {
  const ex = dress(journalExample(now), now)
  const V = ex.values, at = V.header.indexOf('BV') - 3, row = V.rows[0]
  for (const [key, bv] of Object.entries(BV)) { let r = V.rows.find((x) => x[0] === key); if (!r) V.rows.push(r = row.map((x, i) => (i === 0 ? key : i === 20 ? '' : x))); r.splice(at, 4, ...bv, bv[0] + bv[1] + bv[2]) }
  return ex
}
export const without = (ex, keys) => { ex.snapshot.changes = ex.snapshot.changes.filter((c) => !keys.includes(c.key)); return ex }
function dress(ex, now) {
  const at = (m) => new Date(now - m * 60000 + 9 * 3600000).toISOString().slice(0, 19) + '+09:00'
  const shot = (m, id, name, group) => ({ at: at(m), kind: '사진', ref: id, name, ...(group ? { group } : {}) }), stage = (m, s) => ({ at: at(m), kind: '단계', stage: s }), res = (m, ref, name) => ({ at: at(m), kind: '결과물', ref, name })
  const list = ex.snapshot.changes, dark = list.find((c) => c.key === DARK), rev = list.find((c) => c.key === GUIDE)
  const add = (from, key, title, news) => list.push({ ...structuredClone(from), key, name: key.split('/')[1], title, news: { items: news } })
  add(dark, TODO, '회의 녹음에서 할 일 뽑기', [stage(95, '반영됨'), stage(60 * 5, '검수 대기'), res(60 * 5 + 4, '영상:yt:videoTodos01', '데모 영상'), res(60 * 5 + 4, '문서:document:docmeeting01', '쓰는 법 한 장')])
  add(dark, LINK, '노트를 링크로 보내기', [stage(60 * 21, '반영됨'), stage(60 * 26, '검수 대기'), shot(60 * 27, 'shotShare001', '링크로 보내기.png', 'shotShare001'), shot(60 * 27 + 3, 'shotShare002', '보낸 링크 목록.png', 'shotShare001')])
  add(dark, LOGIN, '비밀번호를 잊었을 때 휴대폰으로 확인하기', [stage(60 * 30, '반영됨')])
  add(rev, PHOTO, '사진 속 글자 찾기', [stage(60 * 3, '검수 대기'), shot(60 * 3 + 20, 'shotPhotoFd1', '사진에서 찾기.png')])
  add(dark, CAL, '달력에서 노트 열기', [stage(2, '반영됨'), shot(14, 'shotCalend01', '달력.png')])
  add(dark, PRINT, '한 장에 두 쪽씩 인쇄하기', [stage(4, '반영됨')])
  const set = (key, title, items) => { const c = list.find((x) => x.key === key); if (title) c.title = title; c.news = { items } }
  set(SYNC, '', [shot(48, 'shotSyncB390', '다시 연결된 뒤 390.png', 'shotSyncA390'), shot(52, 'shotSyncA390', '끊겼을 때 390.png', 'shotSyncA390')])
  set(TRASH, '지운 노트를 30일 안에 되살리기', [stage(60 * 7, '검수 대기'), shot(60 * 8, 'shotTrash001', '휴지통.png')])
  set(KEYS, '단축키를 한눈에 보는 도움말', [shot(60 * 9, 'shotTrash001', '도움말.png')])
  set(DARK, '어두운 화면에서도 글자가 또렷하게', [stage(60 * 32, '반영됨')])
  set(GUIDE, '처음 쓰는 사람을 위한 안내서', [stage(60 * 11, '검수 대기')])
  const name = { 'A-1205-13': '단축키 도움말을 어디에 둘지 정해 주세요', 'A-1205-12': '링크를 며칠 동안 열어 둘지 정해 주세요', 'A-1205-11': '두 기기에서 고친 글을 어떻게 합칠까요', 'A-1205-03': '휴지통을 오늘 저녁에 켜도 될까요' }
  ex.asks.forEach((a) => { if (name[a[0]]) a[5] = name[a[0]] })
  return ex
}

// ── 화면 그림(SVG) — 그림 번호 → 그림
const T = (x, y, s, t, o = {}) => `<text x="${x}" y="${y}" font-size="${s}" fill="${o.c || '#1c2430'}" font-weight="${o.w || 400}" text-anchor="${o.a || 'start'}"${o.cls ? ` class="${o.cls}"` : ''}>${t}</text>`
const R = (x, y, w, h, r, f, o = {}) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${f}"${o.s ? ` stroke="${o.s}" stroke-width="${o.sw || 2}"` : ''}${o.cls ? ` class="${o.cls}"` : ''}/>`
const L = (x, y, w, c = '#d5dbe4', h = 14) => R(x, y, w, h, h / 2, c)
const wrap = (w, h, body, css = '') => `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" font-family="system-ui, -apple-system, 'Apple SD Gothic Neo', 'Noto Sans KR', sans-serif"><style>${css}</style>${body}</svg>`
// PC 화면의 틀 — 왼쪽 노트 목록과 위쪽 줄
function desk(title, body, css, pick = 1) {
  const names = ['오늘 할 일', '봄 신제품 회의', '장보기', '여행 준비물', '읽을 책', '집 고칠 곳']
  const side = R(0, 0, 330, 1000, 0, '#eef1f6') + T(36, 66, 27, '내 노트', { w: 700 }) + names.map((n, i) => (i === pick ? R(16, 104 + i * 76, 298, 62, 12, '#fff') : '') + T(40, 144 + i * 76, 23, n, { w: i === pick ? 700 : 400, c: i === pick ? '#1c2430' : '#5b6675' })).join('')
  return wrap(1600, 1000, R(0, 0, 1600, 1000, 0, '#fff') + side + T(390, 104, 44, title, { w: 700 }) + body, css)
}
const phone = (title, body) => wrap(780, 1500, R(0, 0, 780, 1500, 0, '#fff') + T(48, 70, 28, '9:41', { w: 600 }) + T(48, 176, 50, title, { w: 700 }) + body)
const task = (y, who, what, due, d) => `<g class="t" style="animation-delay:${d}s">` + R(980, y, 560, 108, 16, '#fff', { s: '#dfe5ee' }) + R(1006, y + 38, 32, 32, 8, '#fff', { s: '#7c8aa0', sw: 3 }) + T(1062, y + 48, 27, what, { w: 600 }) + T(1062, y + 84, 21, who + ' · ' + due, { c: '#66758a' }) + '</g>'
const wave = Array.from({ length: 46 }, (_, i) => { const h = 24 + ((i * 53) % 97); return `<rect class="w" style="animation-delay:-${(i * .13).toFixed(2)}s" x="${392 + i * 11.6}" y="${250 - h / 2}" width="6" height="${h}" rx="3" fill="#2f7de1"/>` }).join('')
export const SCREENS = {
  videoTodos01: desk('봄 신제품 회의', R(370, 160, 560, 180, 18, '#eaf2fd') + wave + T(390, 400, 25, '받아 적은 말', { w: 700 }) + [500, 470, 520, 380, 510, 440, 490, 300].map((w, i) => L(390, 432 + i * 40, w)).join('') + T(390, 830, 27, '녹음 58분 · 정리 끝', { c: '#66758a' })
    + R(950, 160, 620, 700, 22, '#f5f7fb') + T(980, 218, 30, '회의에서 나온 할 일', { w: 700 }) + task(250, '디자인 담당', '포장 시안 세 가지 고르기', '금요일까지', .4) + task(374, '영업 담당', '매장 다섯 곳에 견본 보내기', '다음 주 화요일', 1.6) + task(498, '제품 담당', '가격표 다시 확인하기', '내일', 2.8) + task(622, '홍보 담당', '소개 글 초안 쓰기', '다음 주 금요일', 4),
    '.w{transform-box:fill-box;transform-origin:center;animation:w 1.1s ease-in-out infinite alternate}@keyframes w{from{transform:scaleY(.35)}}.t{animation:t 9s ease both infinite}@keyframes t{0%{opacity:0;transform:translateX(36px)}8%,92%{opacity:1;transform:none}100%{opacity:0}}@media (prefers-reduced-motion:reduce){.w,.t{animation:none}}'),
  shotShare001: desk('봄 신제품 회의', [820, 900, 760, 860].map((w, i) => L(390, 160 + i * 42, w)).join('') + R(0, 0, 1600, 1000, 0, 'rgba(18,28,44,.42)') + R(430, 220, 760, 560, 26, '#fff') + T(480, 300, 38, '링크로 보내기', { w: 700 }) + R(480, 340, 660, 78, 14, '#f2f5f9') + T(508, 390, 25, 'notes.example.com/s/7k2p', { c: '#44536a' }) + R(966, 350, 164, 58, 10, '#1f6fd6') + T(1048, 388, 24, '복사하기', { c: '#fff', w: 700, a: 'middle' })
    + T(480, 488, 27, '볼 수 있는 사람', { w: 600 }) + T(1140, 488, 27, '링크가 있는 누구나', { a: 'end', c: '#44536a' }) + T(480, 560, 27, '링크를 닫는 날', { w: 600 }) + T(1140, 560, 27, '7일 뒤', { a: 'end', c: '#44536a' }) + T(480, 632, 27, '글 고치기', { w: 600 }) + R(1066, 604, 74, 40, 20, '#cfd7e3') + '<circle cx="1086" cy="624" r="16" fill="#fff"/>' + T(480, 724, 24, '언제든 링크를 닫을 수 있어요.', { c: '#66758a' })),
  shotShare002: desk('보낸 링크', ['봄 신제품 회의', '여행 준비물', '읽을 책'].map((n, i) => R(390, 160 + i * 150, 1140, 122, 18, '#f6f8fb') + T(430, 215 + i * 150, 30, n, { w: 700 }) + T(430, 254 + i * 150, 23, ['5일 뒤 닫힘', '내일 닫힘', '닫힘'][i] + ' · ' + [18, 4, 31][i] + '번 열어 봄', { c: '#66758a' }) + R(1330, 190 + i * 150, 164, 60, 12, '#fff', { s: '#c9d3e0' }) + T(1412, 229 + i * 150, 24, i < 2 ? '링크 닫기' : '다시 열기', { a: 'middle', w: 600 })).join(''), '', 0),
  shotSyncA390: phone('여행 준비물', R(48, 220, 684, 116, 20, '#fff3d9') + T(84, 270, 28, '인터넷이 끊겼어요', { w: 700, c: '#6a4700' }) + T(84, 310, 25, '쓰던 글은 여기에 남아 있어요', { c: '#6a4700' }) + ['여권 챙기기', '충전기와 어댑터', '비옷 두 벌', '약 봉투'].map((n, i) => R(48, 400 + i * 118, 40, 40, 10, i < 2 ? '#1f6fd6' : '#fff', { s: i < 2 ? '#1f6fd6' : '#93a1b5', sw: 3 }) + T(116, 432 + i * 118, 32, n, { c: i < 2 ? '#8a96a8' : '#1c2430' })).join('') + L(48, 920, 600) + L(48, 966, 520) + L(48, 1012, 640)),
  shotSyncB390: phone('여행 준비물', R(48, 220, 684, 116, 20, '#e2f5e8') + T(84, 270, 28, '다시 연결됐어요', { w: 700, c: '#0f5a2a' }) + T(84, 310, 25, '두 기기에서 쓴 글을 합쳤어요', { c: '#0f5a2a' }) + ['여권 챙기기', '충전기와 어댑터', '비옷 두 벌', '약 봉투', '우산'].map((n, i) => R(48, 400 + i * 118, 40, 40, 10, i < 3 ? '#1f6fd6' : '#fff', { s: i < 3 ? '#1f6fd6' : '#93a1b5', sw: 3 }) + T(116, 432 + i * 118, 32, n, { c: i < 3 ? '#8a96a8' : '#1c2430' }) + (i === 4 ? T(700, 432 + i * 118, 24, '노트북에서', { a: 'end', c: '#1b64be' }) : '')).join('') + L(48, 1030, 600) + L(48, 1076, 520)),
  shotPhotoFd1: desk('찾기', R(390, 150, 1140, 84, 18, '#f2f5f9') + T(430, 204, 30, '배송비', { w: 600 }) + [0, 1, 2].map((i) => { const x = 390 + i * 390; return R(x, 290, 360, 480, 18, '#f6f8fb') + R(x + 40, 330, 280, 300, 6, ['#fffdf6', '#e9f0ea', '#fffdf6'][i], { s: '#dcdfd4' }) + [0, 1, 2, 3].map((k) => L(x + 66, 372 + k * 58, [190, 220, 170, 200][k], '#c8cdd6', 12)).join('') + R(x + 60, 474 + (i % 2) * 58, 132, 38, 6, '#ffd84d') + T(x + 126, 502 + (i % 2) * 58, 26, '배송비', { a: 'middle', w: 700 }) + T(x + 40, 688, 26, ['영수증 사진', '화이트보드 사진', '계약서 사진'][i], { w: 600 }) + T(x + 40, 726, 22, ['지난주', '어제', '3월'][i], { c: '#66758a' }) }).join(''), '', -1),
  shotTrash001: desk('휴지통', ['지난달 가계부', '옛 주소록', '초대장 문구'].map((n, i) => R(390, 160 + i * 130, 1140, 104, 16, '#f6f8fb') + T(430, 222 + i * 130, 29, n, { w: 600 }) + T(1290, 222 + i * 130, 23, [29, 12, 3][i] + '일 남음', { a: 'end', c: '#66758a' }) + R(1330, 182 + i * 130, 164, 60, 12, '#1f6fd6') + T(1412, 221 + i * 130, 24, '되살리기', { a: 'middle', c: '#fff', w: 700 })).join(''), '', -1),
  shotCalend01: desk('3월', [0, 1, 2, 3].map((r) => [0, 1, 2, 3, 4, 5, 6].map((c) => R(390 + c * 164, 160 + r * 190, 156, 180, 12, '#f6f8fb') + T(410 + c * 164, 198 + r * 190, 24, r * 7 + c + 1, { c: c ? '#44536a' : '#c0392b', w: 600 })).join('')).join('') + [[1, 0, '장보기', '#dbeafe'], [3, 0, '봄 신제품 회의', '#dcf5e4'], [2, 1, '집 고칠 곳', '#fde8d3'], [4, 1, '봄 신제품 회의', '#dcf5e4'], [5, 2, '여행 준비물', '#e9e0fb'], [1, 3, '읽을 책', '#dbeafe']].map(([c, r, n, f]) => R(398 + c * 164, 220 + r * 190, 140, 44, 8, f) + T(408 + c * 164, 249 + r * 190, 18, n, { w: 600 })).join(''), '', -1),
}
export const screen = (id) => SCREENS[id] || wrap(1600, 1000, R(0, 0, 1600, 1000, 0, '#e7ebf1'))
