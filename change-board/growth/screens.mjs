// 결과 화면의 바탕 — 켜져 있는 제품의 화면을 로그인하지 않은 채 한 번씩 읽어 그림처럼 쓸 HTML 한 덩이로 만든다.
//
// 방문자에게서 화면을 모으지 않기 위해서다. 로그인해야 보이는 화면은 다른 곳으로 보내지므로 건너뛴다.
// 스크립트는 빼고 CSS 와 그림은 안에 넣는다. 그래도 믿지 않는다 — page.html 은 스크립트를 막은 틀(iframe sandbox)에서만 연다.
const MOST = 2 * 1024 * 1024, IMAGE = 300 * 1024, WAIT = 4000

const attribute = (tag, name) => new RegExp(`\\s${name}\\s*=\\s*(?:"([^"]*)"|'([^']*)'|([^\\s>]+))`, 'i').exec(tag)?.slice(1).find((v) => v !== undefined)
const swap = async (text, pattern, make) => { const all = await Promise.all([...text.matchAll(pattern)].map((m) => make(m[0]))); let i = 0; return text.replace(pattern, () => all[i++]) }

async function read(url, base) {
  const at = new URL(url, base)
  if (at.origin !== new URL(base).origin) return null // 제품 밖의 것은 읽지 않는다
  const answer = await fetch(at, { redirect: 'manual', credentials: 'omit', signal: AbortSignal.timeout(WAIT) })
  return answer.status === 200 ? { type: answer.headers.get('content-type') ?? '', body: Buffer.from(await answer.arrayBuffer()), at } : null
}

async function screen(page, base) {
  const got = await read(page.path, base)
  if (!got || !/^text\/html/.test(got.type)) return null
  const raw = got.body.toString('utf8')
  // 같은 번호를 다른 프로그램이 쓰고 있을 수 있다. 이 화면에 있어야 할 이름이 하나도 없으면 쓰지 않는다
  if (!page.elements.some((e) => raw.includes(`data-growth="${e.id}"`))) return null
  let html = raw
    .replace(/<!--[\s\S]*?-->/g, '').replace(/<script\b[\s\S]*?<\/script\s*>/gi, '')
    .replace(/<\/?(?:iframe|object|embed|base)\b[^>]*>/gi, '').replace(/<meta\b[^>]*http-equiv[^>]*>/gi, '')
    .replace(/\s(?:on[a-z]+|srcset)\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)/gi, '')
  html = await swap(html, /<link\b[^>]*>/gi, async (tag) => {
    const css = /stylesheet/i.test(attribute(tag, 'rel') ?? '') && await read(attribute(tag, 'href') ?? '', got.at).catch(() => null)
    return css ? `<style>${css.body.toString('utf8').replace(/<\/style/gi, '')}</style>` : ''
  })
  html = await swap(html, /<img\b[^>]*>/gi, async (tag) => {
    const src = attribute(tag, 'src') ?? '', image = src.startsWith('data:') ? null : await read(src, got.at).catch(() => null)
    if (!image || !/^image\//.test(image.type) || image.body.length > IMAGE) return src.startsWith('data:') ? tag : tag.replace(/\ssrc\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)/i, '')
    return tag.replace(/\ssrc\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)/i, () => ` src="data:${image.type.split(';')[0]};base64,${image.body.toString('base64')}"`)
  })
  return html.length > MOST ? null : html
}

/** 재는 목록에 있는 화면 → { 화면 이름: HTML }. 읽지 못한 화면은 뺀다. */
export async function readScreens(plan, base) {
  const all = await Promise.all(plan.pages.map(async (page) => [page.id, await screen(page, base).catch(() => null)]))
  return Object.fromEntries(all.filter(([, html]) => html))
}
