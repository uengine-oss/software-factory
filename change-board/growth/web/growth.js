// 반응 모으기 — 브라우저에 넣는 작은 스크립트. 온라인 서비스와 웹사이트가 같은 파일을 쓴다.
//
//   <meta name="growth" data-app="service" data-to="http://127.0.0.1:4350" data-page="signup" data-experiments="signup-steps">
//   <link rel="stylesheet" href="growth.css"> <script src="growth.js" defer></script>
//
// 화면이 아는 것은 넷뿐이다(contracts/README.md 「화면이 부르는 것」). 지금 이 파일에는 동의 창만 있고, 나머지는 tasks.md 의 「반응 모으기」 묶음이 채운다.
//   growth.init() · growth.variant('signup-steps') → 'A' | 'B' · growth.goal('signup-done') · growth.forget()
//   누른 것의 이름은 HTML 의 data-growth="이름" 으로 적는다.
//
// - data-to 가 비어 있으면 아무것도 하지 않는다(동의 창도 띄우지 않는다). 인터넷에 게시한 사이트의 기본값이다.
// - 방문자가 「살펴봐도 좋아요」를 누르기 전과 거절한 뒤에는 수집기에 아무 요청도 보내지 않는다.
// - 고른 값은 이 브라우저에만 남긴다(다시 묻지 않으려고).
const meta = document.querySelector('meta[name="growth"]')
const KEY = 'growth-consent'
// 추적을 원하지 않는다는 브라우저 신호(GPC)가 있으면 묻지도 모으지도 않는다.
const off = () => !meta?.dataset.to || navigator.globalPrivacyControl === true
const read = () => { try { return localStorage.getItem(KEY) } catch { return 'no' } }
const write = (value) => { try { localStorage.setItem(KEY, value) } catch { /* 저장을 막은 브라우저 — 이번 화면에서만 */ } }

const make = (tag, attrs = {}, kids = []) => {
  const node = document.createElement(tag)
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v)
  node.append(...kids)
  return node
}

function ask() {
  const no = make('button', { type: 'button' }, ['모으지 마세요'])
  const yes = make('button', { type: 'button' }, ['살펴봐도 좋아요'])
  const box = make('section', { class: 'growth-consent', 'aria-labelledby': 'growth-title' }, [
    make('h2', { id: 'growth-title' }, ['화면을 어떻게 쓰시는지 살펴봐도 될까요?']),
    make('p', {}, ['마우스가 움직인 자리와 누른 단추를 모아 화면을 고치는 데 써요. 입력한 글은 모으지 않고, 30일이 지나면 지워요. 거절해도 모든 기능을 그대로 쓸 수 있어요.']),
    make('details', {}, [make('summary', {}, ['무엇을 모으나요?']), make('ul', {}, [
      make('li', {}, ['모으는 것: 본 화면, 누른 단추의 이름, 마우스가 움직인 자리, 어디까지 내려 보았는지, 두 가지 화면 가운데 본 것, 가입을 마쳤는지']),
      make('li', {}, ['모으지 않는 것: 입력한 글, 이름, 메일 주소, 접속한 곳, 브라우저 정보']),
      make('li', {}, ['마음이 바뀌면 화면 맨 아래 「내 기록 설정」에서 그만두고 지울 수 있어요.']),
    ])]),
    make('div', { class: 'growth-choices' }, [no, yes]),
  ])
  const close = (value) => { write(value); box.remove() }
  no.addEventListener('click', () => close('no'))
  yes.addEventListener('click', () => close('yes'))
  document.body.append(box)
  return no
}

if (!off()) {
  for (const open of document.querySelectorAll('[data-growth-settings]')) {
    open.hidden = false
    open.addEventListener('click', () => { document.querySelector('.growth-consent')?.remove(); ask().focus() })
  }
  if (!read()) ask()
}
