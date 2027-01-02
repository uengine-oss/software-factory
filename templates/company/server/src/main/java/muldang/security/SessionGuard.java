package muldang.security;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.Optional;
import java.util.Set;
import muldang.org.Members;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.filter.OncePerRequestFilter;

/**
 * 요청마다 이 로그인이 아직 맞는지 본다. 관리자가 권한을 바꾸거나 쓰지 못하게 하면 열려 있던 화면도 바로 끊긴다.
 * 처음 받은 비밀번호는 바꾸기 전까지 다른 화면을 열지 않는다.
 */
class SessionGuard extends OncePerRequestFilter {
    private static final String CHANGE_PASSWORD = "/me/password";
    private static final Set<String> ALWAYS = Set.of(CHANGE_PASSWORD, "/logout");

    private final Members members;

    SessionGuard(Members members) {
        this.members = members;
    }

    @Override
    protected boolean shouldNotFilter(HttpServletRequest request) {
        return request.getRequestURI().startsWith("/static/");
    }

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain next)
            throws ServletException, IOException {
        Authentication login = SecurityContextHolder.getContext().getAuthentication();
        if (login == null || !(login.getPrincipal() instanceof LoginMember me)) {
            next.doFilter(request, response);
        } else if (!members.activeStamp(me.actor().id()).equals(Optional.of(me.stamp()))) {
            SecurityContextHolder.clearContext();
            request.getSession().invalidate();
            response.sendRedirect("/login?ended");
        } else if (me.mustChangePassword() && !ALWAYS.contains(request.getRequestURI())) {
            response.sendRedirect(CHANGE_PASSWORD);
        } else {
            next.doFilter(request, response);
        }
    }
}
