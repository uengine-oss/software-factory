package muldang.org;

import java.util.List;
import muldang.audit.AuditLog;
import muldang.rule.Actor;
import muldang.rule.NotVisible;
import muldang.rule.Password;
import muldang.rule.Refused;
import muldang.rule.Role;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** 조직: 건물 · 부서 · 사용자. 바꾸는 일은 관리자만 한다. */
@Service
@Transactional
public class Organization {
    private final Departments departments;
    private final Buildings buildings;
    private final Members members;
    private final AssignedWork work;
    private final PasswordEncoder passwords;
    private final AuditLog audit;

    Organization(Departments departments, Buildings buildings, Members members, AssignedWork work,
                 PasswordEncoder passwords, AuditLog audit) {
        this.departments = departments;
        this.buildings = buildings;
        this.members = members;
        this.work = work;
        this.passwords = passwords;
        this.audit = audit;
    }

    // ---- 부서와 건물 ----

    @Transactional(readOnly = true)
    public List<Department> departmentsFor(Actor by) {
        return departments.findAllByOrderByName().stream().filter(d -> by.sees(d.getId())).toList();
    }

    @Transactional(readOnly = true)
    public List<Building> buildings() {
        return buildings.findAllByOrderByName();
    }

    public Department addDepartment(Actor by, String name) {
        by.mustBeAdmin();
        Department department = departments.save(new Department(newName(name, departments.existsByName(name.strip()))));
        audit.write(by, "부서 등록", department.getName(), "");
        return department;
    }

    public Building addBuilding(Actor by, String name) {
        by.mustBeAdmin();
        Building building = buildings.save(new Building(newName(name, buildings.existsByName(name.strip()))));
        audit.write(by, "건물 등록", building.getName(), "");
        return building;
    }

    public void renameDepartment(Actor by, long id, String name) {
        by.mustBeAdmin();
        Department department = departments.findById(id).orElseThrow(NotVisible::new);
        String before = department.getName();
        department.rename(newName(name, !before.equals(name.strip()) && departments.existsByName(name.strip())));
        audit.write(by, "부서 이름 변경", department.getName(), before + " → " + department.getName());
    }

    public void renameBuilding(Actor by, long id, String name) {
        by.mustBeAdmin();
        Building building = buildings.findById(id).orElseThrow(NotVisible::new);
        String before = building.getName();
        building.rename(newName(name, !before.equals(name.strip()) && buildings.existsByName(name.strip())));
        audit.write(by, "건물 이름 변경", building.getName(), before + " → " + building.getName());
    }

    private static String newName(String name, boolean taken) {
        if (taken) {
            throw new Refused("「" + name.strip() + "」 이름은 이미 사용 중입니다. 다른 이름을 입력해 주세요.");
        }
        return name.strip();
    }

    // ---- 사용자 ----

    @Transactional(readOnly = true)
    public List<Member> members(Actor by) {
        by.mustBeAdmin();
        return members.findAllByOrderByName();
    }

    /** 일을 맡길 수 있는 사람. 관리 책임자에게는 자기 부서 사람만 보인다. */
    @Transactional(readOnly = true)
    public List<Member> workersFor(Actor by, Long department) {
        return members.workersOf(by.scope(department));
    }

    /** 처음 비밀번호는 관리자가 정해 알려 주고, 본인이 처음 들어올 때 바꾼다. */
    public Member addMember(Actor by, String loginId, String name, Role role, Long departmentId, String firstPassword) {
        by.mustBeAdmin();
        if (members.findByLoginId(loginId).isPresent()) {
            throw new Refused("「" + loginId + "」 아이디는 이미 사용 중입니다. 다른 아이디를 입력해 주세요.");
        }
        String hash = passwords.encode(Password.checked(firstPassword, loginId));
        Member member = members.save(new Member(loginId, name.strip(), hash, true, role, departmentFor(role, departmentId)));
        audit.write(by, "사용자 등록", loginId, placeOf(member));
        return member;
    }

    public void placeMember(Actor by, long id, Role role, Long departmentId, boolean active) {
        by.mustBeAdmin();
        Member member = members.findById(id).orElseThrow(NotVisible::new);
        if (member.getRole() == Role.ADMIN && member.isActive() && (role != Role.ADMIN || !active)
            && members.countByRoleAndActiveTrue(Role.ADMIN) == 1) {
            throw new Refused("관리자가 한 명도 남지 않아 변경할 수 없습니다. 다른 관리자를 먼저 정해 주세요.");
        }
        Department next = departmentFor(role, departmentId);
        boolean leaves = !active || !member.actor().belongsTo(next == null ? null : next.getId());
        if (leaves) {
            long open = work.openWorkOf(id);
            if (open > 0) {
                throw new Refused("진행 중인 작업이 " + open + "건 있어 부서를 변경하거나 로그인 허용을 해제할 수 없습니다. 해당 작업은 완료 보고 후 승인을 받거나 취소해야 합니다.");
            }
            work.forget(id);
        }
        String before = placeOf(member);
        member.place(role, next, active);
        audit.write(by, "사용자 권한 변경", member.getLoginId(), before + " → " + placeOf(member));
    }

    public void resetPassword(Actor by, long id, String firstPassword) {
        by.mustBeAdmin();
        Member member = members.findById(id).orElseThrow(NotVisible::new);
        member.changePassword(passwords.encode(Password.checked(firstPassword, member.getLoginId())), true);
        audit.write(by, "비밀번호 변경", member.getLoginId(), "");
    }

    public void changeOwnPassword(Actor by, String now, String next) {
        Member member = members.findById(by.id()).orElseThrow(NotVisible::new);
        if (!passwords.matches(now, member.getPasswordHash())) {
            throw new Refused("현재 비밀번호가 맞지 않습니다. 다시 확인해 주세요.");
        }
        if (now.equals(next)) {
            throw new Refused("현재 비밀번호와 같아 변경할 수 없습니다. 다른 비밀번호를 입력해 주세요.");
        }
        member.changePassword(passwords.encode(Password.checked(next, member.getLoginId())), false);
        audit.write(by, "본인 비밀번호 변경", member.getLoginId(), "");
    }

    private Department departmentFor(Role role, Long id) {
        if (role == Role.ADMIN) {
            return null;
        }
        if (id == null) {
            throw new Refused("관리 책임자와 담당자는 부서가 필요합니다. 소속 부서를 선택해 주세요.");
        }
        return departments.findById(id).orElseThrow(NotVisible::new);
    }

    private static String placeOf(Member member) {
        return member.getRole().title() + (member.getDepartment() == null ? "" : " · " + member.getDepartment().getName())
            + (member.isActive() ? "" : " · 로그인 허용 안 함");
    }
}
