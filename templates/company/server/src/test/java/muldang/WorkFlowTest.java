package muldang;

import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.not;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.flash;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.redirectedUrl;

import java.time.Duration;
import java.time.LocalDate;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import muldang.rule.Actor;
import muldang.rule.CareKind;
import muldang.rule.Role;
import org.junit.jupiter.api.Test;

/** 지시부터 승인까지를 화면으로 한 바퀴 돌고, 남는 것을 본다. */
class WorkFlowTest extends CompanyTest {
    @Test
    void 지시하고_보고하고_승인하면_다음_날짜가_정해지고_모두_기록에_남는다() throws Exception {
        open(manager, "/").andExpect(content().string(containsString("로비 몬스테라")));
        press(manager, "/work", "plan", planOf(plant), "worker", worker.id(), "dueOn", TODAY).andExpect(flash().attributeExists("done"));
        long id = sql.queryForObject("select id from work_orders", Long.class);
        press(worker, "/work/" + id + "/report", "doneOn", TODAY, "note", "잎이 처짐").andExpect(redirectedUrl("/work/" + id));
        assertEquals(TODAY.minusDays(7), lastDone(), "승인 전에는 바뀌지 않는다");
        open(manager, "/approvals").andExpect(content().string(containsString("잎이 처짐")));
        press(manager, "/work/" + id + "/approve").andExpect(redirectedUrl("/approvals"));

        assertEquals(TODAY, lastDone());
        assertEquals(List.of("작업 지시 나래", "완료 보고 다온", "작업 승인 나래"),
            sql.queryForList("select action || ' ' || actor_name from audit_log where target like ? order by id", String.class, "작업 " + id + " ·%"));
        open(worker, "/work/" + id).andExpect(content().string(containsString("작업 승인")));
        // 승인한 뒤에는 그 화분에 다시 지시할 수 있다
        issued();
    }

    @Test
    void 되돌리면_담당자에게_이유가_보이고_날짜는_그대로다() throws Exception {
        long id = reported();
        press(manager, "/work/" + id + "/send-back", "reason", "").andExpect(flash().attribute("problem", "작업을 되돌리거나 취소하는 이유를 입력해 주세요."));
        press(manager, "/work/" + id + "/send-back", "reason", "흙이 말라 있음").andExpect(flash().attributeExists("done"));
        open(worker, "/work/" + id).andExpect(content().string(containsString("흙이 말라 있음")))
            .andExpect(content().string(containsString("완료 보고</button>")));
        assertEquals(TODAY.minusDays(7), lastDone());
    }

    @Test
    void 자기가_보고한_작업은_승인하지_못하고_다른_책임자가_승인한다() throws Exception {
        long id = desk.issue(admin, planOf(plant), manager.id(), TODAY);
        desk.report(manager, id, TODAY, "");
        press(manager, "/work/" + id + "/approve").andExpect(flash().attribute("problem", containsString("다른 관리 책임자나 관리자")));
        assertEquals("REPORTED", statusOf(id));
        press(admin, "/work/" + id + "/approve").andExpect(flash().attributeExists("done"));
        assertEquals("APPROVED", statusOf(id));
    }

    @Test
    void 둘이_함께_지시해도_작업은_하나다() throws Exception {
        long plan = planOf(plant);
        assertEquals(1, together(() -> desk.issue(manager, plan, worker.id(), TODAY), () -> desk.issue(admin, plan, coworker.id(), TODAY)));
        assertEquals(1, countOf("work_orders"));
    }

    @Test
    void 둘이_함께_승인해도_한_번만_된다() throws Exception {
        long id = reported();
        Callable<Long> byManager = () -> approve(manager, id);
        Callable<Long> byAdmin = () -> approve(admin, id);
        assertEquals(1, together(byManager, byAdmin));
        assertEquals(1, sql.queryForObject("select count(*) from audit_log where action = '작업 승인'", Long.class));
    }

