<script setup>
import { computed } from 'vue'
import { useData, useRoute, withBase } from 'vitepress'
import { company, menu, notice } from '../../data/site.json'
import Home from './components/Home.vue'
import PostList from './components/PostList.vue'
import Start from './components/Start.vue'

const { frontmatter: f, page } = useData()
const route = useRoute()
const section = computed(() => page.value.relativePath.split('/')[0])
const isList = computed(() => /^(blog|news|tutorial)\/index\.md$/.test(page.value.relativePath))
// 글 끝의 시작 단추. 어느 글에서 왔는지 서비스가 알 수 있게 글 번호(no)를 주소에 붙인다. 튜토리얼에는 두지 않는다.
const end = computed(() => ({
  blog: { name: 'blog-start', from: `site-blog.${f.value.no}` },
  news: { from: `site-news.${f.value.no}` },
})[section.value])
const here = (link) => route.path.startsWith(withBase(link)) ? 'page' : undefined
</script>

<template>
  <a class="skip" href="#main">본문으로 건너뛰기</a>
  <header class="top">
    <a class="brand" :href="withBase('/')"><img :src="withBase('/mark.svg')" alt="" width="30" height="30"><b>{{ company }}</b></a>
    <nav aria-label="메뉴"><a v-for="m in menu" :key="m.link" :href="withBase(m.link)" :aria-current="here(m.link)">{{ m.text }}</a></nav>
  </header>
  <main id="main">
    <Home v-if="f.layout === 'home'" />
    <article v-else class="doc">
      <template v-if="page.isNotFound">
        <h1>이 주소에는 글이 없어요</h1>
        <p>주소가 바뀌었거나 없어졌어요. <a :href="withBase('/')">첫 화면으로 가기</a></p>
      </template>
      <template v-else>
        <p v-if="f.date" class="when">{{ String(f.date).slice(0, 10) }}</p>
        <h1>{{ f.title }}</h1>
        <p v-if="f.summary" class="lead">{{ f.summary }}</p>
        <Start v-if="section === 'products'" :product="f.product" name="product-start" from="site-product" />
        <Content />
        <PostList v-if="isList" :section="section" />
        <p v-else-if="end" class="end"><Start :product="f.product ?? 'service'" v-bind="end" /></p>
      </template>
    </article>
  </main>
  <footer class="foot">
    <p>{{ notice }}</p>
    <button type="button" class="link" data-growth-settings hidden>내 기록 설정</button>
  </footer>
</template>
