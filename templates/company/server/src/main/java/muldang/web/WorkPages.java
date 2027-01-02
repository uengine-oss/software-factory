package muldang.web;

import java.time.LocalDate;
import muldang.org.Organization;
import muldang.rule.Actor;
import muldang.rule.WorkStatus;
import muldang.security.Me;
import muldang.work.WorkDesk;
import muldang.work.WorkDesk.Filter;
import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.servlet.mvc.support.RedirectAttributes;

/** 작업 지시의 목록 · 한 건 · 승인. */
@Controller
class WorkPages {
    static final int ROWS = 30;
    private final WorkDesk desk;
    private final Organization organization;

    WorkPages(WorkDesk desk, Organization organization) {
        this.desk = desk;
        this.organization = organization;
    }

    /** state 는 open(끝나지 않은 것) · all · late(기한 지난 것) 이거나 상태 이름이다. */
    @GetMapping("/work")
    String list(@Me Actor me, @RequestParam(defaultValue = "open") String state, @RequestParam(required = false) Long department,
                @RequestParam(defaultValue = "1") int page, Model model) {
        Filter filter = switch (state) {
            case "open" -> new Filter(department, null, false, false);
            case "all" -> new Filter(department, null, true, false);
            case "late" -> new Filter(department, null, false, true);
            default -> new Filter(department, status(state), false, false);
        };
        model.addAttribute("works", desk.find(me, filter, PageRequest.of(Math.max(0, page - 1), ROWS)));
        model.addAttribute("state", state);
        model.addAttribute("department", department);
        model.addAttribute("departments", organization.departmentsFor(me));
        model.addAttribute("statuses", WorkStatus.values());
        return "work";
    }

    private static WorkStatus status(String state) {
        for (WorkStatus status : WorkStatus.values()) {
            if (status.name().equals(state)) {
                return status;
            }
        }
        return WorkStatus.ISSUED;
    }

    @GetMapping("/work/{id}")
    String one(@Me Actor me, @PathVariable long id, Model model) {
        var work = desk.get(me, id);
        model.addAttribute("work", work);
        model.addAttribute("history", desk.history(me, id));
        model.addAttribute("mine", work.workerId() == me.id());
        model.addAttribute("manages", me.manages(work.departmentId()));
        return "work-one";
    }

    @GetMapping("/approvals")
    String approvals(@Me Actor me, @RequestParam(defaultValue = "1") int page, Model model) {
        me.mustManage(me.departmentId());
        model.addAttribute("works",
            desk.find(me, new Filter(null, WorkStatus.REPORTED, false, false), PageRequest.of(Math.max(0, page - 1), ROWS)));
        return "approvals";
    }

    @PostMapping("/work/{id}/report")
    String report(@Me Actor me, @PathVariable long id, @RequestParam LocalDate doneOn, @RequestParam(defaultValue = "") String note,
                  RedirectAttributes flash) {
        desk.report(me, id, doneOn, note);
        flash.addFlashAttribute("done", "작업 완료를 보고했습니다. 관리 책임자가 승인하면 작업이 완료됩니다.");
        return "redirect:/work/" + id;
    }

    @PostMapping("/work/{id}/approve")
    String approve(@Me Actor me, @PathVariable long id, RedirectAttributes flash) {
        desk.approve(me, id);
        flash.addFlashAttribute("done", "작업 " + id + "번을 승인했습니다.");
        return "redirect:/approvals";
    }

    @PostMapping("/work/{id}/send-back")
    String sendBack(@Me Actor me, @PathVariable long id, @RequestParam(defaultValue = "") String reason, RedirectAttributes flash) {
        desk.sendBack(me, id, reason);
        flash.addFlashAttribute("done", "작업 " + id + "번을 이유와 함께 담당자에게 되돌렸습니다.");
        return "redirect:/approvals";
    }

    @PostMapping("/work/{id}/cancel")
    String cancel(@Me Actor me, @PathVariable long id, @RequestParam(defaultValue = "") String reason, RedirectAttributes flash) {
        desk.cancel(me, id, reason);
        flash.addFlashAttribute("done", "작업 " + id + "번을 취소했습니다.");
        return "redirect:/work";
    }
}
