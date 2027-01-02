package muldang.web;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import muldang.rule.NotVisible;
import muldang.rule.Refused;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.validation.BindException;
import org.springframework.web.bind.ServletRequestBindingException;
import org.springframework.web.bind.annotation.ControllerAdvice;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;
import org.springframework.web.servlet.mvc.support.RedirectAttributes;

/** 하지 못한 일은 이유와 함께 누르기 전 화면으로 돌려보낸다. */
@ControllerAdvice(basePackageClasses = PageErrors.class)
@Order(Ordered.HIGHEST_PRECEDENCE)
class PageErrors {
    @ExceptionHandler
    String refused(Refused e, HttpServletRequest request, RedirectAttributes flash) {
        return back(request, flash, e.getMessage());
    }

    @ExceptionHandler
    String wrongInput(BindException e, HttpServletRequest request, RedirectAttributes flash) {
        var error = e.getFieldError();
        boolean ours = error != null && !error.isBindingFailure() && error.getDefaultMessage() != null;
        return back(request, flash, ours ? error.getDefaultMessage() : "날짜나 숫자가 올바르지 않습니다. 입력한 내용을 확인해 주세요.");
    }

    @ExceptionHandler({MethodArgumentTypeMismatchException.class, ServletRequestBindingException.class})
    String wrongAddress(Exception e, HttpServletRequest request, RedirectAttributes flash) {
        return back(request, flash, "날짜나 숫자가 올바르지 않습니다. 입력한 내용을 확인해 주세요.");
    }

    @ExceptionHandler({OptimisticLockingFailureException.class, DataIntegrityViolationException.class})
    String changedMeanwhile(Exception e, HttpServletRequest request, RedirectAttributes flash) {
        return back(request, flash, "그사이 다른 사람이 먼저 바꿔 입력한 내용이 저장되지 않았습니다. 화면에 보이는 현재 내용을 확인해 주세요.");
    }

    @ExceptionHandler
    void notVisible(NotVisible e, HttpServletResponse response) throws IOException {
        response.sendError(HttpServletResponse.SC_NOT_FOUND);
    }

    /** /work/12/approve → /work/12, /plants/import → /plants. 주소는 요청의 앞 칸에서만 만든다. */
    private static String back(HttpServletRequest request, RedirectAttributes flash, String words) {
        flash.addFlashAttribute("problem", words);
        if (request.getMethod().equals("GET")) {
            return "redirect:" + (request.getQueryString() == null ? "/" : request.getRequestURI());
        }
        String[] parts = request.getRequestURI().split("/");
        boolean one = request.getRequestURI().matches("/(work|plants)/\\d+/.*");
        return "redirect:/" + parts[1] + (one ? "/" + parts[2] : "");
    }
}
