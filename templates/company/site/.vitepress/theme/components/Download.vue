<script setup>
// 내려받기 안내 — data/releases.json(새 판이 위)의 첫 판을 읽는다. 한 판의 꼴은 기업용의 새 판 명령이 만드는 release.json 과 같다.
import { withBase } from 'vitepress'
import releases from '../../../data/releases.json'
import { downloads } from '../../../data/site.json'

const TOOL = { java: '자바(JRE 또는 JDK)', postgresql: 'PostgreSQL' }
const latest = releases[0]
const kind = (name) => name.endsWith('.zip') ? 'zip' : 'tar.gz'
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
          <a v-if="downloads" class="go" :href="`${downloads}/${latest.version}/${f.name}`" @click="reached">설치 묶음 받기({{ kind(f.name) }})</a>
          <span><b>{{ f.name }}</b> · {{ size(f.bytes) }}</span>
          <details><summary>받은 파일이 그대로인지 확인하는 값(SHA-256)</summary><code>{{ f.sha256 }}</code></details>
        </li>
      </ul>
      <p v-if="!downloads">파일은 아직 인터넷에 올리지 않았어요. 기업용 폴더의 <code>dist/{{ latest.version }}</code> 에 있어요.</p>
      <p>서버에 먼저 있어야 하는 것: <template v-for="(n, i) in latest.needs" :key="n.tool">{{ i ? ' · ' : '' }}{{ TOOL[n.tool] }} {{ n.min }} 이상</template></p>
    </template>
    <template v-else>
      <p>아직 공개한 설치 묶음이 없어요. 기업용 폴더에서 직접 만들 수 있어요.</p>
      <pre><code>java tools/Release.java 1.2.0</code></pre>
      <p>시험을 모두 지나면 <code>dist/1.2.0</code> 에 설치 묶음이 생겨요.</p>
    </template>
    <p><a :href="withBase('/tutorial/install-server')">설치하는 차례 보기</a></p>
  </div>
</template>
