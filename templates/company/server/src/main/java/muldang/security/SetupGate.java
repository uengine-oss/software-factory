package muldang.security;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import org.springframework.web.filter.OncePerRequestFilter;

/** 첫 관리자를 정하기 전에는 모든 화면을 첫 설정으로 보내고, 정한 뒤에는 그 화면을 닫는다. */
class SetupGate extends OncePerRequestFilter {
    private static final String SETUP = "/setup";
    private final FirstSetup setup;

    SetupGate(FirstSetup setup) {
        this.setup = setup;
    }

    @Override
    protected boolean shouldNotFilter(HttpServletRequest request) {
        String path = request.getRequestURI();
        return path.startsWith("/static/") || path.startsWith("/actuator/") || path.equals("/error");
    }

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain next)
            throws ServletException, IOException {
        boolean here = request.getRequestURI().equals(SETUP);
        if (setup.isNeeded() == here) {
            next.doFilter(request, response);
        } else {
            response.sendRedirect(here ? "/login" : SETUP);
        }
    }
}
