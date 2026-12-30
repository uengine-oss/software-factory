// change 보드 서비스 워커(배포판에만 — build.mjs 가 판 번호와 껍데기 목록을 채워 페이지 옆에 쓴다).
// 앱 껍데기(페이지 · 스크립트 · manifest · 아이콘)만 가진다 — 느리거나 끊긴 곳에서도 설치한 앱이 열리게. Google 로그인 · Sheets API · 토큰 ·
// 시트 데이터 · Mermaid(외부 고정 판)는 여기를 지나지 않는다(이 워커가 답하지 않는 요청은 워커가 없는 것처럼 네트워크로 간다).
// 새 빌드는 새 판: 설치 때 새 캐시를 채우고, 켜질 때 옛 캐시를 지운다.
/* eslint-env serviceworker */
'use strict'
const VERSION = '__CB_VERSION__'
const PREFIX = 'software-factory-'
const CACHE = PREFIX + VERSION
const SHELL = __CB_SHELL__
const BASE = new URL('./', self.location).pathname

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL.map((p) => new Request(p, { cache: 'reload' })))).then(() => self.skipWaiting()))
})
self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => k.startsWith(PREFIX) && k !== CACHE).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()))
})
function shellPath(url) {
  if (url.origin !== self.location.origin || !url.pathname.startsWith(BASE)) return ''
  const rel = url.pathname.slice(BASE.length) || './'
  return SHELL.indexOf(rel) >= 0 ? rel : ''
}
self.addEventListener('fetch', (e) => {
  const req = e.request
  if (req.method !== 'GET') return
  const rel = shellPath(new URL(req.url))
  if (!rel) return
  // 네트워크 먼저(온라인이면 새 페이지), 안 되면 가진 껍데기
  e.respondWith(fetch(req).then((res) => {
    if (res && res.ok && res.type === 'basic') { const copy = res.clone(); caches.open(CACHE).then((c) => c.put(rel, copy)).catch(() => {}) }
    return res
  }).catch(() => caches.open(CACHE).then((c) => c.match(rel, { ignoreSearch: true }).then((hit) => hit || c.match('./')))))
})
