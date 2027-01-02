# 물당번 기업용

회사가 자기 서버에 설치하는 화분 관리 서버. Java 17 · Spring Boot · Thymeleaf · PostgreSQL. 두잎상회와 물당번은 배우기 위해 지어낸 회사와 제품이다. 구조와 역할은 README.md 에 있다.

## 명령

```bash
./mvnw -q test                          # 시험. 끝내기 전에 꼭 돌린다
./mvnw -q test -Dtest=WorkOrderTest     # 하나만
PORT=4321 ./mvnw -q spring-boot:run     # 켜기. 적지 않으면 4320
java tools/Release.java <버전>            # 설치 묶음. CHANGELOG.md 에 그 버전의 절이 먼저 있어야 한다
```

켜 보고 나면 직접 켠 것을 끈다. `data/` · `target/` · `dist/` 는 커밋하지 않는다.

## 지킬 것

- **규칙은 `rule` 에.** 업무 판단은 `muldang.rule` 에 자바만으로 적고, 시험을 먼저 더한다. 스프링을 부르면 `RulesTest` 가 잡는다.
- **권한은 `rule/Actor` 와 `rule/WorkOrder` 에서만 정한다.** 화면에서 단추를 감추는 것은 권한이 아니다. 주소를 더하면 `WhoCanDoWhatTest` 의 표에도 더한다.
- 볼 수 없는 것은 `NotVisible`(404), 볼 수는 있지만 못 하는 것은 `NotAllowed`.
- 바꾸는 일에는 `AuditLog.write` 를 같은 트랜잭션에서 부른다. 감사 기록을 고치거나 지우는 길을 만들지 않는다.
- **표는 `db/migration` 에 새 번호의 파일로만 바꾼다.** 이미 내보낸 `V1` · `V2` 는 고치지 않는다. H2 와 PostgreSQL 에서 함께 도는 SQL 만 쓰고, 옛 자료가 살아남는지 `UpgradeTest` 에 더한다.
- 화면의 글은 `th:text` 로만 끼운다. `th:utext`, `<script>`, `style=` 는 쓰지 않는다. 보안 머리말이 막는다.
- 보내는 양식은 `th:action` 으로 적는다. 그래야 다른 사이트에서 보낸 것과 가려진다.
- 연습용 계정과 H2 는 `learn` 에서만 쓴다. 설치하는 쪽에 기본 계정이나 비밀번호를 넣지 않는다.
- `plants.csv` 의 꼴은 「물당번 함께」와의 약속이다. 여기서만 바꾸지 않는다.
- 쓰는 사람에게 달라지는 것은 `CHANGELOG.md` 에 적는다. 설치하는 법이 달라지면 `bundle/INSTALL.md` 도 고친다.
- 방문이나 쓰는 모습을 모으지 않는다.
- 새 버전을 어디에 올리는 것은 사람이 한다.

## 화면

- 글은 짧게, 「합니다」체로. 색과 꼴은 `static/app.css` 한 파일에 있다.
- 표의 칸에는 `data-label` 을 적는다. 폭이 좁으면 그 이름이 앞에 보인다. 폭 390 과 1280 에서 옆으로 넘치지 않는지 본다.
