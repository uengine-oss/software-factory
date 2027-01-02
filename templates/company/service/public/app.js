// 화면을 조금 편하게 하는 스크립트. 이 파일이 없어도 모든 기능은 양식만으로 돈다.

// ── 방문 기록 수집 ── 아는 것은 함수 넷의 이름뿐이다. 없거나 막혔거나 고장 나도 화면은 그대로 돈다.
function ask(what, ...args) {
  try { return typeof growth === 'undefined' ? undefined : growth[what]?.(...args) } catch { return undefined }
}
ask('init')
for (const goal of document.body.dataset.goals.split(' ').filter(Boolean)) ask('goal', goal)

// ── 가입 화면 두 가지 ── A 한 화면에 모두 · B 모둠을 먼저 묻고 나를 나중에 묻기
// 안이 정해질 때까지 양식을 가려 둔다(app.css 의 .form[data-signup]). 늦어지면 CSS 가 A 를 먼저 보이고,
// 이미 보인 뒤에는 바꾸지도 세지도 않는다. 보던 화면이 눈앞에서 바뀌면 안 되기 때문이다.
const signup = document.querySelector('form[data-signup]')
if (signup) {
  const shown = getComputedStyle(signup).visibility === 'visible'
  if (!shown && ask('variant', 'signup-steps') === 'B') twoSteps(signup)
  signup.classList.add('ready')
}

function twoSteps(form) {
  const [first, second] = form.querySelectorAll('fieldset')
  const next = first.querySelector('button')
  const back = second.querySelector('[data-back]')
  next.hidden = back.hidden = false
  const go = (step) => {
    first.hidden = step === 2
    second.hidden = second.disabled = step === 1 // 아직 묻지 않은 칸은 검사하지도 보내지도 않는다
    next.type = step === 1 ? 'submit' : 'button' // 엔터를 눌러도 지금 보이는 단추가 눌리게
  }
  go(Number(form.dataset.signup))
  form.addEventListener('submit', (event) => {
    if (!second.disabled) return
    event.preventDefault()
    go(2)
    second.querySelector('input').focus()
  })
  back.addEventListener('click', () => { go(1); first.querySelector('input').focus() })
}

// ── 초대 글 복사 ──
for (const button of document.querySelectorAll('[data-copy]')) {
  const box = document.getElementById(button.dataset.copy)
  button.hidden = false
  button.addEventListener('click', async () => {
    box.select()
    try { await navigator.clipboard.writeText(box.value); button.textContent = '초대 글을 복사했어요' } catch { button.textContent = '선택된 초대 글을 직접 복사해 주세요' }
  })
}
