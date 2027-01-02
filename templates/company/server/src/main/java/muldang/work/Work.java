package muldang.work;

import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.time.LocalDate;
import muldang.org.Department;
import muldang.org.Member;
import muldang.plant.Plan;
import muldang.rule.WorkOrder;
import muldang.rule.WorkStatus;

/** 저장된 작업 지시. 무엇을 할 수 있는지는 rule.WorkOrder 가 정하고, 여기는 그 결과를 옮겨 적기만 한다. */
@Entity
@Table(name = "work_orders")
public class Work {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    @ManyToOne(fetch = FetchType.LAZY)
    private Plan plan;
    @ManyToOne(fetch = FetchType.LAZY)
    private Department department;
    @ManyToOne(fetch = FetchType.LAZY)
    private Member worker;
    private Long issuedBy;
    private LocalDate issuedOn;
    private LocalDate dueOn;
    @Enumerated(EnumType.STRING)
    private WorkStatus status;
    private LocalDate doneOn;
    private String note;
    private Long reportedBy;
    private Long decidedBy;
    private String reason;
    /** 끝나지 않은 동안에만 계획 번호를 담는다. 표의 unique 가 한 계획에 열린 작업이 둘 생기는 것을 막는다. */
    private Long openPlanId;
    /** 두 사람이 함께 고치면 늦은 쪽을 거절한다. */
    @Version
    private int version;

    protected Work() {
    }

    Work(Plan plan, Member worker, long issuedBy, WorkOrder order) {
        this.plan = plan;
        this.department = plan.getPlant().getDepartment();
        this.worker = worker;
        this.issuedBy = issuedBy;
        this.issuedOn = order.issuedOn();
        this.dueOn = order.dueOn();
        change(order, null);
    }

    WorkOrder order() {
        return new WorkOrder(department.getId(), worker.getId(), issuedOn, dueOn, status, doneOn, note, reportedBy, reason);
    }

    void change(WorkOrder order, Long decidedBy) {
        status = order.status();
        doneOn = order.doneOn();
        note = order.note();
        reportedBy = order.reportedBy();
        reason = order.reason();
        this.decidedBy = decidedBy;
        openPlanId = order.status().isOpen() ? plan.getId() : null;
    }

    public Long getId() {
        return id;
    }

    Plan getPlan() {
        return plan;
    }
}
