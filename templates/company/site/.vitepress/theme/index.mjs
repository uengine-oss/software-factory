// 두잎상회 홈페이지의 겉모습 — VitePress 의 기본 겉모습을 쓰지 않고 직접 만든다.
import Layout from './Layout.vue'
import Download from './components/Download.vue'
import './style.css'

export default {
  Layout,
  enhanceApp({ app, router }) {
    app.component('Download', Download) // 글(마크다운) 안에서 <Download /> 로 쓴다
    // 다른 쪽으로 갈 때는 새로 연다. 방문 기록 수집이 「어느 화면인지」를 쪽을 열 때 한 번 읽기 때문이다.
    if (import.meta.env.SSR) return
    router.onBeforeRouteChange = (to) => {
      if (new URL(to, location.href).pathname === location.pathname) return
      location.assign(to)
      return false
    }
  },
}
