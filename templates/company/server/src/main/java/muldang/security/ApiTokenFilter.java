package muldang.security;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.filter.OncePerRequestFilter;

/** 「Authorization: Bearer API 키」로 부른 사람을 찾는다. 맞지 않으면 아무도 아닌 채로 넘겨 401 이 나가게 한다. */
class ApiTokenFilter extends OncePerRequestFilter {
    private static final String PREFIX = "Bearer ";
    private final ApiTokens tokens;

    ApiTokenFilter(ApiTokens tokens) {
        this.tokens = tokens;
    }

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain next)
            throws ServletException, IOException {
        String header = request.getHeader("Authorization");
        if (header != null && header.startsWith(PREFIX)) {
            tokens.ownerOf(header.substring(PREFIX.length()).strip()).ifPresent(member -> {
                SecurityContext context = SecurityContextHolder.createEmptyContext();
                context.setAuthentication(UsernamePasswordAuthenticationToken.authenticated(member, null, member.getAuthorities()));
                SecurityContextHolder.setContext(context);
            });
        }
        next.doFilter(request, response);
    }
}
