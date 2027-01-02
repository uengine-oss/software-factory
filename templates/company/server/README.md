# 물당번 기업용

회사의 화분과 화단을 부서마다 나눠 돌보는 업무용 웹 서버입니다. 회사가 자기 서버에 설치해 씁니다. 두잎상회와 물당번은 배우기 위해 지어낸 회사와 제품입니다.

JDK 17 이상만 있으면 됩니다. Maven 은 처음 부를 때 저절로 내려받고, 데이터베이스는 배울 때 필요 없습니다.

```bash
./mvnw -q spring-boot:run          # http://127.0.0.1:4320 (이 컴퓨터에서만 열립니다)
./mvnw -q test                     # 시험. 브라우저도 데이터베이스도 필요 없습니다
java tools/Release.java 1.2.0      # 새 버전의 설치 묶음. dist/1.2.0/ 에 생깁니다
```

윈도에서는 `./mvnw` 대신 `mvnw.cmd` 를 씁니다. 다른 번호로 켜려면 `PORT=4321` 처럼 환경 변수를 줍니다.

이렇게 켜면 연습용 부서와 계정이 들어 있고, 로그인 화면에 비밀번호가 보입니다. 비밀번호는 컴퓨터마다 다르게 만들어집니다. 자료는 `data/` 에 쌓이므로 처음부터 다시 하려면 서버를 멈추고 `data/` 를 지웁니다.

회사 서버에 설치하는 법은 [설치와 버전 올리기](bundle/INSTALL.md)에 있습니다. 그때는 PostgreSQL 을 쓰고, 연습용 자료도 정해진 계정도 없습니다.

## 무엇을 하나

1. 화분마다 물 주기 · 가지치기 · 비료 주기 · 분갈이의 주기를 정합니다.
2. 날짜가 되면 관리 책임자가 담당자에게 작업을 지시합니다.
3. 담당자가 완료를 보고하고, 책임자가 승인하거나 이유를 적어 되돌립니다.
4. 승인하면 마지막으로 한 날이 바뀌고 다음 날짜가 정해집니다.

| 역할 | 볼 수 있는 것 | 할 수 있는 것 |
|---|---|---|
| 관리자 | 회사 전체, 감사 기록 | 모든 일과 건물 · 부서 · 사용자 |
| 관리 책임자 | 자기 부서 | 화분과 계획, 지시 · 승인 · 취소, 기간별 현황 |
| 담당자 | 자기 부서의 화분, 자기 작업 | 완료 보고 |

- 자기가 보고한 작업은 관리자라도 승인하지 못합니다.
- 볼 수 없는 부서의 것은 「권한이 없다」가 아니라 「없다」고 답합니다.
- 바꾼 일은 모두 감사 기록에 남고, 고치거나 지우는 길이 없습니다.

## 어떻게 생겼나

| 폴더 | 하는 일 |
|---|---|
| `src/main/java/muldang/rule` | **업무 규칙.** 자바만 쓰므로 서버 없이 읽고 시험합니다 |
| `…/org` · `plant` · `work` · `audit` | 규칙에 묻고 저장합니다 |
| `…/security` | 로그인 · 첫 관리자 · API 키 |
| `…/web` · `src/main/resources/templates` | 화면 |
| `…/api` | REST API |
| `src/main/resources/db/migration` | 테이블. 버전마다 파일 하나를 더합니다 |
| `bundle` | 설치 묶음에 들어가는 스크립트 · 설정 예시 · 안내 |

누가 무엇을 할 수 있는지는 `rule/Actor.java` 와 `rule/WorkOrder.java` 두 곳에만 있습니다. 화면과 API 는 같은 곳에 묻습니다.

## API

다른 사내 프로그램은 `/api/v1` 을 부릅니다. 「내 정보」에서 API 키를 만들어 보냅니다. API 키는 만든 사람과 권한이 같고 90일 뒤에 끝납니다. 로그인한 뒤 `/api/docs` 에서 설명서를 보고, `/api/openapi.json` 을 내려받습니다.

