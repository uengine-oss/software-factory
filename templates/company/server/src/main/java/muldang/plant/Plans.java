package muldang.plant;

import jakarta.persistence.LockModeType;
import java.time.LocalDate;
import java.util.List;
import java.util.Optional;
import muldang.rule.CareKind;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;

public interface Plans extends JpaRepository<Plan, Long> {
    String LINE = """
        select new muldang.plant.PlanLine(c.id, p.id, p.name, b.name, p.floor, d.id, d.name,
                                          c.kind, c.everyDays, c.lastDone, w.id, w.name, o.id)
        from Plan c join c.plant p join p.building b join p.department d
        left join c.worker w left join Work o on o.openPlanId = c.id
        where p.retired = false
        """;

    @Query(LINE + " and p.id = :plant order by c.kind")
    List<PlanLine> ofPlant(long plant);

    /** 물 주기는 화분마다 하나다. plants.csv 로 내보낼 때 쓴다. */
    @Query(LINE + " and d.id = :department and c.kind = muldang.rule.CareKind.WATER order by p.id")
    List<PlanLine> waterPlansOf(long department);

    /** 아직 지시하지 않은 계획. 할 날이 되었는지는 부르는 쪽이 규칙(CarePlan)으로 가린다. */
    @Query(LINE + " and o.id is null and (:department is null or d.id = :department)"
        + " and (c.lastDone is null or c.lastDone < :today) order by d.name, b.name, p.floor, p.name, c.kind")
    List<PlanLine> withoutWork(Long department, LocalDate today);

    /** 같은 계획에 두 사람이 함께 지시하지 못하게 이 줄을 잡는다. */
    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select c from Plan c where c.id = :id")
    Optional<Plan> lockById(long id);

    Optional<Plan> findByPlantIdAndKind(long plant, CareKind kind);

    @Modifying
    @Query("update Plan c set c.worker = null where c.worker.id = :member")
    void forgetWorker(long member);
}
