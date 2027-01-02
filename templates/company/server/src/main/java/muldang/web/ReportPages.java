package muldang.web;

import java.time.Clock;
import java.time.LocalDate;
import muldang.audit.AuditLog;
import muldang.org.Organization;
import muldang.rule.Actor;
import muldang.security.Me;
import muldang.work.Reports;
import org.springframework.data.domain.PageRequest;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;

/** 기간별 현황과 감사 기록. 읽기만 한다. */
@Controller
class ReportPages {
    private final Reports reports;
    private final AuditLog audit;
    private final Organization organization;
    private final Clock clock;

    ReportPages(Reports reports, AuditLog audit, Organization organization, Clock clock) {
        this.reports = reports;
        this.audit = audit;
        this.organization = organization;
        this.clock = clock;
    }

    @GetMapping("/report")
    String report(@Me Actor me, @RequestParam(required = false) LocalDate from, @RequestParam(required = false) LocalDate to,
                  @RequestParam(required = false) Long department, Model model) {
        LocalDate end = to == null ? today() : to;
        LocalDate start = from == null ? end.minusDays(30) : from;
        model.addAttribute("report", reports.period(me, department, start, end));
        model.addAttribute("department", department);
        model.addAttribute("departments", organization.departmentsFor(me));
        return "report";
    }

    @GetMapping("/report.csv")
    ResponseEntity<byte[]> reportCsv(@Me Actor me, @RequestParam LocalDate from, @RequestParam LocalDate to,
                                     @RequestParam(required = false) Long department) {
        return PlantPages.csvFile("work-" + from + "-" + to + ".csv", reports.periodCsv(me, department, from, to));
    }

    @GetMapping("/audit")
    String audit(@Me Actor me, @RequestParam(required = false) LocalDate from, @RequestParam(required = false) LocalDate to,
                 @RequestParam(defaultValue = "") String q, @RequestParam(defaultValue = "1") int page, Model model) {
        LocalDate end = to == null ? today() : to;
        LocalDate start = from == null ? end.minusDays(30) : from;
        model.addAttribute("entries", audit.find(me, start, end, q, PageRequest.of(Math.max(0, page - 1), 50)));
        model.addAttribute("from", start);
        model.addAttribute("to", end);
        model.addAttribute("q", q);
        return "audit";
    }

    private LocalDate today() {
        return LocalDate.now(clock);
    }
}
