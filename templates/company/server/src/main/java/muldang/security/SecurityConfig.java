package muldang.security;

import jakarta.servlet.DispatcherType;
import muldang.org.Members;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpStatus;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.crypto.factory.PasswordEncoderFactories;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.access.intercept.AuthorizationFilter;
import org.springframework.security.web.authentication.HttpStatusEntryPoint;
import org.springframework.security.web.context.SecurityContextHolderFilter;
import org.springframework.security.web.header.writers.ReferrerPolicyHeaderWriter.ReferrerPolicy;

/**
 * 문을 지키는 곳. 길은 둘이다: 다른 프로그램은 API 키로 /api/v1 을, 사람은 로그인해서 화면을 쓴다.
 * 여기서는 들어올 수 있는지만 보고, 무엇을 할 수 있는지는 rule.Actor 와 rule.WorkOrder 가 정한다.
 */
@Configuration
class SecurityConfig {
    /** 바깥의 그림 · 글꼴 · 스크립트를 부르지 않고, 다른 사이트 안에 끼워 넣을 수도 없다. */
    private static final String ONLY_OURS = "default-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none';"
        + " form-action 'self'; frame-ancestors 'none'";
    /** API 설명서(Swagger UI)는 글자 꼴을 화면 안에서 정하므로 그 길에서만 허락한다. */
    private static final String API_GUIDE = "; style-src 'self' 'unsafe-inline'";

    @Bean
    PasswordEncoder passwordEncoder() {
        return PasswordEncoderFactories.createDelegatingPasswordEncoder();
    }

    /** 세션을 만들지도 읽지도 않는다. 그래서 로그인한 브라우저를 속여 부르는 요청(CSRF)이 통하지 않는다. */
    @Bean
    @Order(1)
    SecurityFilterChain api(HttpSecurity http, ApiTokens tokens) throws Exception {
        return http.securityMatcher("/api/v1/**")
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session -> session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .requestCache(AbstractHttpConfigurer::disable)
            .logout(AbstractHttpConfigurer::disable)
            .exceptionHandling(e -> e.authenticationEntryPoint(new HttpStatusEntryPoint(HttpStatus.UNAUTHORIZED)))
            .addFilterAfter(new ApiTokenFilter(tokens), SecurityContextHolderFilter.class)
            .authorizeHttpRequests(who -> who.anyRequest().authenticated())
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain pages(HttpSecurity http, FirstSetup setup, Members members) throws Exception {
        return http
            .headers(headers -> headers
                .addHeaderWriter((request, response) -> response.setHeader("Content-Security-Policy",
                    request.getRequestURI().startsWith("/api/") ? ONLY_OURS + API_GUIDE : ONLY_OURS))
                .referrerPolicy(referrer -> referrer.policy(ReferrerPolicy.SAME_ORIGIN)))
            .addFilterAfter(new SetupGate(setup), SecurityContextHolderFilter.class)
            .addFilterBefore(new SessionGuard(members), AuthorizationFilter.class)
            .authorizeHttpRequests(who -> who
                .dispatcherTypeMatchers(DispatcherType.ERROR, DispatcherType.FORWARD).permitAll()
                .requestMatchers("/login", "/setup", "/static/**", "/actuator/health", "/actuator/health/**").permitAll()
                .anyRequest().authenticated())
            .formLogin(login -> login.loginPage("/login").defaultSuccessUrl("/", false).failureUrl("/login?wrong"))
            .logout(logout -> logout.logoutSuccessUrl("/login?bye"))
            .build();
    }
}
