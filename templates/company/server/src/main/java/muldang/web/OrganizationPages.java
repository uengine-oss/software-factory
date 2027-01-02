package muldang.web;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import muldang.org.Organization;
import muldang.rule.Actor;
import muldang.rule.Role;
import muldang.security.Me;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.servlet.mvc.support.RedirectAttributes;

/** 건물 · 부서 · 사용자. 관리자만 쓴다. 관리자인지는 Organization 이 본다. */
@Controller
class OrganizationPages {
    private final Organization organization;

    OrganizationPages(Organization organization) {
        this.organization = organization;
    }

    record Name(@NotBlank(message = "이름을 입력해 주세요.") @Size(max = 40, message = "이름이 너무 깁니다. 40자 이내로 줄여 주세요.") String name) {
    }

    record NewMember(
        @NotNull(message = "아이디를 입력해 주세요.")
        @Pattern(regexp = "[a-z0-9._-]{3,40}", message = "아이디 형식이 올바르지 않습니다. 영문 소문자, 숫자, . _ - 를 사용해 3~40자로 입력해 주세요.") String loginId,
        @NotBlank(message = "이름을 입력해 주세요.") @Size(max = 40, message = "이름이 너무 깁니다. 40자 이내로 줄여 주세요.") String name,
        @NotNull(message = "역할을 선택해 주세요.") Role role,
        Long department,
        @NotNull(message = "첫 로그인 비밀번호를 입력해 주세요.") String password) {
    }

    @GetMapping("/org")
    String org(@Me Actor me, Model model) {
        me.mustBeAdmin();
        model.addAttribute("departments", organization.departmentsFor(me));
        model.addAttribute("buildings", organization.buildings());
        return "org";
    }

    @PostMapping("/org/departments")
    String addDepartment(@Me Actor me, @Valid Name name, RedirectAttributes flash) {
        return done(flash, "「" + organization.addDepartment(me, name.name()).getName() + "」 부서를 등록했습니다.", "/org");
    }

    @PostMapping("/org/buildings")
    String addBuilding(@Me Actor me, @Valid Name name, RedirectAttributes flash) {
        return done(flash, "「" + organization.addBuilding(me, name.name()).getName() + "」 건물을 등록했습니다.", "/org");
    }

    @PostMapping("/org/departments/{id}")
    String renameDepartment(@Me Actor me, @PathVariable long id, @Valid Name name, RedirectAttributes flash) {
        organization.renameDepartment(me, id, name.name());
        return done(flash, "부서 이름을 변경했습니다.", "/org");
    }

    @PostMapping("/org/buildings/{id}")
    String renameBuilding(@Me Actor me, @PathVariable long id, @Valid Name name, RedirectAttributes flash) {
        organization.renameBuilding(me, id, name.name());
        return done(flash, "건물 이름을 변경했습니다.", "/org");
    }

    @GetMapping("/people")
    String people(@Me Actor me, Model model) {
        model.addAttribute("members", organization.members(me));
        model.addAttribute("departments", organization.departmentsFor(me));
        model.addAttribute("roles", Role.values());
        return "people";
    }

    @PostMapping("/people")
    String addMember(@Me Actor me, @Valid NewMember member, RedirectAttributes flash) {
        organization.addMember(me, member.loginId(), member.name(), member.role(), member.department(), member.password());
        return done(flash, "「" + member.loginId() + "」 사용자를 등록했습니다. 사용자는 처음 로그인할 때 비밀번호를 변경해야 합니다.", "/people");
    }

    @PostMapping("/people/{id}/place")
    String place(@Me Actor me, @PathVariable long id, @RequestParam Role role, @RequestParam(required = false) Long department,
                 @RequestParam(defaultValue = "false") boolean active, RedirectAttributes flash) {
        organization.placeMember(me, id, role, department, active);
        return done(flash, "역할, 부서, 로그인 허용 여부를 변경했습니다. 해당 사용자는 자동으로 로그아웃되어 다시 로그인해야 합니다.", "/people");
    }

    @PostMapping("/people/{id}/password")
    String resetPassword(@Me Actor me, @PathVariable long id, @RequestParam String password, RedirectAttributes flash) {
        organization.resetPassword(me, id, password);
        return done(flash, "비밀번호를 변경했습니다. 사용자는 다음에 로그인할 때 비밀번호를 변경해야 합니다.", "/people");
    }

    private static String done(RedirectAttributes flash, String words, String path) {
        flash.addFlashAttribute("done", words);
        return "redirect:" + path;
    }
}
