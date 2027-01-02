package muldang.web;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.io.IOException;
import muldang.org.Organization;
import muldang.rule.Actor;
import muldang.rule.Refused;
import muldang.security.ApiTokens;
import muldang.security.FirstSetup;
import muldang.security.Me;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.servlet.mvc.support.RedirectAttributes;

/** 로그인 · 첫 설정 · 내 비밀번호와 API 키. */
@Controller
class MyPages {
    private final FirstSetup setup;
    private final Organization organization;
    private final ApiTokens tokens;

    MyPages(FirstSetup setup, Organization organization, ApiTokens tokens) {
        this.setup = setup;
        this.organization = organization;
        this.tokens = tokens;
    }

    record FirstAdmin(
        @NotBlank(message = "설정 번호를 입력해 주세요.") String code,
        @NotNull(message = "아이디를 입력해 주세요.")
        @Pattern(regexp = "[a-z0-9._-]{3,40}", message = "아이디 형식이 올바르지 않습니다. 영문 소문자, 숫자, . _ - 를 사용해 3~40자로 입력해 주세요.") String loginId,
        @NotBlank(message = "이름을 입력해 주세요.") @Size(max = 40, message = "이름이 너무 깁니다. 40자 이내로 줄여 주세요.") String name,
        @NotNull(message = "비밀번호를 입력해 주세요.") String password,
        String again) {
    }

    @GetMapping("/login")
    String login(@Me Actor me) {
        return me == null ? "login" : "redirect:/";
    }

    @GetMapping("/setup")
    String setup() {
        return "setup";
    }

    @PostMapping("/setup")
    String createAdmin(@Valid FirstAdmin admin, RedirectAttributes flash) throws IOException {
        same(admin.password(), admin.again());
        setup.createAdmin(admin.code(), admin.loginId(), admin.name(), admin.password());
        flash.addFlashAttribute("done", "첫 관리자를 등록했습니다. 로그인해 주세요.");
        return "redirect:/login";
    }

    @GetMapping("/me")
    String me(@Me Actor me, Model model) {
        model.addAttribute("tokens", tokens.of(me));
        return "me";
    }

    @GetMapping("/me/password")
    String password() {
        return "password";
    }

    @PostMapping("/me/password")
    String changePassword(@Me Actor me, @RequestParam String now, @RequestParam String password, @RequestParam String again,
                          HttpServletRequest request, RedirectAttributes flash) throws Exception {
        try {
            same(password, again);
            organization.changeOwnPassword(me, now, password);
        } catch (Refused e) {
            flash.addFlashAttribute("problem", e.getMessage());
            return "redirect:/me/password";
        }
        // 다른 곳에 열려 있던 것까지 모두 끊고 새 비밀번호로 다시 들어오게 한다
        request.logout();
        return "redirect:/login?changed";
    }

    @PostMapping("/me/tokens")
    String createToken(@Me Actor me, @RequestParam String name, RedirectAttributes flash) {
        if (name.isBlank() || name.length() > 40) {
            throw new Refused("사용할 프로그램 이름을 1~40자로 입력해 주세요.");
        }
        flash.addFlashAttribute("newKey", tokens.create(me, name));
        return "redirect:/me";
    }

    @PostMapping("/me/tokens/{id}/delete")
    String deleteToken(@Me Actor me, @PathVariable long id, RedirectAttributes flash) {
        tokens.delete(me, id);
        flash.addFlashAttribute("done", "API 키를 삭제했습니다. 이 API 키를 사용하던 프로그램은 더 이상 이 키로 물당번 기업용을 사용할 수 없습니다.");
        return "redirect:/me";
    }

    private static void same(String password, String again) {
        if (!password.equals(again)) {
            throw new Refused("두 번 입력한 비밀번호가 서로 다릅니다. 같은 비밀번호를 입력해 주세요.");
        }
    }
}
