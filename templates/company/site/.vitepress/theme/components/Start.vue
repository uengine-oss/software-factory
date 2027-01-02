<script setup>
// 시작 단추 — 어느 제품이든, 사이트 어디서든 이것 하나만 쓴다.
// name: growth.plan.json 에 적은 이름. from: 서비스에 알려 줄 「어디서 왔나」(서비스의 growth.plan.json 에 적은 이름).
import { useData, withBase } from 'vitepress'

defineProps({ product: String, name: String, from: String, plain: Boolean })
const { theme } = useData()
const reached = () => window.growth?.goal('to-service')
</script>

<template>
  <a v-if="product === 'server'" class="go" :class="{ plain }" :href="withBase('/products/server') + '#download'" :data-growth="name">설치 묶음 내려받기</a>
  <a v-else-if="theme.service" class="go" :class="{ plain }" :href="`${theme.service}/?from=${from}`" :data-growth="name" @click="reached">무료로 시작하기</a>
  <span v-else class="closed">「물당번 함께」는 아직 인터넷에 열지 않았어요.</span>
</template>
