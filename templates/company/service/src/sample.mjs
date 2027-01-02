// 첫 화면에 보기로 보여 주는 당번표. 실제 모둠의 자료가 아니다.
const DAYS = ['월', '화', '수', '목', '금', '토', '일']

export function sampleRoster() {
  return {
    days: DAYS,
    today: 2,
    plants: [
      { name: '창가 몬스테라', turns: { 0: ['가람', 'done'], 2: ['나래', 'today'], 5: ['다온', 'next'] } },
      { name: '회의실 고무나무', turns: { 1: ['다온', 'done'], 4: ['가람', 'next'] } },
      { name: '책상 위 허브', turns: { 0: ['나래', 'done'], 2: ['가람', 'done'], 4: ['나래', 'next'], 6: ['다온', 'next'] } },
      { name: '입구 산세베리아', turns: { 3: ['나래', 'next'] } },
    ],
  }
}
