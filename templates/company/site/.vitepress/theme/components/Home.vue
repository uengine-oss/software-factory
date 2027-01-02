<script setup>
import PostList from './PostList.vue'
import Start from './Start.vue'

const rows = [
  { ask: '누가 쓰나요?', desktop: '혼자', service: '가족이나 사무실 사람들과 함께' },
  { ask: '어디에 저장되나요?', desktop: '내 컴퓨터에만', service: '서비스에. 가입이 필요해요' },
  { ask: '무엇이 편한가요?', desktop: '인터넷 없이도 오늘 물 줄 화분이 보여요', service: '오늘 당번이 누구인지 모두 같은 화면을 봐요' },
  { ask: '나중에 바꿀 수 있나요?', desktop: '적어 둔 화분을 「함께」로 가져갈 수 있어요', service: '적어 둔 화분을 파일로 내려받을 수 있어요' },
]
</script>

<template>
  <section class="hero">
    <h1>화분은 말을 못 해요.<br>그래서 저희가 물 줄 날을 챙겨요.</h1>
    <p>두잎상회는 화분 물 주기를 돕는 도구 두 가지를 만들어요. 혼자 키우면 <b>물당번 수첩</b>, 여럿이 키우면 <b>물당번 함께</b>예요.</p>
  </section>

  <section class="pick" aria-labelledby="pick-title" data-growth="home-pick">
    <h2 id="pick-title">어느 쪽이 맞을까요?</h2>
    <table>
      <thead>
        <tr>
          <td></td>
          <th scope="col"><span class="pot" aria-hidden="true"><i></i></span>물당번 수첩<small>컴퓨터에 설치</small></th>
          <th scope="col"><span class="pot" aria-hidden="true"><i></i><i></i><i></i></span>물당번 함께<small>웹에서 바로</small></th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="r in rows" :key="r.ask"><th scope="row">{{ r.ask }}</th><td>{{ r.desktop }}</td><td>{{ r.service }}</td></tr>
      </tbody>
      <tfoot>
        <tr>
          <td></td>
          <td><Start product="desktop" name="home-desktop" plain /></td>
          <td><Start product="service" name="home-service" from="site-home" /></td>
        </tr>
      </tfoot>
    </table>
  </section>

  <section class="fresh" aria-labelledby="posts-title" data-growth="home-posts">
    <h2 id="posts-title">새로 쓴 글</h2>
    <PostList :limit="5" />
  </section>
</template>
