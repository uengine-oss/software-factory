<script setup>
// 내려받기 안내 — data/releases.json(새 버전이 위)의 첫 버전을 읽는다. 한 버전의 꼴은 기업용의 새 버전 명령이 만드는 release.json 과 같다.
import { withBase } from 'vitepress'
import releases from '../../../data/releases.json'
import { downloads } from '../../../data/site.json'

const TOOL = { java: '자바 실행 도구(JRE 또는 JDK)', postgresql: 'PostgreSQL' }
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
          <a v-if="downloads" class="go" :href="`${downloads}/${latest.version}/${f.name}`" @click="reached">설치 묶음 내려받기({{ kind(f.name) }})</a>
          <span><b>{{ f.name }}</b> · {{ size(f.bytes) }}</span>
          <details><summary>받은 파일이 원본과 같은지 확인하는 값(SHA-256)</summary><code>{{ f.sha256 }}</code></details>
        </li>
      </ul>
      <p v-if="!downloads">설치 묶음은 아직 인터넷에 올리지 않았어요. 이 컴퓨터의 기업용 폴더 안에 있는 <code>dist/{{ latest.version }}</code>에서 찾으세요.</p>
      <p>서버에 <template v-for="(n, i) in latest.needs" :key="n.tool">{{ i ? ' · ' : '' }}{{ TOOL[n.tool] }} {{ n.min }} 이상</template>을 먼저 설치해 주세요.</p>
    </template>
    <template v-else>
      <p>아직 공개한 설치 묶음이 없어요. 기업용 폴더에서 아래 명령을 실행하면 설치 묶음을 직접 만들 수 있어요.</p>
      <pre><code>java tools/Release.java 1.2.0</code></pre>
      <p>검사를 모두 통과하면 <code>dist/1.2.0</code>에 설치 묶음이 생겨요. 하나라도 실패하면 만들지 않아요.</p>
    </template>
    <p><a :href="withBase('/tutorial/install-server')">설치 방법 보기</a></p>
  </div>
</template>
