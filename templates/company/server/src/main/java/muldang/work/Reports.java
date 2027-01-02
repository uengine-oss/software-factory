package muldang.work;

import java.time.Clock;
import java.time.LocalDate;
import java.util.List;
import muldang.audit.AuditLog;
import muldang.rule.Actor;
import muldang.rule.NotAllowed;
import muldang.rule.PeriodReport;
import muldang.rule.Role;
import muldang.rule.SheetCsv;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** 기간별 현황과 엑셀로 여는 파일. 관리 책임자는 자기 부서만 본다. */
@Service
@Transactional
public class Reports {
    private final Works works;
    private final AuditLog audit;
    private final Clock clock;

    Reports(Works works, AuditLog audit, Clock clock) {
        this.works = works;
        this.audit = audit;
        this.clock = clock;
    }

    @Transactional(readOnly = true)
    public PeriodReport period(Actor by, Long department, LocalDate from, LocalDate to) {
        mustRead(by);
        PeriodReport.checkPeriod(from, to);
        return PeriodReport.of(from, to, works.dueBetween(by.scope(department), from, to), LocalDate.now(clock));
    }

    public String periodCsv(Actor by, Long department, LocalDate from, LocalDate to) {
        mustRead(by);
        PeriodReport.checkPeriod(from, to);
        List<WorkLine> lines = works.linesDueBetween(by.scope(department), from, to);
        SheetCsv sheet = new SheetCsv("작업 번호", "부서", "건물", "층", "화분", "할 일", "담당자", "지시한 날", "기한", "상태", "완료한 날", "메모");
        for (WorkLine line : lines) {
            sheet.row(line.id(), line.department(), line.building(), line.floor(), line.plant(), line.kind().title(), line.worker(),
                line.issuedOn(), line.dueOn(), line.status().title(), line.doneOn(), line.note());
        }
        audit.write(by, "작업 목록 내보내기", from + " ~ " + to, lines.size() + "건");
        return sheet.toString();
    }

    private static void mustRead(Actor by) {
        if (by.role() == Role.WORKER) {
            throw new NotAllowed("관리자 또는 관리 책임자만 기간별 현황을 조회할 수 있습니다. 관리자나 관리 책임자에게 요청해 주세요.");
        }
    }
}
