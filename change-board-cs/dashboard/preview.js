// change 보드 — 데이터 출처: 미리 보기(로컬 전용). tools/build.mjs --preview <snapshot.json> 일 때만 붙는다 — 배포판에는 이 파일이 없다.
// 로그인 · 시트 없이, 빌드가 옆에 써 둔 preview-data.js(window.CB_PREVIEW = { snapshot, docs: { key: [{doc, body}] } })를 보여 준다.
(function () {
  'use strict'
  var P = window.CB_PREVIEW || { snapshot: { changes: [] }, docs: {} }
  window.CB_SOURCE = {
    preview: true,
    read: function () { return Promise.resolve({ kind: 'snapshot', snapshot: JSON.parse(JSON.stringify(P.snapshot || {})) }) },
    docs: function (c) { return Promise.resolve((P.docs && P.docs[c.key]) || []) },
  }
})()
