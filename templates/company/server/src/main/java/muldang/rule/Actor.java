package muldang.rule;

/**
 * 일을 하는 사람. 누가 무엇을 할 수 있는지는 모두 여기서 정한다.
 * 관리자는 회사 전체를, 관리 책임자는 자기 부서를, 담당자는 자기가 맡은 작업을 다룬다.
 */
public record Actor(long id, String name, Role role, Long departmentId) {
    public boolean isAdmin() {
        return role == Role.ADMIN;
    }

    public boolean belongsTo(Long department) {
        return departmentId != null && departmentId.equals(department);
    }

    /** 이 부서의 화분을 볼 수 있나. */
    public boolean sees(Long department) {
        return isAdmin() || belongsTo(department);
    }

    /** 이 부서의 화분과 작업을 관리할 수 있나. */
    public boolean manages(Long department) {
        return isAdmin() || role == Role.MANAGER && belongsTo(department);
    }

    public void mustBeAdmin() {
        if (!isAdmin()) {
            throw new NotVisible();
        }
    }

    public void mustSee(Long department) {
        if (!sees(department)) {
            throw new NotVisible();
        }
    }

    /** 볼 수 없으면 없는 것처럼, 볼 수만 있으면 권한이 없다고 답한다. */
    public void mustManage(Long department) {
        mustSee(department);
        if (!manages(department)) {
            throw new NotAllowed("관리자 또는 해당 부서의 관리 책임자만 처리할 수 있습니다. 관리자나 관리 책임자에게 요청해 주세요.");
        }
    }

    /** 목록을 거를 부서. 관리자가 아니면 무엇을 골랐든 자기 부서다. */
    public Long scope(Long chosenDepartment) {
        return isAdmin() ? chosenDepartment : departmentId;
    }
}
