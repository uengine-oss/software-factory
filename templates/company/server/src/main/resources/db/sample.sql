-- 배울 때만 넣는 연습용 자료. 이름은 모두 지어냈다. 비밀번호는 Sample 이 무작위로 정해 넣는다.
insert into departments (name) values ('총무팀'), ('시설팀'), ('연구소');
insert into buildings (name) values ('본관'), ('별관'), ('온실');

insert into members (login_id, name, password_hash, role, department_id, active, must_change_password, failed_logins, session_stamp)
select v.login_id, v.name, 'sample', v.role, (select id from departments d where d.name = v.department), true, false, 0, 0
from (values
  ('admin',    '가람', 'ADMIN',   null),
  ('manager',  '나래', 'MANAGER', '총무팀'),
  ('worker',   '다온', 'WORKER',  '총무팀'),
  ('worker2',  '라온', 'WORKER',  '총무팀'),
  ('manager2', '마루', 'MANAGER', '시설팀'),
  ('worker3',  '바다', 'WORKER',  '시설팀'),
  ('manager3', '새솔', 'MANAGER', '연구소')
) as v (login_id, name, role, department);

insert into plants (name, building_id, floor, department_id, retired)
select v.name, (select id from buildings b where b.name = v.building), v.floor, (select id from departments d where d.name = v.department), false
from (values
  ('로비 몬스테라',     '본관', '1층', '총무팀'),
  ('로비 행운목',       '본관', '1층', '총무팀'),
  ('회의실 고무나무',   '본관', '3층', '총무팀'),
  ('임원실 난초',       '본관', '5층', '총무팀'),
  ('휴게실 스킨답서스', '본관', '2층', '총무팀'),
  ('옥상 화단 동쪽',    '본관', '옥상', '시설팀'),
  ('옥상 화단 서쪽',    '본관', '옥상', '시설팀'),
  ('정문 소나무',       '별관', '바깥', '시설팀'),
  ('주차장 회양목',     '별관', '바깥', '시설팀'),
  ('시험 재배 1번',     '온실', '1층', '연구소'),
  ('시험 재배 2번',     '온실', '1층', '연구소')
) as v (name, building, floor, department);

-- 며칠마다 · 며칠 전에 했나 · 담당
insert into care_plans (plant_id, kind, every_days, last_done, worker_id)
select (select id from plants p where p.name = v.plant), v.kind, v.every_days, dateadd(day, -v.ago, current_date),
       (select id from members m where m.login_id = v.worker)
from (values
  ('로비 몬스테라',     'WATER',     7,   9,  'worker'),
  ('로비 행운목',       'WATER',     10,  12, 'worker'),
  ('회의실 고무나무',   'WATER',     10,  10, 'worker2'),
  ('회의실 고무나무',   'FERTILIZE', 90,  40, 'worker2'),
  ('임원실 난초',       'WATER',     14,  15, 'worker2'),
  ('임원실 난초',       'REPOT',     365, 200, null),
  ('휴게실 스킨답서스', 'WATER',     7,   7,  null),
  ('옥상 화단 동쪽',    'WATER',     3,   4,  'worker3'),
  ('옥상 화단 서쪽',    'WATER',     3,   3,  'worker3'),
  ('옥상 화단 서쪽',    'PRUNE',     30,  31, 'worker3'),
  ('정문 소나무',       'PRUNE',     180, 120, 'worker3'),
  ('주차장 회양목',     'PRUNE',     90,  95, null),
  ('시험 재배 1번',     'WATER',     2,   1,  'manager3'),
  ('시험 재배 2번',     'WATER',     2,   2,  'manager3')
) as v (plant, kind, every_days, ago, worker);

