package muldang.security;

import io.swagger.v3.oas.annotations.Parameter;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import org.springframework.security.core.annotation.AuthenticationPrincipal;

/** 지금 이 일을 하는 사람(rule.Actor). 화면과 API 가 똑같이 이것을 받아 넘긴다. 로그인하지 않았으면 null. */
@Target(ElementType.PARAMETER)
@Retention(RetentionPolicy.RUNTIME)
@AuthenticationPrincipal(expression = "#this instanceof T(muldang.security.LoginMember) ? actor() : null")
@Parameter(hidden = true)
public @interface Me {
}
