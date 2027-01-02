package muldang.plant;

import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import java.time.LocalDate;
import muldang.org.Member;
import muldang.rule.CareKind;
import muldang.rule.CarePlan;
import org.hibernate.annotations.DynamicUpdate;

/** 저장된 관리 계획. 규칙은 rule.CarePlan 에 있다. */
@Entity
// 바뀐 칸만 적는다. 둘이 함께 서로 다른 칸을 바꿔도 한쪽이 지워지지 않는다
@DynamicUpdate
@Table(name = "care_plans")
public class Plan {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    @ManyToOne(fetch = FetchType.LAZY)
    private Plant plant;
    @Enumerated(EnumType.STRING)
    private CareKind kind;
    private int everyDays;
    private LocalDate lastDone;
    /** 기본 담당. 정하지 않을 수 있다. */
    @ManyToOne(fetch = FetchType.LAZY)
    private Member worker;

    protected Plan() {
    }

    public Plan(Plant plant, CarePlan rule, Member worker) {
        this.plant = plant;
        this.kind = rule.kind();
        this.worker = worker;
        change(rule);
    }

    public CarePlan rule() {
        return new CarePlan(kind, everyDays, lastDone);
    }

    public void change(CarePlan rule) {
        everyDays = rule.everyDays();
        lastDone = rule.lastDone();
    }

    public void assign(Member worker) {
        this.worker = worker;
    }

    public Long getId() {
        return id;
    }

    public Plant getPlant() {
        return plant;
    }

    public CareKind getKind() {
        return kind;
    }

    public Member getWorker() {
        return worker;
    }
}