    @Test
    void 이미_지시한_화분에는_다시_지시하지_못하고_취소하면_다시_할_수_있다() throws Exception {
        long id = issued();
        press(manager, "/work", "plan", planOf(plant), "worker", worker.id(), "dueOn", TODAY)
            .andExpect(flash().attribute("problem", containsString("이미 지시한 작업")));
        press(manager, "/work/" + id + "/cancel", "reason", "화분을 옮김");
        assertEquals("CANCELLED", statusOf(id));
        assertEquals(TODAY.minusDays(7), lastDone());
        issued();
    }

    @Test
    void 담당이_정해진_것만_한꺼번에_지시한다() throws Exception {
        book.setPlan(manager, plant.getId(), CareKind.WATER, 7, worker.id());
        book.setPlan(manager, plant.getId(), CareKind.PRUNE, 30, null);
        press(manager, "/work/issue-due").andExpect(flash().attribute("done", "1건을 지시했습니다."));
        press(manager, "/work/issue-due").andExpect(flash().attribute("done", containsString("담당자를 먼저 정해 주세요")));
        assertEquals(1, countOf("work_orders"));
    }

    @Test
    void 기한이_지나면_현황판에_나온다() throws Exception {
        issued();
        open(manager, "/work?state=late").andExpect(content().string(not(containsString("로비 몬스테라"))));
        wait(Duration.ofDays(1));
        open(manager, "/work?state=late").andExpect(content().string(containsString("로비 몬스테라")));
        open(worker, "/").andExpect(content().string(containsString("기한 지남")));
    }

    @Test
    void 현황을_엑셀로_여는_파일로_받고_적은_글은_수식이_되지_않는다() throws Exception {
        long id = issued();
        desk.report(worker, id, TODAY, "=HYPERLINK(\"http://x\")");
        String csv = new String(open(manager, "/report.csv?from=2027-01-01&to=2027-01-31").andReturn().getResponse().getContentAsByteArray(), "UTF-8");
        assertTrue(csv.startsWith("\uFEFF"));
        assertTrue(csv.contains("\"'=HYPERLINK"), csv);
    }

    @Test
    void 열린_작업이_있는_사람은_다른_부서로_옮기거나_쓰지_못하게_할_수_없다() throws Exception {
        issued();
        press(admin, "/people/" + worker.id() + "/place", "role", "WORKER", "department", facility.getId(), "active", true)
            .andExpect(redirectedUrl("/people")).andExpect(flash().attribute("problem", containsString("진행 중인 작업이 1건")));
        press(admin, "/people/" + coworker.id() + "/place", "role", "WORKER", "department", facility.getId(), "active", true)
            .andExpect(flash().attributeExists("done"));
    }

    @Test
    void 마지막_관리자는_그만두지_못한다() throws Exception {
        press(admin, "/people/" + admin.id() + "/place", "role", "WORKER", "department", office.getId(), "active", true)
            .andExpect(flash().attribute("problem", containsString("관리자가 한 명도 남지 않아")));
        join("admin2", "새솔", Role.ADMIN, null);
        press(admin, "/people/" + admin.id() + "/place", "role", "WORKER", "department", office.getId(), "active", true)
            .andExpect(flash().attributeExists("done"));
    }

    private Long approve(Actor who, long id) {
        desk.approve(who, id);
        return id;
    }

    private LocalDate lastDone() {
        return book.plansOf(admin, plant.getId()).get(0).lastDone();
    }

    private String statusOf(long id) {
        return sql.queryForObject("select status from work_orders where id = ?", String.class, id);
    }

    /** 두 일을 같은 때에 시작해 몇 개가 되었는지 센다. */
    @SafeVarargs
    private static int together(Callable<Long>... jobs) throws Exception {
        CyclicBarrier start = new CyclicBarrier(jobs.length);
        ExecutorService hands = Executors.newFixedThreadPool(jobs.length);
        try {
            List<Future<Long>> results = List.of(jobs).stream().map(job -> hands.submit(() -> {
                start.await();
                return job.call();
            })).toList();
            int done = 0;
            for (Future<Long> result : results) {
                try {
                    result.get();
                    done++;
                } catch (java.util.concurrent.ExecutionException e) {
                    // 늦은 쪽은 거절된다
                }
            }
            return done;
        } finally {
            hands.shutdownNow();
        }
    }
}