-- 며칠 전에 지시 · 기한까지 며칠 · 상태 · 며칠 전에 완료
insert into work_orders (plan_id, department_id, worker_id, issued_by, issued_on, due_on, status, done_on, note, reported_by, reason, open_plan_id, version)
select c.id, p.department_id, w.id, b.id, dateadd(day, -v.issued, current_date), dateadd(day, v.due, current_date), v.status,
       case when v.done is null then null else dateadd(day, -v.done, current_date) end, v.note,
       case when v.done is null then null else w.id end, v.reason,
       case when v.status in ('APPROVED', 'CANCELLED') then null else c.id end, 0
from (values
  ('로비 몬스테라',   'WATER', 'worker',  'manager',  2,  0,  'REPORTED', 0,    '겉흙이 말라 듬뿍 주었습니다.', ''),
  ('로비 행운목',     'WATER', 'worker',  'manager',  3,  -1, 'ISSUED',   null, '', ''),
  ('임원실 난초',     'WATER', 'worker2', 'manager',  1,  1,  'RETURNED', null, '물을 주었습니다.', '받침의 고인 물을 비운 뒤 다시 보고해 주세요.'),
  ('옥상 화단 동쪽',  'WATER', 'worker3', 'manager2', 1,  0,  'REPORTED', 0,    '', ''),
  ('로비 몬스테라',   'WATER', 'worker',  'manager',  10, -9, 'APPROVED', 9,    '', ''),
  ('로비 행운목',     'WATER', 'worker',  'manager',  14, -13, 'APPROVED', 12,  '하루 늦었습니다.', ''),
  ('회의실 고무나무', 'WATER', 'worker2', 'manager',  11, -10, 'APPROVED', 10,  '', ''),
  ('임원실 난초',     'WATER', 'worker2', 'manager',  16, -15, 'APPROVED', 15,  '', ''),
  ('옥상 화단 동쪽',  'WATER', 'worker3', 'manager2', 5,  -4, 'APPROVED', 4,    '', ''),
  ('옥상 화단 서쪽',  'WATER', 'worker3', 'manager2', 4,  -3, 'APPROVED', 3,    '', ''),
  ('옥상 화단 서쪽',  'PRUNE', 'worker3', 'manager2', 33, -31, 'APPROVED', 31,  '', ''),
  ('시험 재배 1번',   'WATER', 'manager3', 'admin',   2,  -1, 'APPROVED', 1,    '', '')
) as v (plant, kind, worker, issuer, issued, due, status, done, note, reason)
join plants p on p.name = v.plant
join care_plans c on c.plant_id = p.id and c.kind = v.kind
join members w on w.login_id = v.worker
join members b on b.login_id = v.issuer;

-- 위의 작업에 맞는 감사 기록. 실제로 쓸 때는 서버가 남긴다
insert into audit_log (at, actor_id, actor_name, action, target, detail)
select least(localtimestamp, dateadd(hour, v.at_hour, cast(case v.step when 1 then o.issued_on else coalesce(o.done_on, o.issued_on) end as timestamp))),
       m.id, m.name, v.action,
       '작업 ' || o.id || ' · ' || p.name || ' ' || case c.kind when 'WATER' then '물 주기' when 'PRUNE' then '가지치기' when 'FERTILIZE' then '비료 주기' else '분갈이' end,
       case v.step when 1 then w.name || ' · 기한 ' || o.due_on when 2 then o.note else o.reason end
from work_orders o
join care_plans c on c.id = o.plan_id join plants p on p.id = c.plant_id join members w on w.id = o.worker_id
join (values
  (1, 9,  '작업 지시',   'ISSUED,REPORTED,RETURNED,APPROVED,CANCELLED'),
  (2, 11, '완료 보고',   'REPORTED,RETURNED,APPROVED'),
  (3, 15, '작업 승인',   'APPROVED'),
  (3, 15, '작업 되돌림', 'RETURNED'),
  (3, 15, '작업 취소',   'CANCELLED')
) as v (step, at_hour, action, statuses) on locate(o.status, v.statuses) > 0
join members m on m.id = case when v.step = 2 then o.worker_id else o.issued_by end
order by o.issued_on, v.step, o.id;
