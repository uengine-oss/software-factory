import { readFileSync } from 'node:fs'
import { defineConfig } from 'vitepress'

// SITE_BASE: GitHub Pages 의 프로젝트 사이트면 /<저장소 이름>/ — .github/workflows/pages.yml 이 넣는다.
// GROWTH_TO: 반응 모으기 도구의 주소. 비어 있으면(게시할 때의 기본값) 모으지 않고 동의도 묻지 않는다.
const plan = JSON.parse(readFileSync(new URL('../growth.plan.json', import.meta.url), 'utf8'))
const base = process.env.SITE_BASE ?? '/'
const to = process.env.GROWTH_TO ?? ''
const pageId = (path) => plan.pages.find((p) => (p.path === '/' ? path === 'index.md' : ('/' + path).startsWith(p.path)))?.id ?? 'other'

export default defineConfig({
  lang: 'ko-KR',
  title: '두잎상회',
  description: '화분이 마르지 않게, 물 줄 날과 당번을 챙기는 작은 도구를 만들어요.',
  base,
  cleanUrls: true,
  appearance: false,
  srcExclude: ['README.md', 'CLAUDE.md', 'openspec/**', 'promo/**'],
  head: [['link', { rel: 'icon', href: base + 'mark.svg', type: 'image/svg+xml' }]],
  transformHead: ({ pageData }) => to ? [
    ['meta', { name: 'growth', 'data-app': 'site', 'data-to': to, 'data-page': pageId(pageData.relativePath), 'data-experiments': plan.experiments.filter((e) => e.state === 'running').map((e) => e.id).join(' ') }],
    ['link', { rel: 'stylesheet', href: base + 'growth.css' }],
    ['script', { src: base + 'growth.js', defer: '' }],
  ] : [],
})
