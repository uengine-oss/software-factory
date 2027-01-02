package muldang.api;

import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.time.LocalDate;
import muldang.rule.Actor;
import muldang.rule.PeriodReport;
import muldang.rule.WorkOrder;
import muldang.rule.WorkStatus;
import muldang.security.Me;
import muldang.work.Reports;
import muldang.work.WorkDesk;
import muldang.work.WorkLine;
import org.springframework.data.domain.PageRequest;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1")
@Tag(name = "작업 지시")
class WorkApi {
    private final WorkDesk desk;
    private final Reports reports;

    WorkApi(WorkDesk desk, Reports reports) {
        this.desk = desk;
        this.reports = reports;
    }

    record NewWork(@NotNull Long planId, Long workerId, @NotNull LocalDate dueOn) {
    }

    record Done(@NotNull LocalDate doneOn, @Size(max = WorkOrder.LONGEST_NOTE) String note) {
    }

    record Reason(@NotBlank @Size(max = WorkOrder.LONGEST_NOTE) String reason) {
    }

    @GetMapping("/work-orders")
    @Operation(summary = "작업 목록", description = "담당자는 자신에게 배정된 작업만 조회할 수 있습니다. status 를 지정하지 않으면 진행 중인 작업만 반환합니다.")
    Rows<WorkLine> list(@Me Actor me, @RequestParam(required = false) WorkStatus status, @RequestParam(required = false) Long departmentId,
                        @RequestParam(defaultValue = "1") int page) {
        return Rows.of(desk.find(me, new WorkDesk.Filter(departmentId, status, false, false),
            PageRequest.of(Math.max(0, page - 1), Rows.MOST)));
    }

    @GetMapping("/work-orders/{id}")
    @Operation(summary = "작업 상세 조회")
    WorkLine one(@Me Actor me, @PathVariable long id) {
        return desk.get(me, id);
    }

    @PostMapping("/work-orders")
    @ResponseStatus(HttpStatus.CREATED)
    @Operation(summary = "작업 지시", description = "workerId 를 지정하지 않으면 관리 계획의 기본 담당자에게 작업을 지시합니다.")
    WorkLine issue(@Me Actor me, @Valid @RequestBody NewWork work) {
        return desk.get(me, desk.issue(me, work.planId(), work.workerId(), work.dueOn()));
    }

    @PostMapping("/work-orders/{id}/report")
    @Operation(summary = "완료 보고", description = "해당 작업의 담당자만 완료를 보고할 수 있습니다.")
    WorkLine report(@Me Actor me, @PathVariable long id, @Valid @RequestBody Done done) {
        desk.report(me, id, done.doneOn(), done.note());
        return desk.get(me, id);
    }

    @PostMapping("/work-orders/{id}/approve")
    @Operation(summary = "승인", description = "직접 보고한 작업은 승인할 수 없습니다.")
    WorkLine approve(@Me Actor me, @PathVariable long id) {
        desk.approve(me, id);
        return desk.get(me, id);
    }

    @PostMapping("/work-orders/{id}/send-back")
    @Operation(summary = "작업 되돌리기")
    WorkLine sendBack(@Me Actor me, @PathVariable long id, @Valid @RequestBody Reason reason) {
        desk.sendBack(me, id, reason.reason());
        return desk.get(me, id);
    }

    @PostMapping("/work-orders/{id}/cancel")
    @Operation(summary = "작업 취소")
    WorkLine cancel(@Me Actor me, @PathVariable long id, @Valid @RequestBody Reason reason) {
        desk.cancel(me, id, reason.reason());
        return desk.get(me, id);
    }

    @GetMapping("/report")
    @Operation(summary = "기간별 현황", description = "조회 기간에 기한이 있는 작업을 부서별로 집계합니다. 한 번에 조회할 수 있는 기간은 최대 1년입니다.")
    PeriodReport report(@Me Actor me, @RequestParam LocalDate from, @RequestParam LocalDate to,
                        @RequestParam(required = false) Long departmentId) {
        return reports.period(me, departmentId, from, to);
    }
}
