# 함께 쓰는 약속

제품 셋, 반응을 모으는 도구, 공장의 루프가 서로 주고받는 자료의 꼴입니다. 한쪽만 고치면 나머지가 어긋나므로, 여기를 고치는 일은 그 자체로 하나의 change 입니다.

```bash
python3 templates/company/contracts/check.py                 # 예시를 모두 검사
python3 templates/company/contracts/check.py <파일>…          # 내 파일을 검사(끝 코드 0 맞음 · 1 틀림)
python3 templates/company/contracts/test_check.py            # 검사기의 시험
```

| 꼴 | 어디에 | 누가 쓰고 누가 읽나 |
|---|---|---|
| `company/1` | `company.json` | 켜는 명령이 읽음 |
| `growth-plan/1` | 저장소마다 `growth.plan.json` | 사람과 change 가 씀 → 화면 · 수집기 · 보고서가 읽음 |
| `growth-event/1` | `<상태 폴더>/growth/<app>/<real\|practice>/<날짜>.jsonl` | 화면이 보냄 → 수집기가 씀 → **보고서 명령만** 읽음 |
| `growth-report/1` | `<상태 폴더>/loop/reports/<번호>.json` | 보고서 명령이 만듦 → 그로스 해킹 실습 도구와 에이전트가 읽음 |
| `loop-proposal/1` | `<상태 폴더>/loop/proposals/<번호>.json` | 에이전트가 씀 → 그로스 해킹 실습 도구가 검사해 승인 요청으로 올림 |
| `promo-draft/1` | 웹사이트 저장소의 `promo/<기능>.json` | 에이전트가 씀 → 웹사이트의 시험이 검사 |
| `loop-ledger/1` | `<상태 폴더>/loop/ledger.jsonl` | 그로스 해킹 실습 도구(`loop.py`)가 덧붙임 |
| `release/1` | 설치형 제품(`server`)의 `dist/<버전>/release.json` | 새 버전 명령이 만듦 → 웹사이트의 내려받기 안내가 읽음 |

상태 폴더는 `.change-board/`(git 에 들어가지 않음)입니다.

## 켤 때 받는 것

`company open` 이 `company.json` 의 `start` 를 부르면서 환경 변수로 알려 줍니다.

| 이름 | 뜻 | 쓰는 제품 |
|---|---|---|
| `PORT` | 들을 포트. 없으면 `company.json` 의 번호(기업용 4320 · 함께 4330 · 홈페이지 4340) | 셋 모두 |
| `SERVICE_URL` · `SITE_URL` | 함께와 홈페이지의 주소. 비어 있으면 그 링크를 보이지 않는다 | 서로를 가리키는 링크가 있는 제품 |
| `GROWTH_TO` | 반응을 보낼 수집기 주소. 비어 있으면 모으지 않는다 | 함께 · 홈페이지 |

- 설정을 따로 바꾸지 않으면 `127.0.0.1` 에서만 듣고, `GET /` 에 답하면 켜진 것으로 봅니다. 로그인 화면으로 보내도 됩니다.
- **「기업용」은 고객사 서버에서 도는 제품이라 반응을 모으지 않고, 쓰는 사람과 화분에 관한 것을 바깥으로 보내지 않습니다.** 그래서 `GROWTH_TO` 를 받아도 쓰지 않습니다.
- 배울 때 「기업용」은 H2 로 켜지고 따로 깔 데이터베이스가 없습니다. 실제로 설치할 때는 PostgreSQL 을 씁니다.

## 화면이 부르는 것

제품 코드는 아래 넷과 `data-growth` 이름만 압니다. 어느 도구가 모으는지는 모릅니다.

```html
<meta name="growth" data-app="service" data-to="http://127.0.0.1:4350" data-page="signup" data-experiments="signup-steps">
<script src="/public/growth.js" defer></script>
<button data-growth="signup-next">다음</button>
```

| 부르는 것 | 하는 일 |
|---|---|
| `growth.init()` | `<meta name="growth">` 를 읽고 시작한다. 처음 온 사람에게 동의를 묻는다. 돌려주는 값은 `off` · `ask` · `yes` · `no` |
| `growth.variant('signup-steps')` | 보여 줄 안 `'A'` 또는 `'B'`. 동의한 사람이 시험 화면을 볼 때만 「보았다」고 적는다 |
| `growth.goal('signup-done')` | 목표를 마쳤다고 적는다 |
| `growth.forget()` | 내 기록을 지우고 그만 모은다 |

- `data-to` 가 비어 있거나 브라우저가 추적 거부 신호(GPC)를 보내면 `off` 다. 묻지도 보내지도 않는다. **인터넷에 게시하는 빌드는 늘 비워 둔다.** 게시한 사이트에는 받을 서버가 없고, 방문자 브라우저의 `127.0.0.1` 은 방문자 자신의 컴퓨터다.
- 동의하지 않은 사람은 늘 `A` 를 보고, 세지 않는다. 시험 화면을 연 채로 동의한 사람도 그 시험에서는 계속 `A` 이고 세지 않는다(이미 한쪽을 보았으므로).
- 동의하기 전에는 수집기에 아무 요청도 보내지 않고 방문자 번호도 만들지 않는다.
- 안은 방문자 번호와 시험 이름으로 정한다. 다시 와도 같은 안을 본다.
- 쪽을 새로 열지 않고 화면만 바꾸는 사이트는 `<meta>` 의 `data-page` 를 고친 뒤 `growth.init()` 을 다시 부른다. 여러 번 불러도 된다.