```bash
curl -H "Authorization: Bearer $KEY" http://127.0.0.1:4320/api/v1/work-orders
```

## plants.csv

온라인 서비스 「물당번 함께」와 주고받는 화분 목록입니다. 「기업용」의 부서 하나, 「함께」의 모둠 하나가 한 파일입니다. 이 규칙은 두 제품이 함께 지키는 약속이라 여기서만 바꾸면 안 됩니다.

- UTF-8, 첫 줄은 `name,every_days,last_watered`. 화분 200개까지입니다.
- `name` 은 1~40자이고 `=` `+` `-` `@` 로 시작할 수 없습니다. 쉼표나 큰따옴표가 들면 큰따옴표로 감쌉니다.
- `every_days` 는 1~365, `last_watered` 는 `YYYY-MM-DD` 이거나 비어 있습니다.
- 한 행이라도 틀리면 아무것도 가져오지 않고 몇 번째 행이 왜 틀렸는지 알립니다.
- 물 주기만 담깁니다. 물 주기 계획이 없는 화분은 빼고 몇 개를 뺐는지 알립니다. 200개가 넘는 부서는 자르지 않고 내보내지 못한다고 알립니다.

## 시험

시험은 메모리 속의 H2 로 돕니다. 설치하는 곳은 PostgreSQL 이므로, 표나 질의를 바꿨으면 같은 시험을 PostgreSQL 에서도 돌립니다. 날짜가 빈 질의처럼 H2 에서는 되고 PostgreSQL 에서는 안 되는 것이 있습니다.

```bash
docker run -d --rm --name muldang-test-db -p 127.0.0.1:55432:5432 -e POSTGRES_PASSWORD=test postgres:18-alpine
TEST_DB_URL='jdbc:postgresql://127.0.0.1:55432/postgres?user=postgres&password=test' ./mvnw -q test
docker stop muldang-test-db
```

| 시험 | 보는 것 |
|---|---|
| `rule/…` | 업무 규칙과 파일의 꼴 |
| `WhoCanDoWhatTest` | 역할마다 모든 주소를 직접 불러 봅니다 |
| `AttackTest` | 다른 사이트에서 누르기, 비밀번호 맞히기, 남의 API 키, 이상한 값 |
| `UpgradeTest` | 옛 버전의 자료를 새 버전으로 엽니다 |
| `FirstSetupTest` | 막 설치한 서버의 첫 관리자 |

## 새 버전 만들기

1. `CHANGELOG.md` 맨 위에 「## 버전 번호」 절을 더하고 바뀐 점을 적습니다.
2. `java tools/Release.java <버전 번호>` 를 부릅니다. 시험을 지나지 못하면 아무것도 만들지 않습니다.
3. `dist/<버전 번호>/` 에 `muldang-server-<버전>.tar.gz` · `.zip` · `release.json` 이 생깁니다.

어디에도 올리지 않습니다. 공개는 사람이 합니다.

## 잘 안 되면

- **`Failed to validate Maven distribution SHA-256`** — 리눅스에 `unzip` 이 없을 때 납니다. `unzip` 을 설치하고 다시 부릅니다. 그래도 나면 내려받은 파일이 원래와 다른 것이니 쓰지 않습니다.
- **`Port 4320 was already in use`** — 이미 켜져 있습니다. 그 창을 끄거나 `PORT` 를 바꿉니다.
- **`invalid target release: 17`** — 자바가 낮습니다. `java -version` 을 확인합니다.

## 한계

배우기 위한 예제입니다. 사내 계정(SSO) 잇기, 여러 대로 나눠 켜기, 알림 보내기는 없습니다. 밖에 열기 전에 할 일은 [설치와 버전 올리기](bundle/INSTALL.md)의 「사내에 열기」에 있습니다.

Spring Boot 4.2(무료 지원 2027년 12월까지)와 Apache Maven Wrapper(Apache License 2.0)를 씁니다. 라이브러리에 보안 문제가 알려지면 `pom.xml` 의 `spring-boot-starter-parent` 버전을 올리고 시험한 뒤 새 버전을 냅니다.
