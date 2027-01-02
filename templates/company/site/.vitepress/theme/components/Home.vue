<script setup>
import PostList from './PostList.vue'
import Start from './Start.vue'

const rows = [
  { ask: '누가 쓰나요?', server: '부서가 여럿인 회사', service: '가족이나 작은 사무실에서 함께 화분을 돌보는 사람들' },
  { ask: '자료는 어디에 저장하나요?', server: '회사 서버에만 저장해요', service: '물당번 함께에 저장해요. 가입이 필요해요' },
  { ask: '화분 관리 작업은 어떻게 나누나요?', server: '작업을 지시하고 승인해요', service: '차례로 당번을 맡아요' },
  { ask: '어떻게 시작하나요?', server: '서버 담당자가 설치해요', service: '가입하면 바로 써요' },
  { ask: '다른 제품으로 화분 목록을 옮길 수 있나요?', server: '부서의 화분 목록을 물당번 함께로 옮길 수 있어요', service: '화분 목록을 물당번 기업용으로 옮길 수 있어요' },
]
</script>

<template>
  <section class="hero">
    <h1>화분마다 물 줄 날을 챙기고,<br>여럿이 나눠 돌봐요.</h1>
    <p>가족이나 사무실 동료와 화분을 돌볼 때, 오늘 누가 물을 줄지 함께 확인해 보세요. 두잎상회는 화분 물 주기를 돕는 제품 두 가지를 만들어요. 집이나 작은 사무실에서 당번을 나누려면 <b>물당번 함께</b>를, 부서가 여럿인 회사에서 작업을 지시하고 승인하려면 <b>물당번 기업용</b>을 쓰세요.</p>
  </section>

  <section class="pick" aria-labelledby="pick-title" data-growth="home-pick">
    <h2 id="pick-title">우리에게 맞는 제품을 골라 보세요</h2>
    <table>
      <thead>
        <tr>
          <td></td>
          <th scope="col"><span class="pot" aria-hidden="true"><i></i><i></i><i></i><i></i></span>물당번 기업용<small>회사 서버에 설치해요</small></th>
          <th scope="col"><span class="pot" aria-hidden="true"><i></i><i></i></span>물당번 함께<small>가입하면 웹에서 바로 써요</small></th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="r in rows" :key="r.ask"><th scope="row">{{ r.ask }}</th><td>{{ r.server }}</td><td>{{ r.service }}</td></tr>
      </tbody>
      <tfoot>
        <tr>
          <td></td>
          <td><Start product="server" name="home-server" plain /></td>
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
