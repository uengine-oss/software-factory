<script setup>
import { computed } from 'vue'
import { withBase } from 'vitepress'
import { data as posts } from '../posts.data.mjs'

// section 을 주면 그 종류만, 주지 않으면 모두 섞어 새것부터.
const props = defineProps({ section: String, limit: { type: Number, default: 1000 } })
const shown = computed(() => posts.filter((p) => !props.section || p.section === props.section).slice(0, props.limit))
const day = (d) => `${+d.slice(5, 7)}월 ${+d.slice(8, 10)}일`
</script>

<template>
  <ul class="posts">
    <li v-for="p in shown" :key="p.url">
      <time :datetime="p.date">{{ section ? p.date : day(p.date) }}</time>
      <div><a :href="withBase(p.url)">{{ p.title }}</a><p>{{ p.summary }}</p></div>
      <span v-if="!section">{{ p.kind }}</span>
    </li>
  </ul>
</template>
