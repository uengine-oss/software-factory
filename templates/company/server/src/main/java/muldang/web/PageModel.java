package muldang.web;

import jakarta.servlet.http.HttpServletRequest;
import java.time.Clock;
import java.time.LocalDate;
import muldang.rule.Actor;
import muldang.rule.WorkStatus;
import muldang.security.Me;
import muldang.security.Sample;
import muldang.work.WorkDesk;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.ControllerAdvice;
import org.springframework.web.bind.annotation.ModelAttribute;

/** 모든 화면이 함께 쓰는 값. */
@ControllerAdvice(basePackageClasses = PageModel.class)
class PageModel {
    private final WorkDesk desk;
    private final Clock clock;
    private final String version;
    private final Sample sample;

    PageModel(WorkDesk desk, Clock clock, @Value("${muldang.version}") String version, ObjectProvider<Sample> sample) {
        this.desk = desk;
        this.clock = clock;
        this.version = version;
        this.sample = sample.getIfAvailable();
    }

    @ModelAttribute
    void common(Model model, @Me Actor me, HttpServletRequest request) {
        model.addAttribute("here", Here.of(request, clock.getZone()));
        model.addAttribute("today", LocalDate.now(clock));
        model.addAttribute("version", version);
        model.addAttribute("sample", sample);
        if (me != null) {
            model.addAttribute("me", me);
            model.addAttribute("waiting", me.manages(me.departmentId())
                ? desk.count(me, new WorkDesk.Filter(null, WorkStatus.REPORTED, false, false)) : 0);
        }
    }
}
