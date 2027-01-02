# 학습용 회사 — 두잎상회

배우기 위해 지어낸 작은 회사입니다. 화분에 물 줄 날을 챙기는 「물당번」을 만들고, 팔고, 고칩니다. 실제 회사 · 고객 · 방문 기록은 들어 있지 않습니다.

| 폴더 | 무엇 | 켜면 생기는 저장소 | 약칭 |
|---|---|---|---|
| `desktop/` | 물당번 수첩 — 혼자 쓰는 설치형 제품(Java) | `company/desktop` | `sample-desktop` |
| `service/` | 물당번 함께 — 여럿이 쓰는 온라인 서비스(Node.js) | `company/service` | `sample-service` |
| `site/` | 두잎상회 홈페이지 — 두 제품의 소개 · 블로그 · 변경 소식 · 튜토리얼(Vue 3) | `company/site` | `sample-site` |
| `contracts/` | 셋과 공장이 함께 쓰는 자료의 꼴 · 예시 · 검사기 | 만들지 않음 | |

`company.json` 이 셋의 이름 · 명령 · 포트와, 루프가 어느 저장소의 반응을 읽어 어느 사이트에 알리는지를 적은 목록입니다.

여기는 **원본**입니다. 켜면 설치 폴더의 `company/` 아래에 저장소 셋으로 복사되고, 연습은 그 사본에서 합니다.

```bash
bash install/setup.sh company          # 지금 상태와 켜는 데 필요한 것
bash install/setup.sh company on       # 저장소 셋을 만들고 보드에 등록
bash install/setup.sh company open     # 서비스 · 웹사이트 · 수집기를 켬
bash install/setup.sh company off      # 보드에서 빼고 멈춤(폴더는 지우지 않음)
```

세 제품은 화분 목록 파일 `plants.csv` 로 이어집니다. 수첩에서 내보낸 파일을 「함께」가 가져오고, 「함께」에서 내려받은 파일을 수첩이 엽니다.