## POST /collect v1

`growth-event/1` 의 배열을 `text/plain` 으로 보냅니다(다른 포트로도 사전 확인 요청 없이 갑니다). 한 번에 500개 · 200KB 까지입니다.

| 종류 | 함께 보내는 것 |
|---|---|
| `scroll` | `page` `width` `depth`. 열자마자 보내는 줄에는 `rows` `boxes` 와, 있으면 `from` |
| `move` | `page` `width` `cells` `on` |
| `click` | `page` `width` `cell` `target` |
| `exposure` | `page` `experiment` `variant` |
| `goal` | `page` `goal` |
| `forget` | 없음. 저장하지 않고 그 방문자의 줄을 모두 지운다 |

| 답 | 언제 |
|---|---|
| 204 | 받음. 목록에 없는 이름이 든 줄은 버리고 수만 센다(`dropped.unknownName`) |
| 400 | 꼴이 틀림. 아무것도 저장하지 않는다 |
| 403 | 허락한 주소(Origin)가 아님 |
| 413 | 너무 큼 |

- **이름은 `growth.plan.json` 에 적힌 것만 받는다.** 화면 · 단추 · 목표 · 시험 · 온 곳이 모두 그렇다. 누군가 요청을 꾸며 글을 넣어도 기록에 남지 않고, 에이전트가 읽는 보고서에도 나오지 않는다.
- 온 곳(`from`)만 모르는 이름이면 줄은 남기고 온 곳만 지운다. 보고서에서는 「그 밖」(`other`)으로 센다.
- 단추의 이름은 목록의 어느 화면에 있든 받는다. 보고서에는 그 화면의 목록에 있는 것만 나온다.
- 버린 수는 기록 폴더의 `dropped.json` 에 날짜마다 적는다. `unknownName` 은 모르는 이름, `tooMany` 는 너무 커서 받지 않은 요청의 수다.
- 때는 수집기의 시계로 적는다. IP · 브라우저 이름 · 앞 페이지 주소는 받아도 적지 않는다.
- 수집기는 `127.0.0.1` 에서만 듣는다. `localhost` 로 연 화면은 다른 주소로 보아 403 이다. 화면의 주소는 `127.0.0.1` 로 알린다.
- `GET /health` 는 켜져 있으면 200 이다.

## 읽는 명령

```bash
node change-board/growth/growth.mjs serve --plan service=<파일> --plan site=<파일> --origin service=http://127.0.0.1:4330 --origin site=http://127.0.0.1:4340
node change-board/growth/growth.mjs report --app service --source practice        # growth-report/1 (JSON)
node change-board/growth/growth.mjs report --app service --since 2027-01-05 --full # 그날부터, 결과 화면이 그릴 것까지
node change-board/growth/growth.mjs screens --app service --url http://127.0.0.1:4330   # 결과 화면의 바탕이 될 제품 화면(로그인하지 않은 것)
node change-board/growth/growth.mjs practice --app service --people 2400 --seed 7  # 연습용 기록 만들기(practice/ 에만)
node change-board/growth/growth.mjs need --baseline 0.20 --lift 0.07               # 한 안에 필요한 사람 수
node change-board/growth/growth.mjs judge --a 598,122 --b 606,164 --need 575 --days 14            # 시험의 두 화면
node change-board/growth/growth.mjs judge --before 612,104 --after 41,9 --need 575 --days 3       # 시험 없이 바꾼 것의 앞뒤
node change-board/growth/growth.mjs wipe --app service --source practice           # 그 기록을 모두 지움
```

- `--source` 를 적지 않으면 `real` 입니다. `wipe` 는 꼭 적어야 합니다. 둘을 합쳐 읽는 명령은 없습니다.
- `practice` 는 `--days`(기본 14일) · `--from <첫날>` · `--a` · `--b`(두 화면에서 마친 비율)도 받습니다.
- `--full` 은 히트맵의 칸을 모두 내고, 결과 화면이 쓸 세 가지를 더합니다: `path`(단계마다 남은 사람), `journey`(사용자 동선), 히트맵마다의 `spots`(실제 화면 위에 겹칠 누른 자리). 이미 모은 기록을 다시 센 것이고 새로 모으는 것은 없습니다. 에이전트가 읽는 보고서에는 넣지 않으며, 개선안의 근거는 `findings` 뿐입니다. 없어도 약속에 맞습니다.
- 모든 명령에 `--state <폴더>` 를 주면 기록을 다른 곳에 둡니다.

## 언제 결과를 말하나

