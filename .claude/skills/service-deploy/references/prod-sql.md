# 운영 DB에 SQL 적용하기

운영 DB는 사람이 관리한다. 에이전트는 **검토한 SQL 파일**을 만들고 시험한다. 실행은 사람이 승인한 뒤, 사람이 로그인해 둔 브라우저에서 한다.

## 규칙

1. **파일로만.** SQL은 저장소의 마이그레이션 폴더에 번호를 붙인 파일로 만든다. 대화창에 붙여 넣은 문장은 실행하지 않는다.
2. **일회용 DB에서 두 번.** 기준 스키마를 적용한 일회용 DB에서 전달할 파일을 **두 번** 실행한다(두 번째도 오류가 없어야 한다 = 다시 실행해도 안전). 끝나면 컨테이너를 지운다.
   ```bash
   bash "$CLAUDE_PROJECT_DIR/.claude/skills/service-deploy/scripts/test-prod-sql.sh" <기준 스키마 폴더> <out-dir>/prod-core.sql
   ```
   기준 스키마는 운영과 다를 수 있다. 시험을 통과해도 아래 열·enum 확인은 따로 한다.
3. **먼저 빈 실행(dry run).** 사람이 쓰는 브라우저에서 편집기에 SQL을 채우기만 하고 실행하지 않은 화면을 보여 준다.
4. **매번 사람의 승인.** SQL이 무엇을 하는지, 기존 테이블·함수를 바꾸는지, 되돌릴 때 쓸 파일이 무엇인지 설명하고 승인을 받는다. 승인은 해당 파일의 한 번 실행에만 유효하다.
5. **사람이 로그인한 브라우저로.** 에이전트는 운영 DB 비밀번호나 서비스 키를 쓰지 않는다. 사람이 운영 DB 콘솔에 로그인해 둔 크롬(원격 디버깅 포트 `<CHROME_DEBUG_PORT>`)에 **내 탭을 하나 열어** 실행하고, 결과와 화면을 남긴 뒤 **내가 연 탭만 닫는다.** 다른 세션도 그 크롬을 쓰면 먼저 알린다.
6. **코드보다 먼저.** 코드가 새 열·새 테이블을 쓰면 SQL을 먼저 적용받고 코드를 푸시한다.

```bash
# 3) 빈 실행: 편집기에 채우기만 하고 화면을 남긴다
CHROME_DEBUG_PORT=<CHROME_DEBUG_PORT> python3 "$CLAUDE_PROJECT_DIR/.claude/tools/run_prod_sql.py" <out-dir>/prod-core.sql <YOUR_DB_PROJECT_REF> --dry
# 4) 사람이 승인한 뒤에만
CHROME_DEBUG_PORT=<CHROME_DEBUG_PORT> python3 "$CLAUDE_PROJECT_DIR/.claude/tools/run_prod_sql.py" <out-dir>/prod-core.sql <YOUR_DB_PROJECT_REF> --approved
```

`run_prod_sql.py`는 Supabase 대시보드의 SQL 편집기를 다루도록 만들어졌다. 다른 DB 콘솔을 쓰면 해당 부분만 바꾸고 위 규칙은 유지한다.
사람이 직접 SQL 편집기에 붙여 넣어 실행할 때도 같은 규칙을 따른다(파일 · 두 번 시험 · 승인).

## 어떤 SQL을 전달하는가

- 운영에 무엇이 적용돼 있는지 먼저 묻는다. 마이그레이션 기록 테이블이 있으면 사람에게 조회를 요청한다: `select name from <migrations_table> order by 1;`
- 이미 적용된 파일 뒤에 정렬되는 파일만 모아 하나로 전달한다. 새 SQL에는 이미 적용된 파일 **뒤에** 정렬되는 번호를 붙인다. 앞에 끼워 넣으면 증분 적용에서 빠진다.
- 설치용 마이그레이션 스크립트(빈 DB를 만드는 것)는 운영에 쓰지 않는다.
- 실행 조건이 있는 문장(예: 첫 배포에서만, 특정 확장이 있을 때만)은 별도 파일로 만들고, 파일 맨 앞에 "이 조회가 참일 때만 실행" 쿼리를 적는다.
- **기존 테이블·함수를 바꾸는 문장**(`alter table <공용 테이블>`, `create or replace function`, 트리거)은 따로 짚어 보고한다. 같은 DB를 쓰는 다른 제품도 영향을 받는다.
- SQL 편집기에서는 psql 메타 명령(`\if`, `\gset`)을 쓸 수 없다. 단일 테넌트용 문장(`where id = 'localhost'` 등)은 뺀다.
- 되돌리는 SQL을 따로 만든다. 코드를 되돌려도 적용된 스키마와 마이그레이션 기록은 남는다.

## 운영에 해당 열·값이 있는가

운영 DB에는 마이그레이션이 일부만 적용돼 있을 수 있다. 쿼리가 선택한 열 중 하나라도 없으면 요청 전체가 500 오류로 실패한다. `/health`는 `select 1`만 확인하므로 이 문제가 드러나지 않는다.

**열.** 서비스 SQL이 읽는 열을 **전부** 모아 아래 형식으로 사람에게 조회를 요청한다. 빠진 열은 해당 마이그레이션 원본에서 SQL을 만든다.

```sql
select expected.column_name as missing_column
from unnest(array['col_a','col_b']) as expected(column_name)
where not exists (select 1 from information_schema.columns c
  where c.table_schema='public' and c.table_name='<table>' and c.column_name=expected.column_name);
```

**enum.** enum 값은 운영과 다를 수 있다. enum 비교 하나로 쿼리 전체가 실패할 수 있다. 서비스 SQL이 enum 열과 비교하는 문자열 값을 모아(`grep -rhoE "status[^']*'[A-Z_]+'"`), 로그인한 세션으로 운영 REST(예: PostgREST `/<table>?select=<col>&<col>=eq.<값>&limit=1`)에 보낸다. 22P02면 없는 값이므로 해당 부분은 `::text`로 비교한다.

## 새 테이블의 접근 정책

SQL 편집기가 새 테이블에 「RLS 없이 만든다」 같은 경고를 띄우면, 그대로 둘 경우 공개 키(anon·authenticated)로 읽힐 수 있다는 뜻이다.
옆 테이블과 같은 정책을 **SQL 파일 안에** 넣는다(예: `alter table <t> enable row level security;`, 서버만 접근하면 정책 0개). 실행 뒤 `select relname, relrowsecurity from pg_class where relname = '<t>';`로 확인한다.
도구가 경고 창에서 무엇을 눌렀는지(검토한 SQL 그대로 실행) 결과와 함께 보고한다.