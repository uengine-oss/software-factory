package muldang.plant;

import java.time.Clock;
import java.time.LocalDate;
import java.util.List;
import muldang.audit.AuditLog;
import muldang.org.Building;
import muldang.org.Buildings;
import muldang.org.Department;
import muldang.org.Departments;
import muldang.org.Member;
import muldang.org.Members;
import muldang.rule.Actor;
import muldang.rule.CareKind;
import muldang.rule.CarePlan;
import muldang.rule.NotVisible;
import muldang.rule.PlantEntry;
import muldang.rule.PlantsCsv;
import muldang.rule.Refused;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** 화분과 관리 계획. 누가 볼 수 있는지는 rule.Actor 에 묻는다. */
@Service
@Transactional
public class PlantBook {
    private final Plants plants;
    private final Plans plans;
    private final Buildings buildings;
    private final Departments departments;
    private final Members members;
    private final AuditLog audit;
    private final Clock clock;

    PlantBook(Plants plants, Plans plans, Buildings buildings, Departments departments, Members members,
              AuditLog audit, Clock clock) {
        this.plants = plants;
        this.plans = plans;
        this.buildings = buildings;
        this.departments = departments;
        this.members = members;
        this.audit = audit;
        this.clock = clock;
    }

    @Transactional(readOnly = true)
    public Page<PlantLine> find(Actor by, Long department, Long building, String words, Pageable page) {
        return plants.find(by.scope(department), building, words == null ? "" : words.strip(), page);
    }

    @Transactional(readOnly = true)
    public Plant get(Actor by, long id) {
        Plant plant = plants.findByIdAndRetiredFalse(id).orElseThrow(NotVisible::new);
        by.mustSee(plant.getDepartment().getId());
        return plant;
    }

    @Transactional(readOnly = true)
    public List<PlanLine> plansOf(Actor by, long plant) {
        get(by, plant);
        return plans.ofPlant(plant);
    }

    /** 할 날이 되었는데 아직 지시하지 않은 것. */
    @Transactional(readOnly = true)
    public List<PlanLine> needingWork(Actor by, Long department) {
        LocalDate today = LocalDate.now(clock);
        return plans.withoutWork(by.scope(department), today).stream().filter(p -> p.needsWork(today)).toList();
    }

    public Plant add(Actor by, String name, long building, String floor, long department, Integer waterEveryDays, LocalDate lastWatered) {
        by.mustManage(department);
        Plant plant = save(name.strip(), place(building), floor, owner(department));
        if (waterEveryDays != null) {
            plans.save(new Plan(plant, new CarePlan(CareKind.WATER, waterEveryDays, past(lastWatered)), null));
        }
        audit.write(by, "화분 등록", plant.getName(),
            where(plant) + (waterEveryDays == null ? "" : " · 물 주기 " + waterEveryDays + "일마다"));
        return plant;
    }

    public void retire(Actor by, long id) {
        Plant plant = managed(by, id);
        if (plans.ofPlant(id).stream().anyMatch(p -> p.openWorkId() != null)) {
            throw new Refused("진행 중인 작업이 있어 화분을 목록에서 뺄 수 없습니다. 해당 작업은 완료 보고 후 승인을 받거나 취소해야 합니다.");
        }
        plant.retire();
        audit.write(by, "화분 목록 제외", plant.getName(), where(plant));
    }

    /** 그 종류의 계획이 있으면 고치고 없으면 더한다. */
    public void setPlan(Actor by, long plantId, CareKind kind, int everyDays, Long workerId) {
        Plant plant = managed(by, plantId);
        Member worker = workerId == null ? null : members.findById(workerId)
            .filter(m -> m.isActive() && m.actor().belongsTo(plant.getDepartment().getId()))
            .orElseThrow(() -> new Refused("선택한 사용자를 기본 담당자로 지정할 수 없습니다. 해당 부서에서 로그인이 허용된 사용자를 선택해 주세요."));
        Plan plan = plans.findByPlantIdAndKind(plantId, kind).orElse(null);
        if (plan == null) {
            plans.save(new Plan(plant, new CarePlan(kind, everyDays, null), worker));
        } else {
            plan.change(new CarePlan(kind, everyDays, plan.rule().lastDone()));
            plan.assign(worker);
        }
        audit.write(by, "관리 계획 저장", plant.getName(),
            kind.title() + " " + everyDays + "일마다 · 기본 담당자 " + (worker == null ? "정하지 않음" : worker.getName()));
    }

    // ---- plants.csv ----

    /** 모두 더하거나 하나도 더하지 않는다. 있던 화분은 그대로 둔다. */
    public int importCsv(Actor by, byte[] file, long building, String floor, long department) {
        by.mustManage(department);
        List<PlantEntry> entries = PlantsCsv.read(file);
        Building place = place(building);
        Department owner = owner(department);
        for (PlantEntry entry : entries) {
            Plant plant = save(entry.name(), place, floor, owner);
            plans.save(new Plan(plant, new CarePlan(CareKind.WATER, entry.everyDays(), entry.lastWatered()), null));
        }
        audit.write(by, "화분 가져오기", owner.getName(), place.getName() + " " + floor + " · " + entries.size() + "개");
        return entries.size();
    }

    /** 내보낸 글과, 물 주기 계획이 없어서 뺀 화분의 수. */
    public record Export(String csv, long leftOut) {
    }

    public Export exportCsv(Actor by, Long department) {
        Long scope = by.scope(department);
        if (scope == null) {
            throw new Refused("부서를 선택하지 않아 화분 목록을 내보낼 수 없습니다. 파일 하나에는 한 부서의 물 주기 계획만 저장합니다. 내보낼 부서를 선택해 주세요.");
        }
        by.mustManage(scope);
        List<PlantEntry> entries = plans.waterPlansOf(scope).stream()
            .map(p -> new PlantEntry(p.plant(), p.everyDays(), p.lastDone())).toList();
        Export export = new Export(PlantsCsv.write(entries), withoutWater(by, scope));
        audit.write(by, "화분 내보내기", owner(scope).getName(), entries.size() + "개 · 제외한 화분 " + export.leftOut() + "개");
        return export;
    }

    /** plants.csv 에는 물 주기만 들어가므로, 그 계획이 없는 화분은 빠진다. 누르기 전에 몇 개인지 보여 준다. */
    @Transactional(readOnly = true)
    public long withoutWater(Actor by, Long department) {
        Long scope = by.scope(department);
        return scope == null ? 0 : plants.countWithoutWater(scope);
    }

    private Plant save(String name, Building building, String floor, Department department) {
        return plants.save(new Plant(name, building, floor.strip(), department));
    }

    private Plant managed(Actor by, long id) {
        Plant plant = get(by, id);
        by.mustManage(plant.getDepartment().getId());
        return plant;
    }

    private LocalDate past(LocalDate day) {
        if (day != null && day.isAfter(LocalDate.now(clock))) {
            throw new Refused("마지막으로 물 준 날에 미래 날짜를 입력할 수 없습니다. 오늘 또는 이전 날짜를 입력해 주세요.");
        }
        return day;
    }

    private Building place(long id) {
        return buildings.findById(id).orElseThrow(NotVisible::new);
    }

    private Department owner(long id) {
        return departments.findById(id).orElseThrow(NotVisible::new);
    }

    private static String where(Plant plant) {
        return plant.getBuilding().getName() + " " + plant.getFloor() + " · " + plant.getDepartment().getName();
    }
}