| 판정 | 뜻 | 근거로 쓸 수 있는 곳 |
|---|---|---|
| `unknown` | 아직 모름 — 정한 사람 수나 날수가 모자람. 비율도 보이지 않음. 판단하기 전에 끝낸 시험(`state` 가 `stopped`)이면 `need` 가 비고 결론 없이 남음 | 더 모으자는 말에만 |
| `broken-split` | 두 화면을 본 사람 수가 반반에서 너무 벗어남 | 기록이 빠진 곳을 찾자는 말에만 |
| `higher` | B 가 나음 | 적용(`apply`)과 더 알아보기(`explore`) |
| `lower` · `no-clear-difference` | A 가 나음 · 차이를 확인하지 못함 | 더 알아보기에만 |
| `seen` | 센 그대로. 히트맵 · 온 곳 · 어디까지 갔나 | 더 알아보기에만(다음 시험의 가설) |

- 필요한 사람 수는 시험을 시작하기 전에 정합니다. 20%가 27%가 되는 차이를 알아보려면 한 안에 575명이 필요합니다.
- 모두 채운 뒤 처음 읽은 결과로 한 번만 정하고 진행 기록에 적습니다(`decided`). 그 뒤에는 그 결과를 보입니다.
- 시험 없이 바꾼 것은 앞뒤를 견줍니다. 앞의 기록은 더 모을 수 없으므로 앞이 적은 만큼 뒤를 더 모읍니다. 앞이 필요한 수의 반도 안 되면 견줄 수 없습니다. 그사이 다른 이유로 달라졌을 수 있다고 늘 함께 적습니다.
- 방문자가 100명이 되지 않는 자리와 온 곳은 항목으로 내지 않습니다.
- 시작한 뒤에 목표나 필요한 수를 바꾸면 그 시험은 읽지 않습니다. 새 이름으로 다시 시작합니다.

에이전트가 쓴 개선안은 `check.py` 의 `proposal_problems()` 를 지나야 합니다. 근거의 숫자가 보고서와 다르거나, 연습용 기록을 실제처럼 적었거나, `higher` 가 아닌데 적용하자고 하면 걸립니다.

## 다른 도구로 바꾸기

이 도구는 배우기 위한 것입니다. 지표가 둘 이상 필요하거나, 세 화면을 비교하고 싶거나, 세션 다시 보기가 필요하거나, 실제 방문자가 오기 시작하면 기능을 더하지 말고 전용 도구로 옮기세요. 바꿀 때 지킬 것은 셋입니다. 지금은 이 약속만 있고 다른 도구에 맞춘 코드는 없습니다.

| 경계 | 그대로 둘 것 | 바꿀 것 |
|---|---|---|
| 화면 | 함수 넷과 `data-growth` 이름 | `growth.js` 의 안 |
| 수집 | — | `/collect` 대신 그 도구의 보내는 길 |
| 읽기 | `growth-report/1` | 그 도구의 결과를 읽어 같은 꼴로 내주는 명령 |

- 가장 단단히 지킬 것은 `growth-report/1` 입니다. 루프와 에이전트는 이것만 읽습니다.
- 사람을 세는 법이 도구마다 다릅니다. 진행 중인 시험은 끝낸 뒤에 바꿉니다.
- 바깥 서비스를 쓰면 방문자 자료가 밖에 저장됩니다. 동의 글과 지우는 날을 다시 정해야 합니다.

## plants.csv

「기업용」과 「함께」가 주고받는 화분 목록입니다. 예시는 `examples/plants.csv` 에 있습니다. 「함께」는 모둠 하나, 「기업용」은 부서 하나가 한 파일입니다.

- UTF-8, 첫 줄은 `name,every_days,last_watered`. 줄바꿈은 `\n` 과 `\r\n` 을 모두 읽고 `\n` 으로 씁니다.
- `name` 은 1~40자이고 줄바꿈이 없습니다. 쉼표나 큰따옴표가 들면 큰따옴표로 감싸고, 안의 큰따옴표는 두 번 적습니다.
- `name` 은 `=` `+` `-` `@` 로 시작할 수 없습니다(표 계산 프로그램이 수식으로 읽습니다).
- `every_days` 는 1~365, `last_watered` 는 `YYYY-MM-DD` 이거나 비어 있습니다.
- 한 파일에 200줄까지 읽습니다. 한 행이라도 틀리면 아무것도 가져오지 않고 몇 번째 행이 왜 틀렸는지 알립니다.
- 물 주기만 오갑니다. 「기업용」에만 있는 것(부서 · 담당자 · 가지치기 같은 다른 관리 계획 · 작업 지시 · 승인 · 감사 기록)은 넣지 않습니다. 칸을 늘리면 「함께」가 읽지 못합니다. 물 주기 계획이 없는 화분은 `every_days` 를 채울 수 없으므로 빼고, 몇 그루를 뺐는지 알립니다.
- 200그루가 넘는 부서는 잘라 내지 않고 내보내지 못한다고 알립니다.
