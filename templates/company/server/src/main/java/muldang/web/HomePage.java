package muldang.web;

import java.time.LocalDate;
import java.util.List;
import muldang.org.Organization;
import muldang.plant.PlantBook;
import muldang.rule.Actor;
import muldang.rule.Role;
import muldang.rule.WorkStatus;
import muldang.security.Me;
import muldang.work.WorkDesk;
import muldang.work.WorkDesk.Filter;
import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.servlet.mvc.support.RedirectAttributes;

/** 현황판. 오늘 할 일, 밀린 일, 승인을 기다리는 일. */
@Controller
class HomePage {
    private static final int SHOWN = 8;
    private final WorkDesk desk;
    private final PlantBook book;
    private final Organization organization;

    HomePage(WorkDesk desk, PlantBook book, Organization organization) {
        this.desk = desk;
        this.book = book;
        this.organization = organization;
    }

    /** 부서 한 줄. */
    record DepartmentLine(long id, String name, long open, long late, long waiting, long toIssue) {
    }

    @GetMapping("/")
    String home(@Me Actor me, Model model) {
        var late = new Filter(null, null, false, true);
        model.addAttribute("open", desk.count(me, Filter.OPEN));
        model.addAttribute("late", desk.count(me, late));
        model.addAttribute("returned", desk.count(me, new Filter(null, WorkStatus.RETURNED, false, false)));
        model.addAttribute("works", desk.find(me, Filter.OPEN, PageRequest.of(0, SHOWN)).getContent());
        if (me.role() != Role.WORKER) {
            var toIssue = book.needingWork(me, null);
            model.addAttribute("toIssue", toIssue);
            model.addAttribute("shown", SHOWN);
            model.addAttribute("workers", organization.workersFor(me, null));
            List<DepartmentLine> lines = organization.departmentsFor(me).stream().map(d -> new DepartmentLine(d.getId(), d.getName(),
                desk.count(me, new Filter(d.getId(), null, false, false)),
                desk.count(me, new Filter(d.getId(), null, false, true)),
                desk.count(me, new Filter(d.getId(), WorkStatus.REPORTED, false, false)),
                toIssue.stream().filter(p -> p.departmentId() == d.getId()).count())).toList();
            model.addAttribute("departments", lines);
        }
        return "home";
    }

    @PostMapping("/work/issue-due")
    String issueAllDue(@Me Actor me, @RequestParam(required = false) Long department, RedirectAttributes flash) {
        int count = desk.issueAllDue(me, department);
        flash.addFlashAttribute("done", count == 0 ? "지시할 작업에 담당자가 정해져 있지 않습니다. 담당자를 먼저 정해 주세요." : count + "건을 지시했습니다.");
        return "redirect:/";
    }

    @PostMapping("/work")
    String issue(@Me Actor me, @RequestParam long plan, @RequestParam(required = false) Long worker,
                 @RequestParam LocalDate dueOn, RedirectAttributes flash) {
        flash.addFlashAttribute("done", "작업 " + desk.issue(me, plan, worker, dueOn) + "번을 지시했습니다.");
        return "redirect:/work";
    }
}
