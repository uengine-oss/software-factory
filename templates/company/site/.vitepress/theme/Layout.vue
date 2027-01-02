<script setup>
import { useData, withBase } from 'vitepress'
import site from '../../data/site.json'
import Home from './components/Home.vue'

const { frontmatter, page } = useData()
</script>

<template>
  <a class="skip" href="#main">본문으로 건너뛰기</a>
  <header class="top">
    <a class="brand" :href="withBase('/')"><img :src="withBase('/mark.svg')" alt="" width="30" height="30"><b>{{ site.company }}</b></a>
    <nav aria-label="메뉴"><a v-for="m in site.menu" :key="m.link" :href="withBase(m.link)">{{ m.text }}</a></nav>
  </header>
  <main id="main">
    <Home v-if="frontmatter.layout === 'home'" />
    <article v-else class="doc">
      <p v-if="frontmatter.date" class="when">{{ String(frontmatter.date).slice(0, 10) }}</p>
      <h1>{{ page.isNotFound ? '찾는 쪽이 없어요' : frontmatter.title }}</h1>
      <Content />
    </article>
  </main>
  <footer class="foot">
    <p>{{ site.notice }}</p>
    <button type="button" class="link" data-growth-settings hidden>내 기록 설정</button>
  </footer>
</template>
