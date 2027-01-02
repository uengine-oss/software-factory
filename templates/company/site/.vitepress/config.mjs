import { readFileSync } from 'node:fs'
import { defineConfig } from 'vitepress'

const json = (path) => JSON.parse(readFileSync(new URL(path, import.meta.url), 'utf8'))
const plan = json('../growth.plan.json')
const site = json('../data/site.json')

// 빌드할 때 환경에서 받는 것 넷. 이 컴퓨터에서 볼 때는 비워 두어도 된다. 게시할 때는 .github/workflows/pages.yml 이 넣는다.
//   SITE_BASE    사이트가 놓이는 경로. GitHub Pages 의 프로젝트 사이트면 /<저장소 이름>/
//   SITE_URL     사이트의 온전한 주소. 공유 정보와 사이트 지도에 쓴다
//   SERVICE_URL  「물당번 함께」의 주소. 빈 글자를 넣으면 시작 단추 대신 아직 열지 않았다고 알린다
//   GROWTH_TO    방문 기록 수집 도구의 주소. 비어 있으면 모으지 않고 동의도 묻지 않는다(게시할 때는 늘 비운다)
const base = process.env.SITE_BASE || '/'
const home = (process.env.SITE_URL || 'http://127.0.0.1:4340' + base).replace(/\/*$/, '/')
const service = process.env.SERVICE_URL ?? site.service
const to = process.env.GROWTH_TO ?? ''

const urlOf = (file) => file.replace(/(^|\/)index\.md$/, '$1').replace(/\.md$/, '')
const pageId = (file) => plan.pages.find((p) => (p.path === '/' ? file === 'index.md' : ('/' + file).startsWith(p.path)))?.id ?? 'other'

// 검색 결과와 링크 미리 보기에 나오는 것. 글 머리의 title · summary · image 에서 만든다.
function shareHead({ relativePath: file, title, description, frontmatter: f }) {
  if (file === '404.md') return [['meta', { name: 'robots', content: 'noindex' }]]
  const url = home + urlOf(file)
  const image = home + (f.image || '/share.png').slice(1)
  const post = /^(blog|news|tutorial)\/(?!index)/.test(file)
  const og = { type: post ? 'article' : 'website', site_name: site.company, locale: 'ko_KR', title: title || site.company, description, url, image }
  const about = {
    '@context': 'https://schema.org', '@type': file.startsWith('blog/') ? 'BlogPosting' : 'Article', headline: title, description, url, image,
    datePublished: String(f.date instanceof Date ? f.date.toISOString() : f.date).slice(0, 10), author: { '@type': 'Organization', name: site.company },
  }
  return [
    ['link', { rel: 'canonical', href: url }],
    ...Object.entries(og).map(([k, content]) => ['meta', { property: 'og:' + k, content }]),
    ['meta', { name: 'twitter:card', content: 'summary_large_image' }],
    ...(post ? [['script', { type: 'application/ld+json' }, JSON.stringify(about).replace(/</g, '\\u003c')]] : []),
  ]
}

const growthHead = (file) => to ? [
  ['meta', { name: 'growth', 'data-app': 'site', 'data-to': to, 'data-page': pageId(file), 'data-experiments': plan.experiments.filter((e) => e.state === 'running').map((e) => e.id).join(' ') }],
  ['link', { rel: 'stylesheet', href: base + 'growth.css' }],
  ['script', { src: base + 'growth.js', defer: '' }],
] : []

export default defineConfig({
  lang: 'ko-KR',
  title: site.company,
  description: '여럿이 화분을 돌볼 수 있도록 물 줄 날과 당번을 챙기는 작은 도구를 만들어요.',
  base,
  cleanUrls: true,
  appearance: false,
  router: { prefetchLinks: false },
  srcExclude: ['README.md', 'CLAUDE.md', 'openspec/**', 'promo/**'],
  themeConfig: { service },
  head: [['link', { rel: 'icon', href: base + 'mark.svg', type: 'image/svg+xml' }]],
  sitemap: { hostname: home },
  transformPageData: (page) => { if (page.frontmatter.summary) page.description = page.frontmatter.summary },
  transformHead: ({ pageData }) => [...shareHead(pageData), ...growthHead(pageData.relativePath)],
})
