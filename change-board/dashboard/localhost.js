// change 보드 — 데이터 출처: 이 컴퓨터(구글을 연결하지 않아도 보고 누를 수 있게).
// collector/dashboard.py 가 127.0.0.1 에서 내줄 때만 index.html 의 출처 자리에 붙는다. 배포판 · 미리 보기판에는 없다.
// - 읽기는 수집기가 이 컴퓨터에 쓴 스냅숏, 보내기는 로컬 사건 길(local-events.jsonl) 하나. 수집기가 1분 안에 시트 줄과 같은 처리기로 처리한다.
// - 들어오는 열쇠는 쿠키(HttpOnly)라 이 코드에는 보이지 않는다. 서버가 주소(Host) · 출처(Origin) · 전용 머리글을 다시 확인한다.
(function () {
  'use strict'
  var info = { kinds: [], me: null }
  function call(url, body) {
    var opt = { credentials: 'same-origin', cache: 'no-store', headers: { 'X-Change-Board': '1' } }
    if (body) { opt.method = 'POST'; opt.headers['Content-Type'] = 'application/json'; opt.body = JSON.stringify(body) }
    return fetch(url, opt).then(function (r) {
      return r.json().catch(function () { return {} }).then(function (d) {
        if (r.ok) return d
        throw new Error(d.error || '이 컴퓨터의 대시보드가 답하지 않아요(' + r.status + ')')
      })
    }, function () { throw new Error('이 컴퓨터의 대시보드가 꺼져 있어요. 터미널에서 python3 change-board/collector/dashboard.py open 으로 다시 여세요.') })
  }
  window.CB_SOURCE = {
    local: true,
    alone: true, // 다른 화면에 끼우지 않고 혼자 연 화면 — 뒤로 가기 · 보기 기억을 쓴다
    read: function () {
      return call('api/view').then(function (d) {
        info = { kinds: d.kinds || [], me: d.me || null }
        if (!d.snapshot) throw new Error('아직 수집한 자료가 없어요. 수집기는 1분마다 실행돼요. 계속 비어 있으면 bash install/setup.sh 로 설정 상태를 확인해요.')
        return { kind: 'snapshot', snapshot: d.snapshot, events: d.events || [], roles: d.roles || null, repos: d.repos || [] }
      })
    },
    docs: function (c) { return call('api/docs?key=' + encodeURIComponent(c.key)).then(function (d) { return d.docs }) },
    atlasDoc: function (repo, name) { return call('api/atlas?repo=' + encodeURIComponent(repo) + '&name=' + encodeURIComponent(name)).then(function (d) { return d.doc }) },
    send: function (ev) { return call('api/events', { key: ev.key, kind: ev.kind, text: ev.text || '' }).then(function (d) { return { row: d.row } }) },
    me: function () { return info.me },
    access: function () { return Promise.resolve({ write: info.kinds.length > 0 }) },
    kindWhy: function (kind) { return !kind || info.kinds.indexOf(kind) >= 0 ? '' : '이 작업은 구글 시트를 연결한 대시보드에서 하거나 Claude 에게 채팅으로 요청해요.' },
  }
})()
