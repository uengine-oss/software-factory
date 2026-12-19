#!/bin/bash
# 운영에 넘길 SQL 을 일회용 DB 에서 두 번 돌려 본다. 운영에는 연결하지 않는다.
#   test-prod-sql.sh <schema-dir> <sql 파일>...
# schema-dir: 기준 스키마 SQL 이 있는 폴더. 그 안의 *.sql 을 이름 순으로 적용한다.
#   순서가 따로 있으면 SCHEMA_FILES="init.sql migration.sql init.sql" 처럼 폴더 안 파일 이름을 순서대로 준다
#   (같은 파일을 두 번 적어도 된다 — 앞 단계 오류를 메우려고 다시 적용하는 경우).
# 기준 스키마를 적용한 뒤, 넘긴 파일을 차례로 두 번 실행한다(두 번째도 오류가 없어야 = 다시 돌려도 안전).
# 끝나면 컨테이너를 지운다. 기준 스키마는 운영과 다를 수 있으니 통과가 운영 성공을 보장하지는 않는다.
# PG_IMAGE: 운영과 같은 Postgres 이미지(기본은 Supabase 의 공개 이미지).
set -euo pipefail
IMAGE=${PG_IMAGE:-public.ecr.aws/supabase/postgres:15.8.1.085}
schema=${1:?schema-dir}; shift
[ $# -ge 1 ] || { echo "SQL 파일을 하나 이상 주세요"; exit 2; }
[ -d "$schema" ] || { echo "기준 스키마 폴더가 없습니다: $schema"; exit 2; }
if [ -n "${SCHEMA_FILES:-}" ]; then
  base=(); for f in $SCHEMA_FILES; do base+=("$schema/$f"); done
else
  base=(); while IFS= read -r f; do base+=("$f"); done < <(ls "$schema"/*.sql 2>/dev/null | sort)
fi
[ ${#base[@]} -ge 1 ] || { echo "$schema 에 기준 스키마 *.sql 이 없습니다"; exit 2; }
for f in "${base[@]}" "$@"; do [ -f "$f" ] || { echo "없는 파일: $f"; exit 2; }; done

name=prod-sql-test-$$
trap 'docker rm -f "$name" >/dev/null 2>&1 || true' EXIT
docker run -d --name "$name" -e POSTGRES_PASSWORD=postgres "$IMAGE" >/dev/null

echo "DB 기다리는 중..."
for _ in $(seq 1 60); do
  docker exec "$name" pg_isready -U postgres -h 127.0.0.1 >/dev/null 2>&1 && break
  sleep 2
done
docker exec "$name" pg_isready -U postgres -h 127.0.0.1 >/dev/null

run() { docker exec -i "$name" psql -U postgres -h 127.0.0.1 -d postgres -q "$@" >/dev/null; }

# 기준 스키마는 순서상 앞 단계 오류가 날 수 있어 멈추지 않는다
echo "기준 스키마 적용: ${base[*]}"
for f in "${base[@]}"; do run < "$f" 2>/dev/null || true; done

for round in 1 2; do
  for f in "$@"; do
    echo "[${round}회차] $f"
    run -v ON_ERROR_STOP=1 < "$f"
  done
done
echo "통과: 두 번 실행해도 오류가 없습니다"
