// 새로 쓴 글 — blog · news · tutorial 의 글 머리(title · date · summary)만 읽어 새것부터 늘어놓는다.
import { createContentLoader } from 'vitepress'

const KIND = { blog: '블로그', news: '변경 소식', tutorial: '튜토리얼' }
const day = (d) => (d instanceof Date ? d.toISOString() : String(d)).slice(0, 10)

export default createContentLoader(['blog/*.md', 'news/*.md', 'tutorial/*.md'], {
  transform: (found) => found.filter((p) => p.frontmatter.date)
    .map(({ url, frontmatter: f }) => ({ url, kind: KIND[url.split('/')[1]], title: f.title, summary: f.summary, date: day(f.date) }))
    .sort((a, b) => b.date.localeCompare(a.date)),
})
