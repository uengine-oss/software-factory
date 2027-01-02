<script setup>
// 내려받기 안내 — data/releases.json(새 판이 위)의 첫 판을 읽는다. 한 판의 꼴은 수첩의 새 판 명령이 만드는 release.json 과 같다.
import { computed } from 'vue'
import releases from '../../../data/releases.json'
import { downloads } from '../../../data/site.json'

const OS = { mac: '맥', windows: '윈도', linux: '리눅스' }
const KIND = { installer: '설치 파일', zip: '압축 파일' }
const HOW = {
  mac: '「시스템 설정 → 개인정보 보호 및 보안」 아래쪽에서 「그래도 열기」를 누르세요.',
  windows: '파란 창이 뜨면 「추가 정보 → 실행」을 누르세요.',
}
const latest = releases[0]
const blocked = computed(() => [...new Set(latest?.files.filter((f) => !f.signed && HOW[f.os]).map((f) => f.os))])
const size = (bytes) => `${Math.max(1, Math.round(bytes / 1e6))}MB`
const reached = () => window.growth?.goal('to-download')
</script>

<template>
  <div class="download">
    <template v-if="latest">
      <p><b>{{ latest.version }}</b> · {{ latest.date }}</p>
      <ul><li v-for="n in latest.notes" :key="n">{{ n }}</li></ul>
      <ul class="files">
        <li v-for="f in latest.files" :key="f.name">
          <a v-if="downloads" class="go" :href="`${downloads}/${latest.version}/${f.name}`" @click="reached">{{ OS[f.os] }} {{ KIND[f.kind] }}</a>
          <b v-else>{{ OS[f.os] }} {{ KIND[f.kind] }}</b>
          <span>{{ f.name }} · {{ size(f.bytes) }}</span>
          <details><summary>파일 확인 값(SHA-256)</summary><code>{{ f.sha256 }}</code></details>
        </li>
      </ul>
      <p v-if="!downloads">파일은 아직 인터넷에 올리지 않았어요. 수첩 폴더의 <code>dist/{{ latest.version }}</code> 에 있어요.</p>
      <template v-if="blocked.length">
        <p>서명하지 않은 파일이라 처음 열 때 막힐 수 있어요.</p>
        <ul><li v-for="os in blocked" :key="os"><b>{{ OS[os] }}</b> {{ HOW[os] }}</li></ul>
      </template>
    </template>
    <template v-else>
      <p>아직 내려받을 파일이 없어요. 자바 17 이상이 있으면 수첩 폴더에서 바로 열거나 설치 파일을 만들 수 있어요.</p>
      <pre><code>./mvnw -q compile exec:java        # 바로 열기(윈도는 mvnw.cmd)
java tools/Release.java 1.1.0      # 내 컴퓨터용 설치 파일 만들기</code></pre>
      <p>만든 파일은 <code>dist/1.1.0</code> 에 생겨요.</p>
    </template>
  </div>
</template>
